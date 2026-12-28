"""A literal, non-expanding subset of IOS XR configuration groups."""

from __future__ import annotations

import re

from .model import ConfigError
from .xr_interfaces import BUNDLE, ETHERNET

PROFILES = {"iosxr"}
KEY = "xr-config-groups"
_GROUP = r"[A-Za-z][A-Za-z0-9_.-]{0,31}"
_GROUP_RE = re.compile(_GROUP)
_ETHERNET_RE = re.compile(ETHERNET)
_BUNDLE_RE = re.compile(BUNDLE)
_MTU_RE = re.compile(r"mtu (0|[1-9][0-9]{0,4})")


def require(
    condition: bool, message: str = "Unsupported IOS XR configuration group syntax"
) -> None:
    if not condition:
        raise ConfigError(message)


def _target(value: str) -> bool:
    return isinstance(value, str) and bool(
        _ETHERNET_RE.fullmatch(value)
        or (_BUNDLE_RE.fullmatch(value) and int(value.removeprefix("Bundle-Ether")) <= 65535)
    )


def _validate_target(target: str) -> None:
    require(
        _target(target), "Configuration groups require a literal Ethernet or Bundle-Ether target"
    )


def validate(data: dict) -> None:
    require(
        isinstance(data, dict) and set(data) == {"profile", "xr-group-definition", "apply-groups"}
    )
    require(data["profile"] == "iosxr")
    groups, applied = data["xr-group-definition"], data["apply-groups"]
    require(isinstance(groups, list) and isinstance(applied, list))
    group_names = set()
    for group in groups:
        require(isinstance(group, dict) and set(group) == {"name", "xr-group-interface"})
        name = group["name"]
        require(isinstance(name, str) and _GROUP_RE.fullmatch(name) and name not in group_names)
        group_names.add(name)
        interfaces = group["xr-group-interface"]
        require(isinstance(interfaces, list) and interfaces)
        targets = set()
        for interface in interfaces:
            require(
                isinstance(interface, dict)
                and set(interface) <= {"name", "mtu", "description"}
                and "name" in interface
            )
            target = interface["name"]
            _validate_target(target)
            require(target not in targets and len(interface) > 1)
            targets.add(target)
            if "mtu" in interface:
                require(type(interface["mtu"]) is int and 64 <= interface["mtu"] <= 65535)
            if "description" in interface:
                description = interface["description"]
                require(
                    isinstance(description, str)
                    and description
                    and description.isprintable()
                    and description == description.strip()
                )
    require(len(applied) <= 8)
    require(all(isinstance(name, str) and _GROUP_RE.fullmatch(name) for name in applied))
    require(len(applied) == len(set(applied)))
    require(groups or applied)


class Projection:
    def __init__(self, profile: str):
        require(profile == "iosxr")
        self.groups: dict[str, dict] = {}
        self.apply_groups: list[str] | None = None
        self.open_group: str | None = None

    def consume(self, statement) -> bool:
        command, parents = statement.command, statement.parents

        if self.open_group is not None:
            if not parents and command == "end-group":
                self.open_group = None
                return True
            require(
                bool(parents) and parents[0] == f"group {self.open_group}",
                "Missing IOS XR end-group",
            )
        elif command == "end-group" or (parents and parents[0].startswith("group ")):
            raise ConfigError("IOS XR group statement outside a group")

        if not parents:
            if match := re.fullmatch(rf"group ({_GROUP})", command):
                name = match[1]
                require(name not in self.groups, "Repeated IOS XR configuration group")
                self.open_group = name
                self.groups[name] = {"name": name, "xr-group-interface": []}
                return True
            if command.startswith("group "):
                raise ConfigError(
                    "IOS XR configuration group name must be a literal safe identifier"
                )
            if command.startswith("no group"):
                raise ConfigError("Removal of an IOS XR configuration group is not modeled")
            if command.startswith("apply-group"):
                match = re.fullmatch(rf"apply-group ({_GROUP}(?: {_GROUP}){{0,7}})", command)
                require(
                    match is not None,
                    "Top-level apply-group must contain one through eight literal names",
                )
                names = match[1].split()
                require(len(names) == len(set(names)), "Repeated IOS XR apply-group name")
                require(self.apply_groups is None, "Repeated top-level IOS XR apply-group")
                self.apply_groups = names
                return True
            return False

        if len(parents) == 1 and (group_match := re.fullmatch(rf"group ({_GROUP})", parents[0])):
            group = self.groups.get(group_match[1])
            require(
                group is not None, "Configuration-group interface has no matching group definition"
            )
            if command.startswith("interface "):
                target = command[len("interface ") :]
                _validate_target(target)
                require(
                    not any(row["name"] == target for row in group["xr-group-interface"]),
                    "Repeated interface in IOS XR configuration group",
                )
                group["xr-group-interface"].append({"name": target})
                return True
            raise ConfigError("Only literal interface targets are modeled under IOS XR groups")

        if len(parents) == 2 and (group_match := re.fullmatch(rf"group ({_GROUP})", parents[0])):
            group = self.groups.get(group_match[1])
            require(
                group is not None, "Configuration-group interface has no matching group definition"
            )
            target_match = re.fullmatch(r"interface (.+)", parents[1])
            require(
                target_match is not None, "Invalid IOS XR configuration-group interface context"
            )
            target = target_match[1]
            _validate_target(target)
            row = next(
                (item for item in group["xr-group-interface"] if item["name"] == target), None
            )
            require(row is not None, "IOS XR group interface setting has no target")
            if mtu := _MTU_RE.fullmatch(command):
                value = int(mtu[1])
                require(64 <= value <= 65535, "IOS XR MTU must be in range 64 through 65535")
                require("mtu" not in row, "Repeated IOS XR group MTU")
                row["mtu"] = value
                return True
            if command.startswith("description"):
                description = re.fullmatch(r"description (.+)", command)
                require(description is not None, "Empty IOS XR group description")
                value = description[1]
                require(not any(c in value for c in "\r\n\x00"), "Invalid IOS XR group description")
                require("description" not in row, "Repeated IOS XR group description")
                row["description"] = value
                return True
            raise ConfigError("Only mtu and description are modeled under IOS XR group interfaces")

        if any(parent.startswith("group ") for parent in parents):
            raise ConfigError("Unsupported IOS XR configuration-group scope")
        return False

    def data(self) -> dict | None:
        groups = list(self.groups.values())
        applied = self.apply_groups or []
        if not groups and not applied:
            return None
        require(self.open_group is None, "Every IOS XR configuration group must end with end-group")
        data = {"profile": "iosxr", "xr-group-definition": groups, "apply-groups": applied}
        validate(data)
        return data


def render(profile: str, data: dict) -> str:
    require(profile == "iosxr")
    validate(data)
    lines = []
    for group in data["xr-group-definition"]:
        lines.append(f"group {group['name']}")
        for interface in group["xr-group-interface"]:
            lines.append(f" interface {interface['name']}")
            if "mtu" in interface:
                lines.append(f"  mtu {interface['mtu']}")
            if "description" in interface:
                lines.append(f"  description {interface['description']}")
            lines.append(" !")
        lines.append("end-group")
    if data["apply-groups"]:
        lines.append("apply-group " + " ".join(data["apply-groups"]))
    return "\n".join(lines) + "\n"
