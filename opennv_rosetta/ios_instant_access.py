"""Classic IOS Instant Access parent port-channel and member projection."""

from __future__ import annotations

import re
from dataclasses import replace

from .model import ConfigError

PROFILES = {"ios"}
_PORT_CHANNEL = re.compile(r"Port-channel ?([1-9][0-9]{0,2})", re.I | re.ASCII)
_MEMBER = re.compile(
    r"TenGigabitEthernet ?([12]/(?:[1-9]|1[0-3])/[1-9][0-9]{0,2})", re.I | re.ASCII
)
_ASSOC = re.compile(r"fex associate (10[1-9]|1[1-9][0-9])")
_CHANNEL = re.compile(r"channel-group ([1-9][0-9]{0,2}) mode on")


def _require(ok, message="Invalid or unsupported classic IOS Instant Access configuration"):
    if not ok:
        raise ConfigError(message)


def _port_channel(value):
    _require(
        type(value) is int and 1 <= value <= 512,
        "IOS Instant Access port-channel must be 1 through 512",
    )
    return value


def _fex(value):
    _require(
        type(value) is int and 101 <= value <= 199,
        "IOS Instant Access FEX ID must be 101 through 199",
    )
    return value


def _member_name(value):
    _require(
        isinstance(value, str) and _MEMBER.fullmatch(value),
        "Invalid IOS Instant Access member interface",
    )
    return "TenGigabitEthernet" + _MEMBER.fullmatch(value)[1]


def _interface_header(value):
    """Return a normalized IA interface identity, accepting Cisco's spaced Po form."""
    if not isinstance(value, str):
        return None
    match = re.fullmatch(r"(?i:interface) (.+)", value)
    if not match:
        return None
    name = match[1]
    if m := _PORT_CHANNEL.fullmatch(name):
        return "port-channel", int(m[1])
    if m := _MEMBER.fullmatch(name):
        return "member", "TenGigabitEthernet" + m[1]
    return None


class Projection:
    def __init__(self, platform: str):
        _require(platform in PROFILES, "IOS Instant Access supports only classic IOS")
        self.platform = platform
        self.parents = {}
        self.members = {}
        self.selected = None

    def prepare(self, statements):
        """Only claim switchport and channel-group on explicit IA interfaces."""
        aliases = {}
        self.selected = set()
        for s in statements:
            if len(s.parents) != 1 or not s.command.startswith(
                ("switchport mode fex", "fex associate", "no fex associate")
            ):
                continue
            header = s.parents[0]
            identity = _interface_header(header)
            _require(identity, "Malformed IOS Instant Access interface header")
            kind, value = identity
            name = f"Port-channel{value}" if kind == "port-channel" else value
            aliases[header] = f"interface {name}"
            self.selected.add(aliases[header])
        if not aliases:
            return statements
        # Resolve every descendant before the ordinary interface parser sees
        # it. Otherwise a description or shutdown could bind to another name.
        claimed = set()
        normalized = []
        for s in statements:
            if not s.parents and s.command.lower().startswith("interface "):
                identity = _interface_header(s.command)
                if identity:
                    kind, value = identity
                    name = f"Port-channel{value}" if kind == "port-channel" else value
                    canonical = f"interface {name}"
                    if canonical in self.selected:
                        _require(canonical not in claimed, "Duplicate Instant Access interface")
                        claimed.add(canonical)
                        s = replace(s, command=canonical)
            elif s.parents and s.parents[0] in aliases:
                s = replace(s, parents=(aliases[s.parents[0]], *s.parents[1:]))
            normalized.append(s)
        return tuple(normalized)

    def consume(self, statement) -> bool:
        line, parents = statement.command, statement.parents
        if self.selected is not None and (not parents or parents[0] not in self.selected):
            return False
        if not parents and line.lower().startswith(
            ("interface port-channel", "interface tengigabitethernet")
        ):
            if not _interface_header(line):
                raise ConfigError("Malformed IOS Instant Access interface header")
            return False
        if len(parents) != 1:
            if any(
                p.lower().startswith(("interface port-channel", "interface tengigabitethernet"))
                for p in parents
            ):
                raise ConfigError("Unsupported nested IOS Instant Access command")
            return False
        header = parents[0]
        identity = _interface_header(header)
        if identity and identity[0] == "port-channel":
            po = _port_channel(identity[1])
            row = self.parents.setdefault(
                po, {"port-channel": po, "switchport": False, "fabric": False}
            )
            if line == "switchport":
                _require(not row["switchport"], "Duplicate IOS Instant Access switchport")
                row["switchport"] = True
                return True
            if line == "switchport mode fex-fabric":
                _require(not row["fabric"], "Duplicate IOS Instant Access fabric mode")
                row["fabric"] = True
                return True
            if match := _ASSOC.fullmatch(line):
                _require("fex-id" not in row, "Duplicate IOS Instant Access FEX association")
                row["fex-id"] = _fex(int(match[1]))
                return True
            if line.startswith(("fex associate", "no fex associate", "switchport mode fex")):
                raise ConfigError("Malformed or unsupported IOS Instant Access parent command")
            return False
        identity = _interface_header(header)
        if identity and identity[0] == "member":
            name = identity[1]
            row = self.members.setdefault(
                name, {"name": name, "switchport": False, "fabric": False}
            )
            if line == "switchport":
                _require(not row["switchport"], "Duplicate IOS Instant Access member switchport")
                row["switchport"] = True
                return True
            if line == "switchport mode fex-fabric":
                _require(not row["fabric"], "Duplicate IOS Instant Access member fabric mode")
                row["fabric"] = True
                return True
            if match := _CHANNEL.fullmatch(line):
                _require("port-channel" not in row, "Duplicate IOS Instant Access channel-group")
                row["port-channel"] = _port_channel(int(match[1]))
                return True
            if line.startswith(("channel-group", "no channel-group", "switchport mode fex")):
                raise ConfigError("Malformed or unsupported IOS Instant Access member command")
            return False
        if header.lower().startswith(
            (
                "interface port-channel",
                "interface tengigabitethernet",
                "port-channel",
                "tengigabitethernet",
            )
        ):
            raise ConfigError("Malformed IOS Instant Access interface header")
        return False

    def data(self):
        if not self.parents and not self.members:
            return None
        _require(
            len(self.parents) <= 42, "IOS Instant Access supports at most 42 client port-channels"
        )
        _require(bool(self.parents), "IOS Instant Access members require a parent port-channel")
        fexes = set()
        rows = []
        for po, row in sorted(self.parents.items()):
            _require(
                row["switchport"] and row["fabric"] and "fex-id" in row,
                "IOS Instant Access parent requires switchport, fabric mode, and FEX association",
            )
            _require(row["fex-id"] not in fexes, "Duplicate IOS Instant Access FEX association")
            fexes.add(row["fex-id"])
            rows.append({"port-channel": po, "fex-id": row["fex-id"]})
        by_po = {row["port-channel"]: row for row in rows}
        for name, row in sorted(self.members.items()):
            _require(
                row["switchport"] and row["fabric"] and "port-channel" in row,
                "IOS Instant Access member requires switchport, fabric mode, and channel-group",
            )
            po = row["port-channel"]
            _require(
                po in by_po, "IOS Instant Access member requires a matching parent port-channel"
            )
            by_po[po].setdefault("member", []).append(name)
        for row in rows:
            row["member"] = sorted(row.get("member", []))
        result = {"profile": "ios", "client": rows}
        validate(result)
        return result


