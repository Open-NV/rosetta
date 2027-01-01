"""Profile-bound Ethernet switchport port-security subset."""

from __future__ import annotations

import re

from .model import ConfigError
from .static_fdb import normalize_mac
from .switching import expand

PROFILES = {"ios", "iosxe", "iosxe_sdwan", "eos", "nxos"}
_ETHERNET = re.compile(
    r"(?:Ethernet|FastEthernet|GigabitEthernet|TenGigabitEthernet|"
    r"TwentyFiveGigE|FortyGigabitEthernet|HundredGigE|TenGigE|GigE)"
    r"[0-9]+(?:/[0-9]+){0,3}",
    re.IGNORECASE,
)
_ORDER = {"enable", "maximum", "sticky", "violation"}
_MAXIMUM = {"ios": 64, "iosxe": 64, "eos": 1000, "nxos": 1025}


def _fail(message: str = "Unsupported or malformed Ethernet port-security setting") -> None:
    raise ConfigError(message)


def _check_parent(profile: str, name: str) -> None:
    if (
        not isinstance(profile, str)
        or profile not in PROFILES
        or not isinstance(name, str)
        or not _ETHERNET.fullmatch(name)
    ):
        _fail("Port security requires a supported physical Ethernet interface")


def _maximum(profile: str, text: str) -> int:
    if profile == "iosxe_sdwan":
        _fail("Maximum address count is not in the managed XE qualified subset")
    if not isinstance(text, str) or not re.fullmatch(r"[1-9][0-9]{0,3}", text):
        _fail("Invalid port-security maximum")
    value = int(text)
    if value > _MAXIMUM[profile]:
        _fail("Port-security maximum out of range")
    return value


def _entry(config: dict, profile: str) -> dict:
    row = config.setdefault(
        "port-security",
        {"profile": profile, "enabled": True, "command-order": ["enable"]},
    )
    if not isinstance(row, dict) or row.get("profile") != profile or row.get("enabled") is not True:
        _fail("Mixed or disabled port-security configuration")
    return row


def _append(row: dict, key: str, value) -> None:
    if key in row:
        _fail("Duplicate port-security setting")
    row[key] = value
    row["command-order"].append(key)


def _address(row: dict, match: re.Match) -> None:
    profile = row["profile"]
    sticky, mac, vlan = match.groups()
    if profile not in {"ios", "iosxe", "nxos"}:
        _fail("Secure addresses are not qualified for this platform")
    if profile == "nxos":
        if sticky or vlan == "access":
            _fail("Nexus secure addresses require the static address form")
        mac = ".".join(word.zfill(4) for word in mac.split("."))
    entries = row.setdefault("secure-address", [])
    entry = {
        "position": len(row["command-order"]) + len(entries) + 1,
        "mac-address": normalize_mac(mac),
        "sticky": bool(sticky),
    }
    if vlan == "access":
        entry["vlan-role"] = vlan
    elif vlan:
        entry["vlan-id"] = int(vlan)
    entries.append(entry)


