"""Qualified IOS XE Catalyst SD-WAN application redundancy groups."""

from __future__ import annotations

import re

from .model import ConfigError
from .sdwan import is_service_vpn

PROFILES = {"iosxe_sdwan"}
KEY = "managed-ha"
GROUP = re.compile(r"group ([1-2])")
ETHERNET = re.compile(
    r"(?:GigabitEthernet|TenGigabitEthernet|TwentyFiveGigE|FortyGigabitEthernet|HundredGigE)"
    r"(?:0|[1-9][0-9]*)(?:/(?:0|[1-9][0-9]*)){0,3}(?:\.[1-9][0-9]{0,3})?|Port-channel[1-9][0-9]{0,3}"
)
TRACKER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")


def _integer(value, minimum=1, maximum=65535):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ConfigError("Managed HA numeric value outside conservative bounds")


def _interface(value):
    if not isinstance(value, str) or not ETHERNET.fullmatch(value):
        raise ConfigError("Managed HA requires a qualified Ethernet interface name")


def _group_id(value):
    _integer(value, 1, 2)


def _add(row, key, value):
    if key in row:
        raise ConfigError("Repeated managed HA setting")
    row[key] = value


class Projection:
    def __init__(self, platform):
        if platform not in PROFILES:
            raise ConfigError("Managed HA requires the IOS XE Catalyst SD-WAN profile")
        self.profile = platform
        self.redundancy = False
        self.application = False
        self.groups = {}
        self.riis = []

    def consume(self, stmt):
        command, parents = stmt.command, stmt.parents
        if command.startswith("redundancy rii"):
            if len(parents) != 1 or not parents[0].startswith("interface "):
                raise ConfigError("Redundancy RII requires interface configuration scope")
            name = parents[0][len("interface ") :]
            _interface(name)
            match = re.fullmatch(r"redundancy rii ([1-9][0-9]{0,4})", command)
            if not match:
                raise ConfigError("Malformed redundancy RII setting")
            value = int(match[1])
            _integer(value, 1, 65535)
            self.riis.append({"interface": name, "id": value})
            return True
        if not parents and command == "redundancy":
            if self.redundancy:
                raise ConfigError("Repeated redundancy context")
            self.redundancy = True
            return True
        if parents == ("redundancy",) and command == "application redundancy":
            if not self.redundancy:
                raise ConfigError("Application redundancy requires its parent context")
            if self.application:
                raise ConfigError("Repeated application redundancy context")
            self.application = True
            return True
        if not self.application:
            return False
        root = ("redundancy", "application redundancy")
        if parents == root:
            match = GROUP.fullmatch(command)
            if not match:
                if command.startswith("group"):
                    raise ConfigError("Malformed managed HA group identifier")
                return False
            group_id = int(match[1])
            if group_id in self.groups:
                raise ConfigError("Repeated managed HA group")
            self.groups[group_id] = {"id": group_id}
            return True
        if len(parents) != 3 or parents[:2] != root:
            if parents[:2] == root or (parents and parents[0] == "redundancy"):
                raise ConfigError("Unsupported managed HA hierarchy")
            return False
        match = GROUP.fullmatch(parents[2])
        if not match:
            raise ConfigError("Malformed managed HA group context")
        group_id = int(match[1])
        if group_id not in self.groups:
            raise ConfigError("Managed HA setting precedes its group")
        row = self.groups[group_id]
        if command == "preempt":
            _add(row, "preempt", True)
            return True
        if command == "path-optimization":
            _add(row, "path-optimization", True)
            return True
        if command == "asymmetric-routing always-divert enable":
            _add(row, "always-divert", True)
            return True
        if match := re.fullmatch(r"init-role (active|standby)", command):
            _add(row, "init-role", match[1])
            return True
        if match := re.fullmatch(r"control (\S+) protocol ([1-9][0-9]{0,4})", command):
            _interface(match[1])
            protocol = int(match[2])
            _integer(protocol, 1, 65535)
            _add(row, "control", {"interface": match[1], "protocol": protocol})
            return True
        if match := re.fullmatch(r"data (\S+)", command):
            _interface(match[1])
            _add(row, "data-interface", match[1])
            return True
        if match := re.fullmatch(r"asymmetric-routing interface (\S+)", command):
            _interface(match[1])
            values = row.setdefault("asymmetric-routing-interface", [])
            if match[1] in values:
                raise ConfigError("Repeated asymmetric-routing interface")
            values.append(match[1])
            return True
        if match := re.fullmatch(r"track ([1-9][0-9]{0,4}) (\S+)", command):
            number = int(match[1])
            _integer(number, 1, 65535)
            if not TRACKER.fullmatch(match[2]):
                raise ConfigError("Invalid managed HA tracker name")
            values = row.setdefault("track", [])
            if any(item["id"] == number for item in values):
                raise ConfigError("Repeated managed HA tracking object")
            values.append({"id": number, "name": match[2]})
            return True
        if match := re.fullmatch(r"vpn ([1-9][0-9]{0,4})", command):
            number = int(match[1])
            _integer(number, 1, 65535)
            values = row.setdefault("vpn", [])
            if number in values:
                raise ConfigError("Repeated managed HA VPN")
            values.append(number)
            return True
        if match := re.fullmatch(r"track-enable ([1-9][0-9]{0,4})", command):
            number = int(match[1])
            _integer(number, 1, 65535)
            _add(row, "track-enable", number)
            return True
        raise ConfigError("Unsupported managed HA group setting")

    def data(self):
        if self.redundancy and not self.application:
            raise ConfigError("Managed redundancy context is incomplete")
        if any(len(row) == 1 for row in self.groups.values()):
            raise ConfigError("Managed HA group has no settings")
        if not self.groups and not self.riis and not self.application:
            return None
        value = {"profile": self.profile}
        if self.groups:
            value["group"] = [self.groups[key] for key in sorted(self.groups)]
        elif self.application:
            # The parent scope is a qualified command in its own right. Keep
            # it explicit so it cannot be mistaken for a configured HA group.
            value["application-enabled"] = True
        if self.riis:
            value["rii"] = list(self.riis)
        validate(value)
        return value