def validate(data):
    _require(
        isinstance(data, dict) and set(data) == {"profile", "client"} and data["profile"] == "ios",
        "IOS Instant Access settings require the classic IOS profile",
    )
    _require(
        isinstance(data["client"], list) and data["client"], "IOS Instant Access requires clients"
    )
    _require(
        len(data["client"]) <= 42, "IOS Instant Access supports at most 42 client port-channels"
    )
    pos, fexes, members = set(), set(), set()
    for row in data["client"]:
        _require(
            isinstance(row, dict) and set(row) == {"port-channel", "fex-id", "member"},
            "Invalid IOS Instant Access client",
        )
        po, fid = _port_channel(row["port-channel"]), _fex(row["fex-id"])
        _require(
            po not in pos and fid not in fexes, "Duplicate IOS Instant Access port-channel or FEX"
        )
        pos.add(po)
        fexes.add(fid)
        _require(isinstance(row["member"], list), "Invalid IOS Instant Access member list")
        for name in row["member"]:
            canonical = _member_name(name)
            _require(
                canonical == name and canonical not in members,
                "Duplicate or inconsistent IOS Instant Access member",
            )
            members.add(canonical)


def validate_device(data, device):
    validate(data)
    configs = {}
    seen = set()
    for row in device.get("interfaces", {}).get("interface", []):
        name = row["name"]
        identity = _interface_header("interface " + name)
        if identity and identity[0] == "port-channel":
            name = f"Port-channel{identity[1]}"
        elif identity and identity[0] == "member":
            name = identity[1]
        _require(name not in seen, "Duplicate IOS Instant Access interface alias")
        seen.add(name)
        # Typed interface keys must already be canonical. Native aliases
        # are normalized together with their descendants during preparation.
        configs[row["name"]] = row["config"]
    groups = {r["port-channel"] for r in data["client"]}
    for name in interface_commands("ios", data):
        config = configs.get(name)
        if (
            config is None
            or config.get("routed") is True
            or config.keys()
            & {
                "mode",
                "access-vlan",
                "native-vlan",
                "allowed-vlan",
                "address",
                "vrf",
                "port-security",
                "channel-group",
                "ospfv2",
                "ospfv3",
            }
        ):
            raise ConfigError("Instant Access requires a dedicated Layer 2 fabric interface")
    for config in configs.values():
        if config.get("channel-group", {}).get("id") in groups:
            raise ConfigError("Ordinary channel-group member conflicts with Instant Access")


def render_definitions(profile, data):
    validate(data)
    _require(profile == "ios", "IOS Instant Access cannot change profiles")
    return ""


def interface_commands(profile, data):
    validate(data)
    _require(profile == "ios", "IOS Instant Access cannot change profiles")
    result = {}
    for row in sorted(data["client"], key=lambda item: item["port-channel"]):
        result[f"Port-channel{row['port-channel']}"] = [
            "switchport",
            "switchport mode fex-fabric",
            f"fex associate {row['fex-id']}",
        ]
        for name in sorted(row["member"]):
            result[name] = [
                "switchport",
                "switchport mode fex-fabric",
                f"channel-group {row['port-channel']} mode on",
            ]
    return result


def render(profile, data):
    commands = interface_commands(profile, data)
    return "".join(
        f"interface {name}\n" + "".join(f" {command}\n" for command in rows)
        for name, rows in sorted(commands.items())
    )


def review(data):
    validate(data)
    return {"ios-instant-access-vss-parent-hardware-and-client-port-review-required"}
