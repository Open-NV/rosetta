"""Validate selected Gigabit Ethernet rows from saved Cisco pause tables."""

import re

from .model import ConfigError

ADMIN = {"on": True, "off": False, "desired": "desired"}
HEADERS = {
    "ios": "port send-flowcontrol receive-flowcntl rxpause txpause",
    "iosxe": "port send flowcontrol receive flowcontrol rxpause txpause",
}
PORT = {
    "ios": r"([0-9]+/[0-9]+)",
    "iosxe": r"gi([0-9]+/[0-9]+(?:/[0-9]+)?)",
}


def _require(condition):
    if not condition:
        raise ConfigError("Invalid or ambiguous Cisco flow-control observation")


def read_table(profile, name, text):
    """Read a single selected row. Never export names, free text or raw counters."""
    _require(profile in HEADERS and isinstance(text, str) and len(text) <= 1048576)
    selected = re.fullmatch(r"GigabitEthernet([0-9]+(?:/[0-9]+){1,2})", name, re.IGNORECASE)
    _require(selected and text.isascii())
    lines = [" ".join(row.split()) for row in text.splitlines() if row.strip()]
    _require(4 <= len(lines) <= 4099 and lines[0].lower() == HEADERS[profile])
    _require(lines[1].lower() == "admin oper admin oper")
    dividers = lines[2].split()
    _require(len(dividers) in (5, 7) and all(re.fullmatch("-{2,}", d) for d in dividers))
    seen = set()
    found = None
    for line in lines[3:]:
        values = line.lower().split()
        _require(len(values) == 7)
        port, send, tx, receive, rx, received, sent = values
        match = re.fullmatch(PORT[profile], port)
        _require(match and match[1] not in seen)
        seen.add(match[1])
        _require(send in ADMIN and receive in ADMIN)
        _require(tx in {"on", "off", "disagree"} and rx in {"on", "off", "disagree"})
        for count in (received, sent):
            _require(re.fullmatch("[0-9]{1,20}", count) and int(count) < 2**64)
        if match[1] == selected[1]:
            found = {"send": (ADMIN[send], tx), "receive": (ADMIN[receive], rx)}
    _require(found)
    return found


def compare(side, settings, observed, issues, reviews, compared):
    """Check administrative intent and negotiated operation independently."""
    for direction, (admin, active) in observed.items():
        code = f"pause-{side}-{direction}"
        key = direction + "-pause"
        if key in settings:
            compared.add(code + "-admin")
            if settings[key] != admin:
                issues.add(code + "-admin-mismatch")
        else:
            reviews.add(code + "-admin-unspecified")
        if active == "disagree":
            issues.add(code + "-negotiation-disagreement")
        elif admin != "desired" and admin != (active == "on"):
            issues.add(code + "-operational-mismatch")
    reviews.add("pause-counter-history-unverified")