def consume(profile: str, name: str, command: str, config: dict) -> bool:
    """Consume one interface child command into the full interface config."""
    if not isinstance(command, str) or not command.startswith(
        ("switchport port-security", "no switchport port-security")
    ):
        return False
    _check_parent(profile, name)
    if command.startswith("no switchport port-security"):
        _fail("Port-security deletion commands are not candidate settings")
    if command == "switchport port-security":
        if "port-security" in config:
            _fail("Duplicate port-security enable")
        config["port-security"] = {
            "profile": profile,
            "enabled": True,
            "command-order": ["enable"],
        }
        return True
    if "port-security" not in config:
        # EOS can express enablement in the protect command itself.
        if profile != "eos" or command not in {
            "switchport port-security violation protect",
            "switchport port-security violation protect log",
        }:
            _fail("Enable port security before adding interface limits")
        config["port-security"] = {"profile": "eos", "enabled": True, "command-order": []}
    row = _entry(config, profile)
    maximum = re.fullmatch(r"switchport port-security maximum ([0-9]+)", command)
    eos_maximum = re.fullmatch(r"switchport port-security mac-address maximum ([0-9]+)", command)
    if maximum or eos_maximum:
        if profile == "eos":
            if not (maximum or eos_maximum):
                _fail()
            value = _maximum(profile, (maximum or eos_maximum)[1])
            _append(row, "maximum", value)
            row["maximum-form"] = "plain" if maximum else "mac-address"
            return True
        if eos_maximum:
            _fail("Arista maximum syntax is unavailable in this profile")
        _append(row, "maximum", _maximum(profile, maximum[1]))
        return True
    if command == "switchport port-security mac-address sticky":
        if profile not in {"ios", "iosxe", "iosxe_sdwan"}:
            _fail("Unsupported sticky MAC command form for this profile")
        _append(row, "sticky", True)
        return True
    if command == "switchport port-security mac sticky":
        if profile != "nxos":
            _fail("Unsupported sticky MAC command form for this profile")
        _append(row, "sticky", True)
        return True
    address = re.fullmatch(
        r"switchport port-security mac-address (sticky )?"
        r"([0-9a-fA-F]{1,4}(?:\.[0-9a-fA-F]{1,4}){2})(?: vlan (access|[1-9][0-9]{0,3}))?",
        command,
    )
    if address:
        _address(row, address)
        return True
    violation = re.fullmatch(
        r"switchport port-security violation (protect(?: log)?|restrict|shutdown)",
        command,
    )
    if violation:
        if profile == "iosxe_sdwan":
            _fail("Violation mode is not in the managed XE qualified subset")
        mode = violation[1]
        if profile == "eos":
            if mode not in {"protect", "protect log", "shutdown"}:
                _fail("Unsupported EOS violation mode")
        elif mode not in {"protect", "restrict", "shutdown"}:
            _fail("Unsupported violation mode")
        _append(row, "violation", mode.removesuffix(" log"))
        if mode == "protect log":
            row["violation-log"] = True
        return True
    _fail()


def _validate_maximum(profile: str, value) -> None:
    if profile == "iosxe_sdwan" or type(value) is not int:
        _fail("Invalid port-security maximum")
    if not 1 <= value <= _MAXIMUM[profile]:
        _fail("Port-security maximum out of range")


def _validate_addresses(row: dict, config: dict) -> None:
    if "secure-address" not in row:
        return
    entries = row["secure-address"]
    nexus = row["profile"] == "nxos"
    if (
        row["profile"] not in {"ios", "iosxe", "nxos"}
        or not isinstance(entries, list)
        or not entries
    ):
        _fail("Invalid secure-address list for this platform")
    if len(entries) > row.get("maximum", 1):
        _fail("Secure address count exceeds the configured or default port maximum")
    if config.get("mode") == "dot1q-tunnel" or (not nexus and "channel-group" in config):
        _fail("Secure addresses require a supported switched Ethernet port")
    trunk = config.get("mode") == "trunk" or "native-vlan" in config or "trunk-allowed" in config
    access = config.get("mode") == "access" or "access-vlan" in config
    allowed = expand(config.get("trunk-allowed", "all"))
    order = row["command-order"]
    previous = 1
    seen = set()
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict) or set(entry) - {
            "position",
            "mac-address",
            "sticky",
            "vlan-role",
            "vlan-id",
        }:
            _fail("Malformed secure-address entry")
        position = entry.get("position")
        if type(position) is not int or not previous < position <= len(order) + index + 1:
            _fail("Invalid secure-address command position")
        previous = position
        before = order[: position - index - 1]
        if index and "maximum" not in before:
            _fail("Increase the port maximum before configuring multiple addresses")
        sticky = entry.get("sticky")
        if type(sticky) is not bool or (sticky and (nexus or "sticky" not in before)):
            _fail("A sticky address requires prior sticky learning on a Catalyst port")
        mac = entry.get("mac-address")
        if normalize_mac(mac) != mac:
            _fail("Expected lowercase dotted secure MAC address")
        if "vlan-role" in entry and (
            entry["vlan-role"] != "access" or "vlan-id" in entry or nexus or trunk
        ):
            _fail("Invalid access role for secure address")
        vlan = entry.get("vlan-id")
        if "vlan-id" in entry:
            if type(vlan) is not int or vlan not in allowed:
                _fail("Invalid or excluded secure-address VLAN")
            if access and (not nexus or vlan != config.get("access-vlan")):
                _fail("Secure-address VLAN conflicts with access mode")
        else:
            vlan = config.get("native-vlan", 1) if trunk else config.get("access-vlan")
            if trunk and vlan not in allowed:
                _fail("Native VLAN is excluded from the trunk")
        if (mac, vlan) in seen:
            _fail("Duplicate secure MAC address on the same VLAN")
        seen.add((mac, vlan))


