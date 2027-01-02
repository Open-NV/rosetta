"""Compare a separate FRR RIP file with saved settings, active settings and daemon responses."""

from __future__ import annotations

import re

from .model import ConfigError
from .sonic_frr_rip import ROOT, parse

# vtysh "show daemons" lists responding daemons on one line. Never interpret
# names inside an error, a process listing, a command echo or a supervisor log.
_DAEMONS = frozenset(
    "zebra mgmtd staticd bgpd ripd ripngd ospfd ospf6d isisd pimd pim6d ldpd nhrpd "
    "eigrpd babeld sharpd pbrd bfdd fabricd vrrpd pathd watchfrr".split()
)


def _responding(text):
    if not isinstance(text, str) or not re.fullmatch(
        r"[ \t]*[a-z0-9]+(?:[ \t]+[a-z0-9]+)*[ \t]*(?:\r?\n)?", text
    ):
        return None
    tokens = text.split()
    names = set(tokens)
    if len(names) != len(tokens) or not names <= _DAEMONS:
        return None
    return names


def _settings(text):
    """Compare explicit sequence numbers and bindings, independent of display order."""
    root = parse(text)[ROOT]
    protocols = {row["kind"]: row for row in root["protocol"]}
    return {
        "fpm": root.get("fpm"),
        "versions": {kind: p.get("version") for kind, p in protocols.items()},
        "networks": {kind: sorted(p["network"]) for kind, p in protocols.items()},
        "passive-interfaces": {
            kind: sorted(p.get("passive-interface", [])) for kind, p in protocols.items()
        },
        "timers": {kind: p.get("timers") for kind, p in protocols.items()},
        "split-horizon": {
            (kind, item["interface"]): item["mode"]
            for kind, p in protocols.items()
            for item in p.get("split-horizon", [])
        },
        "bindings": {
            (kind, f["direction"], f["interface"]): f["prefix-list"]
            for kind, p in protocols.items()
            for f in p.get("filter", [])
        },
        "prefix-rules": {
            (row["family"], row["name"], rule["sequence"]): rule
            for row in root.get("prefix-list", [])
            for rule in row["entry"]
        },
    }


def _compare(desired, text, source, issues):
    if isinstance(text, str) and not text.strip():
        issues.append(f"{source}-empty")
        return "empty"
    try:
        actual = _settings(text)
    except ConfigError:
        issues.append(f"{source}-invalid-or-unsupported")
        return "unavailable"
    if set(desired["versions"]) != set(actual["versions"]):
        issues.append(f"{source}-protocols-different")
        return "different"
    changes = [key for key in desired if desired[key] != actual[key]]
    issues.extend(f"{source}-{key}-different" for key in changes)
    return "different" if changes else "matched"


def check_sonic_frr_rip(expected: str, *, startup: str, running: str, daemons: str) -> dict:
    """Check same-scope FRR fragments and a saved vtysh response without contacting a device.

    This SONiC VS profile requires zebra and mgmtd as well as the relevant RIP
    services. It cannot establish interface state or route exchange.
    """
    desired = _settings(expected)
    required = {"zebra", "mgmtd"} | {kind + "d" for kind in desired["versions"]}
    issues = []
    responses = _responding(daemons)
    if responses is None:
        issues.append("daemon-list-unavailable")
    else:
        issues.extend(f"{name}-not-responding" for name in sorted(required - responses))
    saved = _compare(desired, startup, "startup", issues)
    active = _compare(desired, running, "running", issues)
    return {
        "startup": saved,
        "running": active,
        "required_daemons": sorted(required),
        "responding_daemons": None if responses is None else sorted(required & responses),
        "issues": issues,
        "passed_observation_checks": not issues,
    }
