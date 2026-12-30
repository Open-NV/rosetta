"""Strict, offline CLI add-on fragments for Catalyst SD-WAN Manager."""

from __future__ import annotations

import re

from .model import ROOT, ConfigError
from .parsers import parse
from .render import normalized, translate
from .sdwan import is_service_vpn

EDGE = "iosxe_sdwan"
# Only explicitly modeled modes are safe to close. The generic renderer also
# emits separators after some global commands, so replacing every ! is unsafe.
ROOT_MODES = (
    r"redundancy",
    r"mka policy \S+",
    r"system",
    r"l2vpn sdwan instance [0-9]+ (point-to-point|multipoint)",
    r"bridge-domain [0-9]+",
    r"voice class codec [0-9]+",
    r"dial-peer voice [0-9]+ voip",
    r"interface \S+",
    r"vrf definition \S+",
    r"ip dhcp pool [A-Za-z][A-Za-z0-9_.-]{0,62}",
    r"router bgp [0-9]+",
    r"router ospfv3 [0-9]+",
    r"route-map \S+ (permit|deny) [0-9]+",
    r"sdwan",
    r"sdwan service sig vrf (?:global|[1-9][0-9]{0,4})",
    r"bfd color \S+",
    r"endpoint-tracker \S+",
)
GLOBAL_LEAVES = (
    "aaa authentication login ",
    "aaa authorization commands ",
    "aaa accounting ",
    "ntp server ",
    "ip name-server ",
    "ip domain ",
    "ip domain-name ",
    "ip prefix-list ",
    "ipv6 prefix-list ",
    "snmp-server view ",
    "snmp-server contact ",
    "snmp-server location ",
    "logging trap ",
    "logging host ",
    "ip route ",
    "ip sdwan route vrf ",
    "ipv6 route ",
    "track ",
)


def _opening(parents, line):
    """Return an explicit closer or None for leaf statements."""
    if not parents:
        if any(re.fullmatch(pattern, line) for pattern in ROOT_MODES):
            return "exit"
        if line not in {
            "cdp run",
            "no cdp run",
            "ip dhcp smart-relay",
            "no ip dhcp smart-relay",
        } and not line.startswith(GLOBAL_LEAVES):
            raise ConfigError("Unsupported top-level CLI add-on command")
    elif parents == ["redundancy"] and line == "application redundancy":
        return "exit"
    elif parents == ["redundancy", "application redundancy"] and re.fullmatch(r"group [12]", line):
        return "exit"
    elif len(parents) == 1:
        if parents[0].startswith("sdwan service sig vrf ") and line == "ha-pairs":
            return "exit"
        if parents[0].startswith("interface ") and re.fullmatch(
            r"service instance [0-9]+ ethernet", line
        ):
            return "exit"
        if parents[0].startswith(("router bgp ", "vrf definition ")) and line.startswith(
            "address-family "
        ):
            return "exit-address-family"
        if parents[0] == "sdwan" and (line == "omp" or line.startswith("interface ")):
            return "exit"
    elif len(parents) == 2 and parents[0] == "sdwan":
        if parents[1].startswith("interface ") and line == "tunnel-interface":
            return "exit"
        if parents[1] == "omp" and line.startswith("address-family "):
            return "exit"
    return None


def _check_scope(model):
    device = model[ROOT]
    rows = device.get("network-instances", {}).get("network-instance", [])
    if any(not is_service_vpn(row["name"]) for row in rows):
        raise ConfigError("Add-on VRF declarations require a service VPN")
    bindings = [r["config"] for r in device.get("interfaces", {}).get("interface", [])]
    routes = device.get("routing", {}).get("vrf-static-route", [])
    for row in [*bindings, *routes]:
        if "vrf" in row and row["vrf"] != "Mgmt-intf" and not is_service_vpn(row["vrf"]):
            raise ConfigError("Unrecognized add-on routing context")


def parse_cli_addon(text):
    """Read a balanced CLI add-on body with explicit exits, independent of indentation."""
    if not isinstance(text, str) or not text.strip():
        raise ConfigError("Expected a nonempty CLI add-on")
    lines = []
    stack = []
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        if line in {"exit", "exit-address-family"}:
            if not stack or stack[-1][1] != line:
                raise ConfigError(f"Unmatched CLI add-on exit at line {number}")
            stack.pop()
            # A delimiter at the opener's indentation clears that mode
            # without popping its parent in the running-config inspector.
            delimiter = "!" if line == "exit" else line
            lines.append(" " * len(stack) + delimiter)
            continue
        if line.startswith("!") or line in {"end", "commit", "config-transaction"}:
            raise ConfigError(f"Unexpected CLI add-on delimiter at line {number}")
        closer = _opening([entry[0] for entry in stack], line)
        lines.append(" " * len(stack) + line)
        if closer:
            stack.append((line, closer))
    if stack:
        raise ConfigError("Missing explicit CLI add-on exit")
    result = parse(EDGE, "\n".join(lines))
    _check_scope(result)
    return result


def render_cli_addon(model):
    """Return a candidate for manual Manager preview, without entering a transaction."""
    text = translate(EDGE, model)
    stack = []
    result = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line == "!":
            if not stack or stack[-1][1] != "exit":
                raise ConfigError("Ambiguous CLI add-on delimiter")
            line = "exit"
        if line in {"exit", "exit-address-family"}:
            if not stack or stack[-1][1] != line:
                raise ConfigError("Unexpected add-on mode boundary")
            stack.pop()
            if len(raw) - len(raw.lstrip()) != len(stack):
                raise ConfigError("Unbalanced CLI add-on mode")
            result.append(" " * len(stack) + line)
            continue
        if len(raw) - len(raw.lstrip()) != len(stack):
            raise ConfigError("Unrecognized CLI add-on nesting")
        closer = _opening([entry[0] for entry in stack], line)
        result.append(raw)
        if closer:
            stack.append((line, closer))
    candidate = "\n".join(result) + "\n"
    if normalized(parse_cli_addon(candidate)) != normalized(model):
        raise ConfigError("CLI add-on round trip changed the candidate")
    return candidate
