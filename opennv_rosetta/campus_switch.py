"""Typed VTP, DTP, and campus MST configuration subset."""

from __future__ import annotations

import re

from .model import ConfigError

PROFILES = {"ios", "iosxe", "nxos"}
KEY = "campus-switching"
REGION = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,31}")


def _fail():
    raise ConfigError("Invalid or ambiguous campus switching configuration")


def validate(data, profile=None):
    if not isinstance(data, dict) or not data or (profile is not None and profile not in PROFILES):
        _fail()
    if set(data) - {
        "vtp-mode",
        "vtp-domain",
        "vtp-version",
        "mst-region",
        "mst-revision",
        "mst-instance",
        "mst-vlan-map",
    }:
        _fail()
    if "vtp-mode" in data and data["vtp-mode"] not in {"transparent", "off"}:
        _fail()
    if data.get("vtp-mode") == "off" and profile not in (None, "iosxe"):
        _fail()
    if "vtp-domain" in data and (
        not isinstance(data["vtp-domain"], str)
        or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,31}", data["vtp-domain"])
    ):
        _fail()
    if "vtp-version" in data and (
        type(data["vtp-version"]) is not int or data["vtp-version"] not in {1, 2, 3}
    ):
        _fail()
    if profile == "nxos" and data.get("vtp-version") == 3:
        _fail()
    if (
        "vtp-version" in data
        and profile in ("ios", "iosxe")
        and data.get("vtp-mode") != "transparent"
    ):
        _fail()
    if "mst-region" in data and (
        not isinstance(data["mst-region"], str) or not REGION.fullmatch(data["mst-region"])
    ):
        _fail()
    if "mst-revision" in data and (
        type(data["mst-revision"]) is not int or not 0 <= data["mst-revision"] <= 65535
    ):
        _fail()
    instances = data.get("mst-instance", [])
    if not isinstance(instances, list):
        _fail()
    seen_ids, used = set(), set()
    for row in instances:
        if not isinstance(row, dict) or set(row) != {"id", "priority"}:
            _fail()
        if type(row["id"]) is not int or not 1 <= row["id"] <= 4094 or row["id"] in seen_ids:
            _fail()
        if (
            type(row["priority"]) is not int
            or not 0 <= row["priority"] <= 61440
            or row["priority"] % 4096
        ):
            _fail()
        seen_ids.add(row["id"])
    maps = data.get("mst-vlan-map", [])
    if not isinstance(maps, list):
        _fail()
    mapped = set()
    for row in maps:
        if not isinstance(row, dict) or set(row) != {"instance", "vlans"}:
            _fail()
        if (
            type(row["instance"]) is not int
            or not 1 <= row["instance"] <= 4094
            or row["instance"] in mapped
        ):
            _fail()
        mapped.add(row["instance"])
        vlans = row["vlans"]
        if (
            not isinstance(vlans, list)
            or not vlans
            or any(type(v) is not int or not 1 <= v <= 4094 for v in vlans)
            or len(set(vlans)) != len(vlans)
        ):
            _fail()
        if used.intersection(vlans):
            _fail()
        used.update(vlans)
    if ("mst-revision" in data or "mst-vlan-map" in data) and "mst-region" not in data:
        _fail()


