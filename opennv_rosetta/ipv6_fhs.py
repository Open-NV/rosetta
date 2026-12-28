"""Typed IPv6 first-hop filtering subset for Ethernet access ports.

The module models Cisco RA Guard policy objects and interface attachments,
plus EOS IPv6 address locking.  It does not model packet behavior or platform
capability discovery.
"""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"ios", "iosxe", "nxos", "eos"}
FIELD = "ipv6-first-hop-security"
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,31}")
_IFACE = re.compile(
    r"(?:Ethernet|FastEthernet|GigabitEthernet|TenGigabitEthernet|"
    r"TwentyFiveGigE|FortyGigabitEthernet|HundredGigE|TenGigE|GigE)"
    r"[0-9]+(?:/[0-9]+){0,3}",
    re.IGNORECASE,
)
_POLICY = re.compile(r"ipv6 nd raguard policy ([A-Za-z][A-Za-z0-9_.-]{0,31})")
_ATTACH = re.compile(r"ipv6 nd raguard attach-policy ([A-Za-z][A-Za-z0-9_.-]{0,31})")
_TRACKING = re.compile(r"device-tracking policy ([A-Za-z][A-Za-z0-9_.-]{0,31})")


def _fail() -> None:
    raise ConfigError("Unsupported or malformed IPv6 first-hop security setting")


def _valid_interface(name: str) -> bool:
    return isinstance(name, str) and _IFACE.fullmatch(name) is not None


class Projection:
    """Collect strict policy and per-interface settings from inspected statements."""

    def __init__(self, profile: str):
        if profile not in PROFILES:
            raise ConfigError("IPv6 first-hop security is not mapped for this profile")
        self.profile = profile
        self.policies: dict[str, dict] = {}
        self.bindings: dict[str, str] = {}
        self.locked: set[str] = set()
        self.ipv6_locked: set[str] = set()
        self.tracking: set[str] = set()

    def consume(self, stmt) -> bool:
        command = stmt.command
        if self.profile == "iosxe" and not stmt.parents:
            match = _TRACKING.fullmatch(command)
            if match:
                if match[1] in self.tracking:
                    _fail()
                self.tracking.add(match[1])
                return True
            if command.startswith("device-tracking policy"):
                _fail()
        if self.profile == "iosxe" and stmt.parents and _TRACKING.fullmatch(stmt.parents[-1]):
            _fail()
        if self.profile == "eos":
            if not stmt.parents or not stmt.parents[0].startswith("interface "):
                return False
            header = stmt.parents[0][len("interface ") :]
            if not _valid_interface(header):
                return False
            if command == "address locking":
                if len(stmt.parents) != 1:
                    return False
                if header in self.locked:
                    _fail()
                self.locked.add(header)
                return True
            if command == "address-family ipv6" and stmt.parents == (
                "interface " + header,
                "address locking",
            ):
                if header not in self.locked or header in self.ipv6_locked:
                    _fail()
                self.ipv6_locked.add(header)
                return True
            if stmt.parents[-1:] == ("address locking",):
                _fail()
            return False

        policy_match = _POLICY.fullmatch(command) if not stmt.parents else None
        if policy_match:
            name = policy_match[1]
            if name in self.policies:
                _fail()
            self.policies[name] = {"name": name, "device-role": None}
            return True
        if command.startswith("ipv6 nd raguard policy") and not stmt.parents:
            _fail()
        if stmt.parents and (match := _POLICY.fullmatch(stmt.parents[-1])):
            name = match[1]
            if len(stmt.parents) != 1 or name not in self.policies:
                _fail()
            role_values = "host|router|monitor|switch" if self.profile == "nxos" else "host|router"
            role = re.fullmatch(rf"device-role ({role_values})", command)
            if role is None or self.policies[name]["device-role"] is not None:
                _fail()
            self.policies[name]["device-role"] = role[1]
            return True
        if command.startswith("device-role ") and stmt.parents:
            if any(parent.startswith("ipv6 nd raguard policy ") for parent in stmt.parents):
                _fail()
        if stmt.parents and stmt.parents[0].startswith("interface "):
            header = stmt.parents[0][len("interface ") :]
            if not _valid_interface(header):
                return False
            if command.startswith("ipv6 nd raguard attach-policy"):
                match = _ATTACH.fullmatch(command)
                if len(stmt.parents) != 1 or match is None or header in self.bindings:
                    _fail()
                self.bindings[header] = match[1]
                return True
        if command.startswith("ipv6 nd raguard"):
            _fail()
        return False

    def data(self):
        if not self.policies and not self.bindings and not self.locked and not self.tracking:
            return None
        if self.profile == "eos" and self.locked != self.ipv6_locked:
            _fail()
        policies = [self.policies[name] for name in sorted(self.policies)]
        bindings = [
            {"interface": interface, "policy": self.bindings[interface]}
            for interface in sorted(self.bindings)
        ]
        locked = [{"interface": interface, "ipv6": True} for interface in sorted(self.ipv6_locked)]
        result = {"profile": self.profile}
        if policies:
            result["ra-policy"] = policies
        if bindings:
            result["ra-binding"] = bindings
        if locked:
            result["address-locking"] = locked
        if self.tracking:
            result["device-tracking-policy"] = [{"name": name} for name in sorted(self.tracking)]
        return result