def validate(name: str, config: dict) -> None:
    """Validate the port-security subtree in a complete interface config."""
    if not isinstance(config, dict) or "port-security" not in config:
        return
    row = config["port-security"]
    if not isinstance(row, dict):
        _fail()
    profile = row.get("profile")
    _check_parent(profile, name)
    if config.get("routed") is True:
        _fail("Port security cannot apply to a routed interface")
    allowed = {
        "profile",
        "enabled",
        "command-order",
        "maximum",
        "maximum-form",
        "sticky",
        "violation",
        "violation-log",
        "secure-address",
    }
    if set(row) - allowed or row.get("enabled") is not True:
        _fail("Invalid port-security shape")
    order = row.get("command-order")
    if (
        not isinstance(order, list)
        or not order
        or any(not isinstance(item, str) for item in order)
        or len(order) != len(set(order))
        or any(item not in _ORDER for item in order)
    ):
        _fail("Invalid native port-security command order")
    expected = set()
    if order[0] == "enable":
        expected.add("enable")
    elif profile != "eos" or order[0] != "violation" or row.get("violation") != "protect":
        _fail("Missing port-security enable command")
    if "maximum" in row:
        _validate_maximum(profile, row["maximum"])
        expected.add("maximum")
        if profile == "eos":
            if row.get("maximum-form") not in {"plain", "mac-address"}:
                _fail("Missing EOS maximum syntax variant")
        elif "maximum-form" in row:
            _fail("Unexpected maximum syntax variant")
    elif "maximum-form" in row:
        _fail("Maximum syntax variant without a maximum")
    if "sticky" in row:
        if row["sticky"] is not True or profile not in {"ios", "iosxe", "iosxe_sdwan", "nxos"}:
            _fail("Unsupported sticky port-security state")
        expected.add("sticky")
    if "violation" in row:
        mode = row["violation"]
        supported = (
            {"protect", "shutdown"} if profile == "eos" else {"protect", "restrict", "shutdown"}
        )
        if profile == "iosxe_sdwan" or mode not in supported:
            _fail("Unsupported port-security violation mode")
        expected.add("violation")
    if "violation-log" in row:
        if row["violation-log"] is not True or (
            profile != "eos" or row.get("violation") != "protect"
        ):
            _fail("Invalid port-security violation logging")
        if "violation" not in expected:
            _fail("Violation logging requires a violation mode")
    if set(order) != expected:
        _fail("Port-security order does not match configured settings")
    _validate_addresses(row, config)


def lines(profile: str, name: str, config: dict) -> list[str]:
    """Render unindented native interface children in original feature order."""
    if "port-security" not in config:
        return []
    validate(name, config)
    row = config["port-security"]
    if row["profile"] != profile:
        _fail("Port-security profile mismatch")
    output = []
    for item in row["command-order"]:
        if item == "enable":
            output.append("switchport port-security")
        elif item == "maximum":
            if profile == "eos" and row["maximum-form"] == "mac-address":
                command = "switchport port-security mac-address maximum"
            else:
                command = "switchport port-security maximum"
            output.append(f"{command} {row['maximum']}")
        elif item == "sticky":
            suffix = "mac sticky" if profile == "nxos" else "mac-address sticky"
            output.append(f"switchport port-security {suffix}")
        elif item == "violation":
            suffix = row["violation"]
            if row.get("violation-log") is True:
                suffix += " log"
            output.append(f"switchport port-security violation {suffix}")
    for entry in row.get("secure-address", []):
        line = "switchport port-security mac-address "
        if entry["sticky"]:
            line += "sticky "
        line += entry["mac-address"]
        if "vlan-id" in entry:
            line += f" vlan {entry['vlan-id']}"
        elif "vlan-role" in entry:
            line += " vlan access"
        output.insert(entry["position"] - 1, line)
    return output
