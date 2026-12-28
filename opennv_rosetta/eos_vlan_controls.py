"""Strict EOS VLAN and interface controls used by an MLAG peer VLAN."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"eos"}
KEY = "eos-vlan-controls"
_VLAN = re.compile(r"vlan ([1-9][0-9]{0,3})")
_PORT_CHANNEL = re.compile(r"Port-Channel([1-9][0-9]{0,5})")
_SVI = re.compile(r"Vlan([1-9][0-9]{0,3})")
_GROUP = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")


def _require(condition: bool, message: str = "Invalid EOS VLAN control") -> None:
    if not condition:
        raise ConfigError(message)


def _vlan_id(value) -> bool:
    return type(value) is int and 1 <= value <= 4094


def _group(value) -> bool:
    return isinstance(value, str) and _GROUP.fullmatch(value) is not None


def _port_channel(value) -> bool:
    if not isinstance(value, str):
        return False
    match = _PORT_CHANNEL.fullmatch(value)
    return match is not None and 1 <= int(match[1]) <= 999999


class Projection:
    def __init__(self, platform: str):
        self.platform = platform
        self.vlan_groups = []
        self.interface_groups = []
        self.autostate_disabled = []
        self.stp_disabled = []

    def consume(self, statement) -> bool:
        if self.platform != "eos":
            return False
        command, parents = statement.command, statement.parents

        if not parents:
            if command.startswith(("no spanning-tree vlan-id", "spanning-tree vlan-id")):
                match = re.fullmatch(r"(no )?spanning-tree vlan-id ([1-9][0-9]{0,3})", command)
                _require(match is not None, "EOS VLAN control requires one canonical VLAN ID")
                vlan_id = int(match[2])
                _require(1 <= vlan_id <= 4094, "Invalid EOS VLAN ID")
                _require(
                    match[1] == "no ",
                    "Positive spanning-tree VLAN setting conflicts with this projection",
                )
                _require(
                    vlan_id not in self.stp_disabled, "Repeated EOS spanning-tree VLAN setting"
                )
                self.stp_disabled.append(vlan_id)
                return True
            return False

        if len(parents) != 1:
            if command.startswith(
                ("trunk group", "switchport trunk group", "no autostate", "autostate")
            ):
                raise ConfigError("EOS VLAN control has unsupported nested scope")
            return False

        parent = parents[0]
        vlan_context = _VLAN.fullmatch(parent)
        if parent.startswith("vlan ") and command.startswith(
            ("trunk group", "no trunk group", "default trunk group")
        ):
            _require(vlan_context is not None, "Invalid EOS VLAN context")
            vlan_id = int(vlan_context[1])
            _require(1 <= vlan_id <= 4094, "Invalid EOS VLAN ID")
            match = re.fullmatch(r"trunk group ([A-Za-z0-9][A-Za-z0-9_.-]{0,63})", command)
            _require(match is not None, "Invalid EOS trunk-group command")
            group = match[1]
            _require(
                not any(
                    item["vlan-id"] == vlan_id and item["name"] == group
                    for item in self.vlan_groups
                ),
                "Repeated EOS VLAN trunk group",
            )
            self.vlan_groups.append({"vlan-id": vlan_id, "name": group})
            return True

        if parent.startswith("interface "):
            name = parent[len("interface ") :]
            if command.startswith(
                (
                    "switchport trunk group",
                    "no switchport trunk group",
                    "default switchport trunk group",
                )
            ):
                _require(
                    _port_channel(name),
                    "EOS trunk group requires a canonical Port-Channel interface",
                )
                match = re.fullmatch(
                    r"switchport trunk group ([A-Za-z0-9][A-Za-z0-9_.-]{0,63})", command
                )
                _require(match is not None, "Invalid EOS interface trunk-group command")
                group = match[1]
                _require(
                    not any(
                        item["interface"] == name and item["name"] == group
                        for item in self.interface_groups
                    ),
                    "Repeated EOS interface trunk group",
                )
                self.interface_groups.append({"interface": name, "name": group})
                return True
            if command in {"no autostate", "autostate", "default autostate"} and name.startswith(
                "Vlan"
            ):
                match = _SVI.fullmatch(name)
                _require(match is not None, "Invalid EOS SVI interface")
                vlan_id = int(match[1])
                _require(1 <= vlan_id <= 4094, "Invalid EOS SVI VLAN ID")
                _require(command == "no autostate", "Only explicit EOS no autostate is projected")
                _require(
                    vlan_id not in self.autostate_disabled, "Repeated EOS SVI autostate setting"
                )
                self.autostate_disabled.append(vlan_id)
                return True
        return False

    def data(self) -> dict | None:
        if not any(
            (self.vlan_groups, self.interface_groups, self.autostate_disabled, self.stp_disabled)
        ):
            return None
        data = {"profile": "eos"}
        if self.vlan_groups:
            data["vlan-trunk-groups"] = list(self.vlan_groups)
        if self.interface_groups:
            data["interface-trunk-groups"] = list(self.interface_groups)
        if self.autostate_disabled:
            data["autostate-disabled"] = list(self.autostate_disabled)
        if self.stp_disabled:
            data["stp-disabled-vlans"] = list(self.stp_disabled)
        validate(data)
        return data


def validate(data: dict) -> None:
    keys = {
        "profile",
        "vlan-trunk-groups",
        "interface-trunk-groups",
        "autostate-disabled",
        "stp-disabled-vlans",
    }
    _require(isinstance(data, dict) and set(data) <= keys and "profile" in data)
    _require(data["profile"] == "eos")
    _require(any(key in data for key in keys - {"profile"}), "Empty EOS VLAN control projection")
    for key in ("vlan-trunk-groups", "interface-trunk-groups"):
        if key not in data:
            continue
        records = data[key]
        _require(isinstance(records, list) and records)
        expected = {"vlan-id", "name"} if key == "vlan-trunk-groups" else {"interface", "name"}
        seen = set()
        for record in records:
            _require(isinstance(record, dict) and set(record) == expected)
            if key == "vlan-trunk-groups":
                _require(_vlan_id(record["vlan-id"]))
                identity = (record["vlan-id"], record["name"])
            else:
                _require(_port_channel(record["interface"]))
                identity = (record["interface"], record["name"])
            _require(_group(record["name"]) and identity not in seen)
            seen.add(identity)
    for key in ("autostate-disabled", "stp-disabled-vlans"):
        if key not in data:
            continue
        values = data[key]
        _require(isinstance(values, list) and values)
        _require(all(_vlan_id(value) for value in values) and len(values) == len(set(values)))


def vlan_ids(data: dict) -> set[int]:
    validate(data)
    return {record["vlan-id"] for record in data.get("vlan-trunk-groups", [])}


def vlan_lines(profile: str, vlan_id: int, data: dict) -> list[str]:
    validate(data)
    _require(profile == data["profile"], "EOS VLAN controls require their original profile")
    return [
        f"trunk group {row['name']}"
        for row in data.get("vlan-trunk-groups", [])
        if row["vlan-id"] == vlan_id
    ]


def interface_names(data: dict) -> set[str]:
    validate(data)
    result = {row["interface"] for row in data.get("interface-trunk-groups", [])}
    result.update(f"Vlan{value}" for value in data.get("autostate-disabled", []))
    return result


def interface_lines(profile: str, name: str, data: dict) -> list[str]:
    validate(data)
    _require(profile == data["profile"], "EOS VLAN controls require their original profile")
    lines = [
        f"switchport trunk group {row['name']}"
        for row in data.get("interface-trunk-groups", [])
        if row["interface"] == name
    ]
    match = _SVI.fullmatch(name)
    if match and int(match[1]) in data.get("autostate-disabled", []):
        lines.append("no autostate")
    return lines


def render_definitions(profile: str, data: dict) -> str:
    """Render global definitions only, for integration with normal VLAN/interface renderers."""
    validate(data)
    _require(profile == data["profile"], "EOS VLAN controls require their original profile")
    lines = [
        f"no spanning-tree vlan-id {value}" for value in sorted(data.get("stp-disabled-vlans", []))
    ]
    return "\n".join(lines) + ("\n" if lines else "")


def render(profile: str, data: dict) -> str:
    validate(data)
    _require(profile == data["profile"], "EOS VLAN controls require their original profile")
    lines = []
    for vlan_id in sorted(vlan_ids(data)):
        lines.append(f"vlan {vlan_id}")
        lines.extend(f" {line}" for line in vlan_lines(profile, vlan_id, data))
        lines.append("!")
    for name in sorted(interface_names(data)):
        lines.append(f"interface {name}")
        lines.extend(f" {line}" for line in interface_lines(profile, name, data))
        lines.append("!")
    lines.extend(render_definitions(profile, data).splitlines())
    return "\n".join(lines) + ("\n" if lines else "")
