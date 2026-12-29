"""Strict optional Ethernet breakout and lane-selection projection."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"ios", "iosxe", "eos", "nxos", "iosxr", "iosxe_sdwan"}
_IOS_FOURX = re.compile(
    r"hw-module (?:switch ([12]) )?slot (1[0-3]|[1-9]) operation-mode port-group ([1-4]) ([A-Za-z]+)\Z"
)
_IOS_FOURX_TYPES = {
    "tengigabitethernet": "TenGigabitEthernet",
    "fortygigabitethernet": "fortyGigabitEthernet",
}
_CISCO = re.compile(r"hw-module breakout module (1) port ([1-4](?:-[1-4])?) switch ([1-8])\Z")
_EOS = re.compile(r"hardware port-group (1) select (Et15/1-4|Et17-20)\Z")
_NXOS = re.compile(
    r"interface breakout module ([1-9][0-9]?) port ([1-9][0-9]{0,2}(?:-[1-9][0-9]{0,2})?) map (10g-4x|25g-4x)\Z"
)
_IOSXR = re.compile(
    r"hw-module port-range ([0-9]{1,3}) ([0-9]{1,3}) location (0/RP0/CPU0) mode (4x10|4x25)\Z"
)
_SDWAN = re.compile(r"hw-module subslot (0/2) breakout (10g) port (native_port_(?:0|4|8)|all)\Z")
_CISCO_HEAD = "hw-module breakout module"
_EOS_HEAD = "hardware port-group"
_NXOS_HEAD = "interface breakout module"
_IOSXR_HEAD = "hw-module port-range"
_SDWAN_HEAD = "hw-module subslot"


def _fail():
    raise ConfigError("Invalid or unsupported Ethernet breakout configuration")


def _ports(port_range: str) -> set[int]:
    if re.fullmatch(r"[1-4]", port_range):
        return {int(port_range)}
    if re.fullmatch(r"[1-4]-[1-4]", port_range):
        start, end = map(int, port_range.split("-"))
        if start < end:
            return set(range(start, end + 1))
    _fail()


def _port_numbers(port_range: str, *, minimum: int, maximum: int) -> set[int]:
    if not re.fullmatch(r"[1-9][0-9]{0,2}(?:-[1-9][0-9]{0,2})?", port_range):
        _fail()
    bounds = [int(part) for part in port_range.split("-")]
    if any(not minimum <= value <= maximum for value in bounds):
        _fail()
    if len(bounds) == 1:
        return {bounds[0]}
    if bounds[0] >= bounds[1] or bounds[1] - bounds[0] > 63:
        _fail()
    return set(range(bounds[0], bounds[1] + 1))


class Projection:
    """Consume documented global Ethernet lane selections for the selected profile."""

    def __init__(self, profile: str):
        if not isinstance(profile, str) or profile not in PROFILES:
            _fail()
        self.profile = profile
        self.entries: list[dict] = []

    def consume(self, statement) -> bool:
        if statement.parents:
            return False
        command = statement.command
        if not isinstance(command, str) or any(ord(char) < 32 for char in command):
            _fail()
        # Classic IOS has many unrelated hw-module commands. Claim only the
        # operation-mode port-group family; malformed members of that family
        # still fail closed below, while other commands reach their owners.
        if (
            self.profile == "ios"
            and command.startswith("hw-module ")
            and "operation-mode port-group" in command
        ):
            match = _IOS_FOURX.fullmatch(command)
            if not match:
                _fail()
            token = match[4]
            interface_type = _IOS_FOURX_TYPES.get(token.lower())
            if interface_type is None:
                _fail()
            item = {
                "context": "standalone" if match[1] is None else f"switch-{match[1]}",
                "slot": int(match[2]),
                "port-group": int(match[3]),
                "interface-type": interface_type,
            }
            candidate = {"profile": self.profile, "ios-port-group-operation": [*self.entries, item]}
            validate(candidate)
            self.entries.append(item)
            return True
        if self.profile == "iosxe" and command.startswith(_CISCO_HEAD):
            match = _CISCO.fullmatch(command)
            if not match:
                _fail()
            item = {
                "module": int(match[1]),
                "port-range": match[2],
                "switch": int(match[3]),
            }
            candidate = {"profile": self.profile, "module-breakout": [*self.entries, item]}
            validate(candidate)
            self.entries.append(item)
            return True
        if self.profile == "eos" and command.startswith(_EOS_HEAD):
            match = _EOS.fullmatch(command)
            if not match:
                _fail()
            item = {"group": int(match[1]), "mode": match[2]}
            candidate = {"profile": self.profile, "port-group": [*self.entries, item]}
            validate(candidate)
            self.entries.append(item)
            return True
        if self.profile == "nxos" and command.startswith(_NXOS_HEAD):
            match = _NXOS.fullmatch(command)
            if not match:
                _fail()
            item = {"module": int(match[1]), "port-range": match[2], "map": match[3]}
            candidate = {"profile": self.profile, "nxos-breakout": [*self.entries, item]}
            validate(candidate)
            self.entries.append(item)
            return True
        if self.profile == "iosxr" and command.startswith(_IOSXR_HEAD):
            match = _IOSXR.fullmatch(command)
            if not match:
                _fail()
            item = {
                "start-port": int(match[1]),
                "end-port": int(match[2]),
                "location": match[3],
                "mode": match[4],
            }
            candidate = {"profile": self.profile, "xr-port-range": [*self.entries, item]}
            validate(candidate)
            self.entries.append(item)
            return True
        if self.profile == "iosxe_sdwan" and command.startswith(_SDWAN_HEAD):
            match = _SDWAN.fullmatch(command)
            if not match:
                _fail()
            item = {"subslot": match[1], "speed": match[2], "port-id": match[3]}
            candidate = {"profile": self.profile, "sdwan-subslot-breakout": [*self.entries, item]}
            validate(candidate)
            self.entries.append(item)
            return True
        return False

    def data(self) -> dict | None:
        if not self.entries:
            return None
        key = {
            "ios": "ios-port-group-operation",
            "iosxe": "module-breakout",
            "eos": "port-group",
            "nxos": "nxos-breakout",
            "iosxr": "xr-port-range",
            "iosxe_sdwan": "sdwan-subslot-breakout",
        }[self.profile]
        result = {"profile": self.profile, key: list(self.entries)}
        return validate(result)


def validate(data: dict) -> dict:
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("profile"), str)
        or data["profile"] not in PROFILES
    ):
        _fail()
    profile = data["profile"]
    key = {
        "ios": "ios-port-group-operation",
        "iosxe": "module-breakout",
        "eos": "port-group",
        "nxos": "nxos-breakout",
        "iosxr": "xr-port-range",
        "iosxe_sdwan": "sdwan-subslot-breakout",
    }[profile]
    if set(data) != {"profile", key} or not isinstance(data[key], list) or not data[key]:
        _fail()
    entries = data[key]
    if profile == "ios":
        contexts: set[str] = set()
        slot_types: dict[int, str] = {}
        occupied: set[tuple[str, int, int]] = set()
        for item in entries:
            if (
                not isinstance(item, dict)
                or set(item) != {"context", "slot", "port-group", "interface-type"}
                or not isinstance(item["context"], str)
                or item["context"] not in {"standalone", "switch-1", "switch-2"}
                or type(item["slot"]) is not int
                or not 1 <= item["slot"] <= 13
                or type(item["port-group"]) is not int
                or not isinstance(item["interface-type"], str)
                or item["interface-type"] not in {"TenGigabitEthernet", "fortyGigabitEthernet"}
            ):
                _fail()
            maximum = 2 if item["interface-type"] == "TenGigabitEthernet" else 4
            if not 1 <= item["port-group"] <= maximum:
                _fail()
            if item["interface-type"] == "fortyGigabitEthernet" and item["context"] != "standalone":
                _fail()
            key_tuple = (item["context"], item["slot"], item["port-group"])
            if key_tuple in occupied:
                _fail()
            occupied.add(key_tuple)
            previous_type = slot_types.setdefault(item["slot"], item["interface-type"])
            if previous_type != item["interface-type"]:
                _fail()
            contexts.add(item["context"])
        if "standalone" in contexts and len(contexts) > 1:
            _fail()
    elif profile == "iosxe":
        occupied: dict[tuple[int, int], set[int]] = {}
        for item in entries:
            if (
                not isinstance(item, dict)
                or set(item) != {"module", "port-range", "switch"}
                or type(item["module"]) is not int
                or item["module"] != 1
                or type(item["switch"]) is not int
                or not 1 <= item["switch"] <= 8
                or not isinstance(item["port-range"], str)
            ):
                _fail()
            ports = _ports(item["port-range"])
            key_tuple = (item["switch"], item["module"])
            previous = occupied.setdefault(key_tuple, set())
            if previous & ports:
                _fail()
            previous.update(ports)
    elif profile == "eos":
        groups: set[int] = set()
        for item in entries:
            if (
                not isinstance(item, dict)
                or set(item) != {"group", "mode"}
                or type(item["group"]) is not int
                or item["group"] != 1
                or item["group"] in groups
                or not isinstance(item["mode"], str)
                or item["mode"] not in {"Et15/1-4", "Et17-20"}
            ):
                _fail()
            groups.add(item["group"])
    elif profile == "nxos":
        occupied: dict[int, set[int]] = {}
        for item in entries:
            if (
                not isinstance(item, dict)
                or set(item) != {"module", "port-range", "map"}
                or type(item["module"]) is not int
                or item["module"] != 1
                or not isinstance(item["port-range"], str)
                or not isinstance(item["map"], str)
                or item["map"] not in {"10g-4x", "25g-4x"}
            ):
                _fail()
            ports = _port_numbers(item["port-range"], minimum=1, maximum=64)
            previous = occupied.setdefault(item["module"], set())
            if previous & ports:
                _fail()
            previous.update(ports)
    elif profile == "iosxr":
        occupied: set[int] = set()
        for item in entries:
            if (
                not isinstance(item, dict)
                or set(item) != {"start-port", "end-port", "location", "mode"}
                or type(item["start-port"]) is not int
                or type(item["end-port"]) is not int
                or not 0 <= item["start-port"] <= 254
                or not 1 <= item["end-port"] <= 255
                or item["start-port"] % 2 != 0
                or item["end-port"] % 2 != 1
                or item["end-port"] != item["start-port"] + 1
                or not isinstance(item["location"], str)
                or item["location"] != "0/RP0/CPU0"
                or not isinstance(item["mode"], str)
                or item["mode"] not in {"4x10", "4x25"}
            ):
                _fail()
            ports = set(range(item["start-port"], item["end-port"] + 1))
            if occupied & ports:
                _fail()
            occupied.update(ports)
    elif profile == "iosxe_sdwan":
        ports: set[str] = set()
        for item in entries:
            if (
                not isinstance(item, dict)
                or set(item) != {"subslot", "speed", "port-id"}
                or not isinstance(item["subslot"], str)
                or item["subslot"] != "0/2"
                or not isinstance(item["speed"], str)
                or item["speed"] != "10g"
                or not isinstance(item["port-id"], str)
                or item["port-id"] not in {"native_port_0", "native_port_4", "native_port_8", "all"}
            ):
                _fail()
            selected = (
                {"native_port_0", "native_port_4", "native_port_8"}
                if item["port-id"] == "all"
                else {item["port-id"]}
            )
            if ports & selected:
                _fail()
            ports.update(selected)
    return data


def render(profile: str, data: dict) -> str:
    validate(data)
    if data["profile"] != profile:
        _fail()
    if profile == "ios":
        lines = []
        for item in data["ios-port-group-operation"]:
            prefix = "hw-module "
            if item["context"] != "standalone":
                prefix += f"{item['context'].replace('-', ' ')} "
            lines.append(
                f"{prefix}slot {item['slot']} operation-mode port-group {item['port-group']} {item['interface-type']}"
            )
    elif profile == "iosxe":
        lines = [
            f"hw-module breakout module {item['module']} port {item['port-range']} switch {item['switch']}"
            for item in data["module-breakout"]
        ]
    elif profile == "eos":
        lines = [
            f"hardware port-group {item['group']} select {item['mode']}"
            for item in data["port-group"]
        ]
    elif profile == "nxos":
        lines = [
            f"interface breakout module {item['module']} port {item['port-range']} map {item['map']}"
            for item in data["nxos-breakout"]
        ]
    elif profile == "iosxr":
        lines = [
            f"hw-module port-range {item['start-port']} {item['end-port']} location {item['location']} mode {item['mode']}"
            for item in data["xr-port-range"]
        ]
    elif profile == "iosxe_sdwan":
        lines = [
            f"hw-module subslot {item['subslot']} breakout {item['speed']} port {item['port-id']}"
            for item in data["sdwan-subslot-breakout"]
        ]
    else:
        _fail()
    return "\n".join(lines) + "\n"