def validate(data):
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("profile"), str)
        or data["profile"] not in PROFILES
    ):
        raise ConfigError("Invalid managed HA profile")
    if data.keys() - {"profile", "group", "rii", "application-enabled"} or not (
        {"group", "rii", "application-enabled"} & data.keys()
    ):
        raise ConfigError("Unsupported or empty managed HA setting")
    if "application-enabled" in data and (
        data["application-enabled"] is not True or "group" in data
    ):
        raise ConfigError("Application scope must be explicit and parent-only")
    groups = data.get("group", [])
    if not isinstance(groups, list) or len(groups) > 2 or ("group" in data and not groups):
        raise ConfigError("Managed HA accepts at most two groups")
    used_ids = set()
    used_vpns = set()
    for row in groups:
        if not isinstance(row, dict) or not {"id"} <= set(row):
            raise ConfigError("Invalid managed HA group")
        if len(row) == 1:
            raise ConfigError("Managed HA group has no settings")
        allowed = {
            "id",
            "init-role",
            "preempt",
            "path-optimization",
            "control",
            "data-interface",
            "asymmetric-routing-interface",
            "always-divert",
            "track",
            "vpn",
            "track-enable",
        }
        if row.keys() - allowed:
            raise ConfigError("Unsupported managed HA group setting")
        _group_id(row["id"])
        if row["id"] in used_ids:
            raise ConfigError("Repeated managed HA group")
        used_ids.add(row["id"])
        if "init-role" in row and row["init-role"] not in {"active", "standby"}:
            raise ConfigError("Invalid managed HA initial role")
        for key in ("preempt", "path-optimization", "always-divert"):
            if key in row and row[key] is not True:
                raise ConfigError("Invalid managed HA boolean setting")
        control = row.get("control")
        if "control" in row:
            if not isinstance(control, dict) or set(control) != {"interface", "protocol"}:
                raise ConfigError("Incomplete managed HA control interface")
            _interface(control["interface"])
            _integer(control["protocol"])
        if "data-interface" in row:
            _interface(row["data-interface"])
        asymmetric = row.get("asymmetric-routing-interface", [])
        if (
            not isinstance(asymmetric, list)
            or len(asymmetric) > 8
            or ("asymmetric-routing-interface" in row and not asymmetric)
        ):
            raise ConfigError("Invalid managed HA asymmetric-routing interfaces")
        for name in asymmetric:
            _interface(name)
        if len(set(asymmetric)) != len(asymmetric):
            raise ConfigError("Repeated asymmetric-routing interface")
        tracks = row.get("track", [])
        if not isinstance(tracks, list) or len(tracks) > 16 or ("track" in row and not tracks):
            raise ConfigError("Invalid managed HA tracking objects")
        seen_tracks = set()
        for track in tracks:
            if not isinstance(track, dict) or set(track) != {"id", "name"}:
                raise ConfigError("Invalid managed HA tracking object")
            _integer(track["id"])
            if (
                track["id"] in seen_tracks
                or not isinstance(track["name"], str)
                or not TRACKER.fullmatch(track["name"])
            ):
                raise ConfigError("Repeated or invalid managed HA tracking object")
            seen_tracks.add(track["id"])
        vpns = row.get("vpn", [])
        if not isinstance(vpns, list) or len(vpns) > 64 or ("vpn" in row and not vpns):
            raise ConfigError("Invalid managed HA VPN list")
        for vpn in vpns:
            _integer(vpn)
            if not is_service_vpn(str(vpn)):
                raise ConfigError("Managed HA requires a service VPN")
            if vpn in used_vpns:
                raise ConfigError("A VPN cannot belong to multiple managed HA groups")
            used_vpns.add(vpn)
        if "track-enable" in row:
            _integer(row["track-enable"])

    riis = data.get("rii", [])
    if not isinstance(riis, list) or ("rii" in data and not riis) or len(riis) > 256:
        raise ConfigError("Invalid managed HA RII list")
    used_interfaces = set()
    used_riis = set()
    control_data_interfaces = set()
    for group in groups:
        if "control" in group:
            control_data_interfaces.add(group["control"]["interface"])
        if "data-interface" in group:
            control_data_interfaces.add(group["data-interface"])
    for row in riis:
        if not isinstance(row, dict) or set(row) != {"interface", "id"}:
            raise ConfigError("Invalid managed HA RII binding")
        _interface(row["interface"])
        _integer(row["id"], 1, 65535)
        if row["interface"] in control_data_interfaces:
            raise ConfigError("Managed HA RII cannot share a control or data interface")
        if row["interface"] in used_interfaces or row["id"] in used_riis:
            raise ConfigError("Managed HA RII values and interfaces must be unique")
        used_interfaces.add(row["interface"])
        used_riis.add(row["id"])


