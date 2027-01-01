"""Check Cisco and Arista pause modes and counters from selected Ethernet rows."""

import re
from dataclasses import dataclass

from .model import ConfigError

ADMIN = {"on": True, "off": False, "desired": "desired"}
_FLOW = "port send flowcontrol receive flowcontrol rxpause txpause"
HEADERS = {
    "ios": "port send-flowcontrol receive-flowcntl rxpause txpause",
    "iosxe": _FLOW,
    "eos": _FLOW,
}
PORT = {
    "ios": r"[0-9]+/[0-9]+",
    "iosxe": r"(?:gi|te)[0-9]+/[0-9]+(?:/[0-9]+)?",
    "eos": r"et[0-9]+(?:/[0-9]+){0,2}",
}


@dataclass(frozen=True)
class Observation:
    modes: dict
    received: int | None = None
    sent: int | None = None


def _require(condition):
    if not condition:
        raise ConfigError("Invalid or ambiguous flow-control observation")


def _port(profile, name, compact):
    if profile == "eos":
        match = re.fullmatch(r"Ethernet([0-9]+(?:/[0-9]+){0,2})", name, re.I)
        _require(match)
        return "et" + match[1]
    match = re.fullmatch(r"(Ten)?GigabitEthernet([0-9]+/[0-9]+(?:/[0-9]+)?)", name, re.I)
    _require(match)
    if profile == "ios" and not compact:
        return match[2]
    return ("te" if match[1] else "gi") + match[2]


def read_snapshot(profile, name, text):
    """Keep admin-only output distinct from a table with independent operating state."""
    _require(
        profile in HEADERS and isinstance(text, str) and len(text) <= 1048576 and text.isascii()
    )
    lines = [" ".join(row.lower().split()) for row in text.splitlines() if row.strip()]
    _require(2 <= len(lines) <= 4099)
    compact = profile == "ios" and lines[0] == "interface send receive"
    selected = _port(profile, name, compact)
    if compact:
        port_pattern = r"(?:gi|te)[0-9]+/[0-9]+"
        rows = lines[1:]
    else:
        _require(len(lines) >= 4 and lines[0] == HEADERS[profile])
        _require(lines[1] == "admin oper admin oper")
        dividers = lines[2].split()
        _require(len(dividers) in (5, 7) and all(re.fullmatch("-{2,}", d) for d in dividers))
        port_pattern = PORT[profile]
        rows = lines[3:]
    seen = set()
    found = None
    for line in rows:
        values = line.split()
        _require(len(values) == (3 if compact else 7))
        port = values[0]
        _require(re.fullmatch(port_pattern, port) and port not in seen)
        seen.add(port)
        if compact:
            _, send, receive = values
            tx = rx = None
            sent = received = None
        else:
            _, send, tx, receive, rx, received, sent = values
            operational = (
                {"on", "off", "unknown"} if profile == "eos" else {"on", "off", "disagree"}
            )
            _require(tx in operational and rx in operational)
            for count in (received, sent):
                _require(re.fullmatch("[0-9]{1,20}", count) and int(count) < 2**64)
            received, sent = int(received), int(sent)
        _require(send in ADMIN and receive in ADMIN)
        if (
            profile == "eos"
            or port.startswith("te")
            or (port == selected and name.lower().startswith("tengigabitethernet"))
        ):
            _require("desired" not in (send, receive))
        if port == selected:
            found = Observation(
                {"send": (ADMIN[send], tx), "receive": (ADMIN[receive], rx)}, received, sent
            )
    _require(found is not None)
    return found


def read_table(profile, name, text):
    """Return only direction modes for existing callers."""
    return read_snapshot(profile, name, text).modes


def compare(side, settings, observed, issues, reviews, compared):
    """Check administrative intent and operation independently."""
    for direction, (admin, active) in observed.items():
        code = f"pause-{side}-{direction}"
        key = direction + "-pause"
        if key in settings:
            compared.add(code + "-admin")
            if settings[key] != admin:
                issues.add(code + "-admin-mismatch")
        else:
            reviews.add(code + "-admin-unspecified")
        if active in {None, "unknown"}:
            reviews.add(code + "-operation-unverified")
        elif active == "disagree":
            issues.add(code + "-negotiation-disagreement")
        elif admin != "desired" and admin != (active == "on"):
            issues.add(code + "-operational-mismatch")


def _interval(side, before, after, issues):
    prefix = f"pause-{side}-"
    if before.received is None or after.received is None:
        issues.add(prefix + "counters-unavailable")
    elif before.modes != after.modes:
        issues.add(prefix + "modes-changed")
    elif after.received < before.received or after.sent < before.sent:
        issues.add(prefix + "counter-discontinuity")
    else:
        if after.sent > before.sent and after.modes["send"][1] == "off":
            issues.add(prefix + "transmits-while-disabled")
        return (after.received - before.received, after.sent - before.sent)
    return None


def compare_observations(endpoints, issues, reviews, compared):
    """Compare counter changes only for a complete, stable two-endpoint sample."""
    history = any(before is not None for _, _, _, _, before in endpoints)
    deltas = {}
    for side, profile, settings, text, before in endpoints:
        if text is None:
            if history:
                issues.add("pause-incomplete-sample-set")
            continue
        try:
            current = read_snapshot(profile, settings["port-name"], text)
        except ConfigError:
            issues.add(f"pause-{side}-invalid-observation")
            continue
        settings["observed-pause"] = current.modes
        compare(side, settings, current.modes, issues, reviews, compared)
        if not history:
            reviews.add("pause-counter-history-unverified")
        elif before is None:
            issues.add("pause-incomplete-sample-set")
        else:
            try:
                earlier = read_snapshot(profile, settings["port-name"], before)
            except ConfigError:
                issues.add(f"pause-{side}-invalid-baseline")
                continue
            delta = _interval(side, earlier, current, issues)
            if delta is not None:
                deltas[side] = delta
    if len(deltas) != 2:
        return
    reviews.add("pause-sampling-window-and-traffic-response-unverified")
    for source, destination in (("left", "right"), ("right", "left")):
        prefix = f"pause-{source}-to-{destination}-"
        sent, received = deltas[source][1], deltas[destination][0]
        compared.add(prefix + "counters")
        if sent != received:
            issues.add(prefix + "counter-mismatch")
        elif not sent:
            reviews.add(prefix + "no-frames-observed")
        else:
            compared.add(prefix + "matching-increase")