class Projection:
    def __init__(self, profile):
        self.profile = profile
        self.data = {}
        self.interfaces = {}
        self.seen_mst = False

    def global_command(self, line, parents):
        if parents == ("spanning-tree mst configuration",):
            if m := re.fullmatch(r"name (\S+)", line):
                self._set("mst-region", m[1])
                return True
            if m := re.fullmatch(r"revision ([0-9]{1,5})", line):
                self._set("mst-revision", int(m[1]))
                return True
            if m := re.fullmatch(r"instance ([1-9][0-9]{0,3}) vlan ([0-9,-]+)", line):
                vlans = _parse_vlan_list(m[2])
                self.data.setdefault("mst-vlan-map", []).append(
                    {"instance": int(m[1]), "vlans": vlans}
                )
                return True
            _fail()
        if parents:
            return False
        if line == "spanning-tree mst configuration":
            if self.seen_mst:
                _fail()
            self.seen_mst = True
            return True

        m = re.fullmatch(r"vtp mode (transparent|off)", line)
        if m:
            self._set("vtp-mode", m[1])
            return True
        m = re.fullmatch(r"vtp domain (\S+)", line)
        if m:
            self._set("vtp-domain", m[1])
            return True
        m = re.fullmatch(r"vtp version ([123])", line)
        if m:
            self._set("vtp-version", int(m[1]))
            return True
        if m := re.fullmatch(r"spanning-tree mst ([1-9]\d{0,3}) priority (\d{1,5})", line):
            self.data.setdefault("mst-instance", []).append(
                {"id": int(m[1]), "priority": int(m[2])}
            )
            return True
        return False

    def _set(self, key, value):
        if key in self.data:
            _fail()
        self.data[key] = value

    def interface_command(self, name, line):
        if self.profile == "nxos":
            return False
        m = re.fullmatch(r"switchport mode dynamic (auto|desirable)", line)
        if m:
            self._iset(name, "dtp-mode", m[1])
            return True
        if line == "switchport nonegotiate":
            self._iset(name, "dtp-nonegotiate", True)
            return True
        return False

    def _iset(self, name, key, value):
        row = self.interfaces.setdefault(name, {})
        if key in row:
            _fail()
        row[key] = value

    def finish(self):
        if self.seen_mst and "mst-region" not in self.data:
            _fail()
        if self.data:
            validate(self.data, self.profile)
            return {KEY: self.data}
        return {}


def _parse_vlan_list(text):
    values = []
    for part in text.split(","):
        m = re.fullmatch(r"([1-9]\d{0,3})(?:-([1-9]\d{0,3}))?", part)
        if not m:
            _fail()
        a, b = int(m[1]), int(m[2] or m[1])
        if a > b or b > 4094:
            _fail()
        if len(values) + b - a + 1 > 4094:
            _fail()
        values.extend(range(a, b + 1))
    if len(set(values)) != len(values):
        _fail()
    return values


def validate_interfaces(rows, profile=None):
    for row in rows:
        cfg = row["config"]
        if not ({"dtp-mode", "dtp-nonegotiate"} & cfg.keys()):
            continue
        if profile == "nxos" or not re.fullmatch(
            r"(?:FastEthernet|GigabitEthernet|TenGigabitEthernet|TwentyFiveGigE|FortyGigabitEthernet|HundredGigE|Ethernet)[0-9]+(?:/[0-9]+){0,3}",
            row["name"],
        ):
            _fail()
        if (profile is not None and profile not in PROFILES) or cfg.get("routed") is not False:
            _fail()
        if "dtp-mode" in cfg and (
            cfg["dtp-mode"] not in {"auto", "desirable"} or cfg.get("mode") is not None
        ):
            _fail()
        if "dtp-nonegotiate" in cfg and (
            cfg["dtp-nonegotiate"] is not True or cfg.get("mode") not in {"access", "trunk"}
        ):
            _fail()


def render(profile, system, rows):
    data = system.get(KEY, {})
    if KEY in system:
        validate(data, profile)
        if (
            profile == "nxos"
            and any(k.startswith("vtp-") for k in data)
            and "vtp" not in system.get("nxos-feature", [])
        ):
            _fail()
    validate_interfaces(rows, profile)
    out = []
    if data.get("vtp-mode"):
        out.append(f"vtp mode {data['vtp-mode']}")
    if data.get("vtp-domain"):
        out.append(f"vtp domain {data['vtp-domain']}")
    if data.get("vtp-version"):
        out.append(f"vtp version {data['vtp-version']}")
    if data.get("mst-region"):
        out += ["spanning-tree mst configuration", f" name {data['mst-region']}"]
        if "mst-revision" in data:
            out.append(f" revision {data['mst-revision']}")
        for row in data.get("mst-vlan-map", []):
            out.append(f" instance {row['instance']} vlan {','.join(map(str, row['vlans']))}")
        out.append(" exit")
    for row in data.get("mst-instance", []):
        out.append(f"spanning-tree mst {row['id']} priority {row['priority']}")
    return out