def interface_lines(profile, name, data):
    validate(data)
    if profile != data["profile"]:
        raise ConfigError("Managed HA interface data requires its source profile")
    _interface(name)
    row = next((item for item in data.get("rii", []) if item["interface"] == name), None)
    return [f"redundancy rii {row['id']}"] if row else []


def interface_names(data):
    validate(data)
    return [row["interface"] for row in data.get("rii", [])]


def render(profile, data):
    validate(data)
    if profile != data["profile"]:
        raise ConfigError("Managed HA configuration requires its original profile")
    if not data.get("group") and data.get("application-enabled") is not True:
        return ""
    lines = ["redundancy", " application redundancy"]
    for row in sorted(data.get("group", []), key=lambda item: item["id"]):
        lines.append(f"  group {row['id']}")
        base = "   "
        if row.get("preempt"):
            lines.append(base + "preempt")
        if control := row.get("control"):
            lines.append(f"{base}control {control['interface']} protocol {control['protocol']}")
        if "data-interface" in row:
            lines.append(f"{base}data {row['data-interface']}")
        for name in row.get("asymmetric-routing-interface", []):
            lines.append(f"{base}asymmetric-routing interface {name}")
        if row.get("always-divert"):
            lines.append(base + "asymmetric-routing always-divert enable")
        for track in row.get("track", []):
            lines.append(f"{base}track {track['id']} {track['name']}")
        for vpn in row.get("vpn", []):
            lines.append(f"{base}vpn {vpn}")
        if "track-enable" in row:
            lines.append(f"{base}track-enable {row['track-enable']}")
        if "init-role" in row:
            lines.append(f"{base}init-role {row['init-role']}")
        if row.get("path-optimization"):
            lines.append(base + "path-optimization")
        lines.append("  !")
    lines.extend([" !", "!"])
    return "\n".join(lines) + "\n"