def validate(data: dict) -> None:
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("profile"), str)
        or data["profile"] not in PROFILES
    ):
        _fail()
    profile = data["profile"]
    allowed = {"profile", "ra-policy", "ra-binding", "address-locking", "device-tracking-policy"}
    if (
        set(data) - allowed
        or profile == "eos"
        and {"ra-policy", "ra-binding", "device-tracking-policy"} & set(data)
    ):
        _fail()
    if profile != "eos" and "address-locking" in data:
        _fail()
    if profile == "eos" and "address-locking" not in data:
        _fail()
    policies = data.get("ra-policy", [])
    bindings = data.get("ra-binding", [])
    locking = data.get("address-locking", [])
    tracking = data.get("device-tracking-policy", [])
    if not all(isinstance(rows, list) for rows in (policies, bindings, locking, tracking)):
        _fail()
    names = set()
    for row in policies:
        if (
            not isinstance(row, dict)
            or set(row) != {"name", "device-role"}
            or not isinstance(row["name"], str)
            or _NAME.fullmatch(row["name"]) is None
            or not isinstance(row["device-role"], str)
            or row["device-role"]
            not in (
                {"host", "router", "monitor", "switch"} if profile == "nxos" else {"host", "router"}
            )
            or row["name"] in names
        ):
            _fail()
        names.add(row["name"])
    seen_interfaces = set()
    for row in bindings:
        if (
            not isinstance(row, dict)
            or set(row) != {"interface", "policy"}
            or not _valid_interface(row["interface"])
            or row["interface"] in seen_interfaces
            or not isinstance(row["policy"], str)
            or row["policy"] not in names
        ):
            _fail()
        seen_interfaces.add(row["interface"])
    for row in locking:
        if (
            not isinstance(row, dict)
            or set(row) != {"interface", "ipv6"}
            or not _valid_interface(row["interface"])
            or row["ipv6"] is not True
            or row["interface"] in seen_interfaces
        ):
            _fail()
        seen_interfaces.add(row["interface"])
    tracking_names = set()
    for row in tracking:
        if (
            profile != "iosxe"
            or not isinstance(row, dict)
            or set(row) != {"name"}
            or not isinstance(row["name"], str)
            or _NAME.fullmatch(row["name"]) is None
            or row["name"] in tracking_names
        ):
            _fail()
        tracking_names.add(row["name"])
    if profile == "eos" and (not locking or policies or bindings):
        _fail()
    if profile != "eos" and bindings and not policies:
        _fail()
    if profile != "eos" and not tracking and not policies and not bindings:
        _fail()
    if profile != "eos" and any(row["device-role"] is None for row in policies):
        _fail()


def interface_commands(profile: str, data: dict) -> dict[str, list[str]]:
    """Index the bindings once per render, including unattached policy definitions."""
    validate(data)
    if profile != data["profile"]:
        _fail()
    if profile == "eos":
        return {
            row["interface"]: ["address locking", " address-family ipv6"]
            for row in data["address-locking"]
        }
    return {
        row["interface"]: [f"ipv6 nd raguard attach-policy {row['policy']}"]
        for row in data.get("ra-binding", [])
    }


def render(profile: str, data: dict) -> str:
    validate(data)
    if profile != data["profile"]:
        _fail()
    lines = []
    for row in data.get("ra-policy", []):
        lines.extend(
            (f"ipv6 nd raguard policy {row['name']}", f" device-role {row['device-role']}")
        )
    for row in data.get("device-tracking-policy", []):
        lines.append(f"device-tracking policy {row['name']}")
    return "".join(line + "\n" for line in lines)
