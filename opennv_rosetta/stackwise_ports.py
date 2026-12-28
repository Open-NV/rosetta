"""Strict IOS XE StackWise Virtual physical link interface settings."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"iosxe"}
KEY = "stackwise-ports"

# Cover only canonical physical Catalyst Ethernet names with switch 1 or 2 in
# the first component. Logical port-channels and breakout subinterfaces are
# intentionally outside this projection.
INTERFACE = re.compile(
    r"(?:GigabitEthernet|TenGigabitEthernet|TwentyFiveGigE|"
    r"FortyGigabitEthernet|HundredGigE)"
    r"[12]/(?:0|[1-9][0-9]*)/(?:0|[1-9][0-9]*)"
)


def _require(
    test: bool, message: str = "Invalid or unsupported StackWise Virtual port setting"
) -> None:
    if not test:
        raise ConfigError(message)


def _name(value: object) -> str:
    _require(
        isinstance(value, str) and bool(INTERFACE.fullmatch(value)),
        "Invalid StackWise Virtual Ethernet interface",
    )
    return value


def _link_id(value: object) -> int:
    _require(
        type(value) is int and 1 <= value <= 255,
        "Expected StackWise Virtual link ID from 1 through 255",
    )
    return value


def _insert(row: dict, key: str, value: object) -> None:
    _require(key not in row, "Repeated StackWise Virtual interface setting")
    row[key] = value


class Projection:
    def __init__(self, profile: str):
        _require(
            isinstance(profile, str) and profile in PROFILES,
            "StackWise Virtual ports require autonomous IOS XE",
        )
        self.profile = profile
        self.interfaces: dict[str, dict] = {}

    def consume(self, statement) -> bool:
        command = statement.command
        if not command.startswith(("stackwise-virtual", "no stackwise-virtual")):
            return False
        parents = statement.parents
        _require(
            len(parents) == 1 and parents[0].startswith("interface "),
            "StackWise Virtual port settings require interface scope",
        )
        name = _name(parents[0][len("interface ") :])
        row = self.interfaces.setdefault(name, {"name": name})
        if command == "stackwise-virtual dual-active-detection":
            _require("stackwise-virtual-link" not in row, "An interface cannot be both SVL and DAD")
            _insert(row, "dual-active-detection", True)
            return True
        match = re.fullmatch(r"stackwise-virtual link ([1-9][0-9]{0,2})", command)
        _require(match is not None, "Malformed StackWise Virtual interface command")
        _require("dual-active-detection" not in row, "An interface cannot be both SVL and DAD")
        _insert(row, "stackwise-virtual-link", _link_id(int(match[1])))
        return True

    def data(self) -> dict | None:
        if not self.interfaces:
            return None
        result = {"profile": self.profile, "interface": list(self.interfaces.values())}
        validate(result)
        return result


def validate(data: dict) -> None:
    _require(
        isinstance(data, dict)
        and isinstance(data.get("profile"), str)
        and data["profile"] in PROFILES
    )
    _require(set(data) == {"profile", "interface"})
    rows = data["interface"]
    _require(isinstance(rows, list) and bool(rows) and len(rows) <= 256)
    seen = set()
    for row in rows:
        _require(
            isinstance(row, dict)
            and set(row) <= {"name", "stackwise-virtual-link", "dual-active-detection"}
        )
        _require("name" in row and len(row) == 2)
        name = _name(row["name"])
        _require(name not in seen, "Repeated StackWise Virtual interface")
        seen.add(name)
        has_link = "stackwise-virtual-link" in row
        has_dad = "dual-active-detection" in row
        _require(has_link != has_dad, "An interface must have exactly one StackWise Virtual role")
        if has_link:
            _link_id(row["stackwise-virtual-link"])
        else:
            _require(row["dual-active-detection"] is True, "Dual-active-detection must be true")


def validate_device(data, device):
    validate(data)
    roles = {row["name"] for row in data["interface"]}
    for port in device.get("interfaces", {}).get("interface", []):
        name = port["name"]
        if name.split(".")[0] in roles:
            _require(
                name in roles and port["config"].keys() <= {"name", "description", "enabled"},
                "StackWise Virtual links and detection ports require dedicated Ethernet ports",
            )


def render_definitions(profile, data):
    validate(data)
    _require(profile == data["profile"])
    return ""


def interface_names(data: dict) -> list[str]:
    validate(data)
    return [row["name"] for row in data["interface"]]


def interface_lines(profile: str, name: str, data: dict) -> list[str]:
    validate(data)
    _require(profile == data["profile"], "StackWise Virtual port data requires its source profile")
    name = _name(name)
    row = next((item for item in data["interface"] if item["name"] == name), None)
    if row is None:
        return []
    if "stackwise-virtual-link" in row:
        return [f"stackwise-virtual link {row['stackwise-virtual-link']}"]
    return ["stackwise-virtual dual-active-detection"]


def render(profile: str, data: dict) -> str:
    validate(data)
    _require(profile == data["profile"], "StackWise Virtual port data requires its source profile")
    return "".join(
        f"interface {row['name']}\n {interface_lines(profile, row['name'], data)[0]}\n"
        for row in data["interface"]
    )
