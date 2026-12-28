"""Typed Private VLAN domain, association, and Ethernet-port projection."""

from __future__ import annotations

import re

from .model import ConfigError
from .ospfv3 import interface_name

PROFILES = {"ios", "iosxe", "nxos", "eos"}
PORTS = {
    "ios": re.compile(r"(?:GigabitEthernet|FastEthernet|TenGigabitEthernet)[0-9]+(?:/[0-9]+){1,3}"),
    "iosxe": re.compile(
        r"(?:GigabitEthernet|TenGigabitEthernet|HundredGigE)[0-9]+(?:/[0-9]+){1,3}"
    ),
    "nxos": re.compile(r"Ethernet[0-9]+(?:/[0-9]+){1,3}"),
    "eos": re.compile(r"Ethernet[0-9]+(?:/[0-9]+){0,2}"),
}


def _fail():
    raise ConfigError("Invalid or unsupported Private VLAN configuration")


def _vlan(value):
    if type(value) is not int or not 2 <= value <= 4094:
        _fail()
    return value


def _vlan_list(text):
    if not isinstance(text, str) or not re.fullmatch(r"[0-9,-]+", text):
        _fail()
    result = []
    for part in text.split(","):
        if not part:
            _fail()
        if "-" in part:
            if part.count("-") != 1:
                _fail()
            start_text, end_text = part.split("-")
            if not re.fullmatch(r"[1-9][0-9]{0,3}", start_text) or not re.fullmatch(
                r"[1-9][0-9]{0,3}", end_text
            ):
                _fail()
            start, end = int(start_text), int(end_text)
            if start >= end:
                _fail()
            values = list(range(start, end + 1))
        else:
            if not re.fullmatch(r"[1-9][0-9]{0,3}", part):
                _fail()
            values = [int(part)]
        for value in values:
            _vlan(value)
            if value in result:
                _fail()
            result.append(value)
    return result


def _domain_map(data):
    return {row["primary-vlan"]: row["pvlan-secondary"] for row in data["pvlan-domain"]}


def validate(data):
    if (
        not isinstance(data, dict)
        or set(data)
        - {"profile", "vtp-transparent", "nxos-feature-enabled", "pvlan-domain", "pvlan-port"}
        or not isinstance(data.get("profile"), str)
        or data["profile"] not in PROFILES
        or not isinstance(data.get("pvlan-domain"), list)
        or not data["pvlan-domain"]
        or not isinstance(data.get("pvlan-port"), list)
    ):
        _fail()
    profile = data["profile"]
    if profile in {"ios", "iosxe"}:
        if data.get("vtp-transparent") is not True or "nxos-feature-enabled" in data:
            _fail()
    elif profile == "nxos":
        if data.get("nxos-feature-enabled") is not True or "vtp-transparent" in data:
            _fail()
    elif "vtp-transparent" in data or "nxos-feature-enabled" in data:
        _fail()

    domains = {}
    secondary_owner = {}
    for row in data["pvlan-domain"]:
        if (
            not isinstance(row, dict)
            or set(row) != {"primary-vlan", "pvlan-secondary"}
            or not isinstance(row["pvlan-secondary"], list)
            or not row["pvlan-secondary"]
        ):
            _fail()
        primary = _vlan(row["primary-vlan"])
        if primary in domains:
            _fail()
        secondaries = {}
        for secondary in row["pvlan-secondary"]:
            if (
                not isinstance(secondary, dict)
                or set(secondary) != {"vlan-id", "kind"}
                or not isinstance(secondary["kind"], str)
                or secondary["kind"] not in {"isolated", "community"}
            ):
                _fail()
            vlan_id = _vlan(secondary["vlan-id"])
            if vlan_id == primary or vlan_id in secondary_owner:
                _fail()
            secondaries[vlan_id] = secondary["kind"]
            secondary_owner[vlan_id] = primary
        domains[primary] = secondaries

    if set(domains).intersection(secondary_owner):
        _fail()
    seen_ports = set()
    for row in data["pvlan-port"]:
        if (
            not isinstance(row, dict)
            or set(row) != {"interface", "role", "primary-vlan", "secondary-vlan"}
            or not isinstance(row["interface"], str)
            or not PORTS[profile].fullmatch(row["interface"])
            or row["interface"] in seen_ports
            or not isinstance(row["role"], str)
            or row["role"] not in {"host", "promiscuous", "secondary-trunk", "promiscuous-trunk"}
            or (
                profile == "eos"
                and row["role"] not in {"host", "secondary-trunk", "promiscuous-trunk"}
            )
            or (profile != "eos" and row["role"] in {"secondary-trunk", "promiscuous-trunk"})
            or not isinstance(row["secondary-vlan"], list)
            or not row["secondary-vlan"]
        ):
            _fail()
        seen_ports.add(row["interface"])
        primary = _vlan(row["primary-vlan"])
        if primary not in domains:
            _fail()
        secondaries = row["secondary-vlan"]
        if any(type(value) is not int for value in secondaries) or len(secondaries) != len(
            set(secondaries)
        ):
            _fail()
        if row["role"] == "host" and len(secondaries) != 1:
            _fail()
        if any(secondary_owner.get(value) != primary for value in secondaries):
            _fail()
        if row["role"] == "secondary-trunk" and any(
            domains[primary][value] != "isolated" for value in secondaries
        ):
            _fail()
    if len(seen_ports) != len(data["pvlan-port"]):
        _fail()
    return data


class Projection:
    def __init__(self, profile):
        if not isinstance(profile, str) or profile not in PROFILES:
            _fail()
        self.profile = profile
        self._candidate = False
        self._vtp = False
        self._nxos_feature = False
        self._primary = set()
        self._assoc = {}
        self._secondary = {}
        self._port = {}
        self._eos_secondary_ids = set()

    def prepare(self, statements):
        self._candidate = any(
            stmt.command.startswith("private-vlan ")
            or stmt.command.startswith("switchport mode private-vlan ")
            or stmt.command.startswith("switchport private-vlan ")
            for stmt in statements
        )
        self._eos_secondary_ids = set()
        self._eos_trunk_interfaces = set()
        if self.profile == "eos":
            for stmt in statements:
                parent = self._vlan_parent(stmt.parents)
                if parent is not None and re.fullmatch(
                    r"private-vlan (?:isolated|community) primary vlan [0-9]{1,4}",
                    stmt.command,
                ):
                    self._eos_secondary_ids.add(parent)
                if (
                    len(stmt.parents) == 1
                    and re.fullmatch(r"interface .+", stmt.parents[0])
                    and (
                        stmt.command == "switchport trunk private-vlan secondary"
                        or stmt.command.startswith("switchport vlan translation out ")
                    )
                ):
                    self._eos_trunk_interfaces.add(
                        interface_name(self.profile, stmt.parents[0][10:])
                    )

    def _vlan_parent(self, parents):
        if len(parents) != 1:
            return None
        match = re.fullmatch(r"vlan ([0-9]{1,4})", parents[0])
        return int(match[1]) if match else None

    def _port_row(self, name):
        name = interface_name(self.profile, name)
        if not PORTS[self.profile].fullmatch(name):
            _fail()
        if name not in self._port:
            self._port[name] = {"interface": name}
        return self._port[name]

    def consume(self, statement):
        line, parents = statement.command, statement.parents
        if not isinstance(line, str):
            _fail()
        if not parents:
            if self.profile in {"ios", "iosxe"} and line == "vtp mode transparent":
                if not self._candidate:
                    return False
                if self._vtp:
                    _fail()
                self._vtp = True
                return True
            if self.profile == "nxos" and line == "feature private-vlan":
                if not self._candidate or self._nxos_feature:
                    _fail()
                self._nxos_feature = True
                return True
            if line.startswith(
                ("private-vlan ", "switchport private-vlan ", "switchport mode private-vlan ")
            ):
                _fail()
            return False

        vlan_id = self._vlan_parent(parents)
        if vlan_id is not None:
            if line.startswith("private-vlan "):
                if self.profile == "eos":
                    match = re.fullmatch(
                        r"private-vlan (isolated|community) primary vlan ([0-9]{1,4})", line
                    )
                    if not match:
                        _fail()
                    primary = _vlan(int(match[2]))
                    if primary == _vlan(vlan_id) or vlan_id in self._secondary:
                        _fail()
                    self._secondary[vlan_id] = (primary, match[1])
                    return True
                if line == "private-vlan primary":
                    if vlan_id in self._primary or vlan_id in self._secondary:
                        _fail()
                    self._primary.add(_vlan(vlan_id))
                    return True
                if line in {"private-vlan isolated", "private-vlan community"}:
                    if vlan_id in self._secondary or vlan_id in self._primary:
                        _fail()
                    self._secondary[vlan_id] = None, line.removeprefix("private-vlan ")
                    return True
                if self.profile == "eos" or vlan_id not in self._primary:
                    _fail()
                match = re.fullmatch(r"private-vlan association (?:add )?([0-9,-]+)", line)
                if not match or vlan_id in self._assoc:
                    _fail()
                self._assoc[vlan_id] = _vlan_list(match[1])
                return True
            return False

        if len(parents) == 1 and (match := re.fullmatch(r"interface (.+)", parents[0])):
            name = interface_name(self.profile, match[1])
            if line == "switchport mode private-vlan host":
                if self.profile == "eos":
                    _fail()
                row = self._port_row(name)
                if "role" in row:
                    _fail()
                row["role"] = "host"
                return True
            if line == "switchport mode private-vlan promiscuous":
                if self.profile == "eos":
                    _fail()
                row = self._port_row(name)
                if "role" in row:
                    _fail()
                row["role"] = "promiscuous"
                return True
            if match_assoc := re.fullmatch(
                r"switchport private-vlan host-association ([0-9]{1,4}) ([0-9]{1,4})", line
            ):
                if self.profile == "eos":
                    _fail()
                row = self._port_row(name)
                if row.get("role") != "host" or "primary-vlan" in row:
                    _fail()
                row.update(
                    {
                        "primary-vlan": _vlan(int(match_assoc[1])),
                        "secondary-vlan": [_vlan(int(match_assoc[2]))],
                    }
                )
                return True
            if mapping := re.fullmatch(
                r"switchport private-vlan mapping ([0-9]{1,4}) (?:add )?([0-9,-]+)", line
            ):
                if self.profile == "eos":
                    _fail()
                row = self._port_row(name)
                if row.get("role") != "promiscuous" or "primary-vlan" in row:
                    _fail()
                row.update(
                    {
                        "primary-vlan": _vlan(int(mapping[1])),
                        "secondary-vlan": _vlan_list(mapping[2]),
                    }
                )
                return True
            if self.profile == "eos" and (
                match_access := re.fullmatch(r"switchport access vlan ([0-9]{1,4})", line)
            ):
                secondary = int(match_access[1])
                if secondary not in self._eos_secondary_ids:
                    return False
                row = self._port_row(name)
                if "role" in row:
                    _fail()
                row.update({"role": "host", "secondary-vlan": [secondary]})
                return True
            if self.profile == "eos" and name in self._eos_trunk_interfaces:
                row = self._port_row(name)
                if line == "switchport mode trunk":
                    if row.get("_trunk-mode"):
                        _fail()
                    row["_trunk-mode"] = True
                    return True
                if allowed := re.fullmatch(r"switchport trunk allowed vlan ([0-9,-]+)", line):
                    if "_trunk-vlans" in row:
                        _fail()
                    row["_trunk-vlans"] = _vlan_list(allowed[1])
                    return True
                if trans := re.fullmatch(
                    r"switchport vlan translation out ([0-9,-]+) ([0-9]{1,4})", line
                ):
                    if row.get("role"):
                        _fail()
                    row["role"] = "promiscuous-trunk"
                    row["primary-vlan"] = _vlan(int(trans[2]))
                    row["secondary-vlan"] = _vlan_list(trans[1])
                    return True
                if line == "switchport trunk private-vlan secondary":
                    if row.get("role"):
                        _fail()
                    row["role"] = "secondary-trunk"
                    return True
            if line.startswith(("switchport private-vlan ", "switchport mode private-vlan ")):
                _fail()
        elif line.startswith(
            ("private-vlan ", "switchport private-vlan ", "switchport mode private-vlan ")
        ):
            _fail()
        return False

    def data(self):
        if not self._primary and not self._secondary and not self._port:
            return None
        domains = {primary: {} for primary in self._primary}
        for secondary, (primary, kind) in self._secondary.items():
            if primary is not None:
                domains.setdefault(primary, {})[secondary] = kind
        for primary, secondary_ids in self._assoc.items():
            domain = domains.setdefault(primary, {})
            for secondary in secondary_ids:
                if secondary not in self._secondary:
                    _fail()
                prior_primary, kind = self._secondary[secondary]
                if prior_primary is not None and prior_primary != primary:
                    _fail()
                self._secondary[secondary] = (primary, kind)
                if secondary in domain:
                    _fail()
                domain[secondary] = kind
        if any(owner is None for owner, _ in self._secondary.values()):
            _fail()
        result = {
            "profile": self.profile,
            "pvlan-domain": [
                {
                    "primary-vlan": primary,
                    "pvlan-secondary": [
                        {"vlan-id": vlan_id, "kind": kind}
                        for vlan_id, kind in sorted(secondaries.items())
                    ],
                }
                for primary, secondaries in sorted(domains.items())
            ],
            "pvlan-port": [],
        }
        if self.profile in {"ios", "iosxe"}:
            if self._vtp:
                result["vtp-transparent"] = True
        elif self.profile == "nxos" and self._nxos_feature:
            result["nxos-feature-enabled"] = True
        for row in self._port.values():
            if self.profile == "eos" and row.get("role") in {
                "secondary-trunk",
                "promiscuous-trunk",
            }:
                # Accept one domain only. Reject unrelated VLANs instead of
                # silently removing them from the trunk on the return path.
                # EOS can put the private VLAN option above mode and allowed
                # VLANs in show running-config. Validate the entire stanza.
                if not row.get("_trunk-mode") or "_trunk-vlans" not in row:
                    _fail()
                allowed = row.pop("_trunk-vlans")
                row.pop("_trunk-mode")
                secondary_ids = [value for value in allowed if value in self._secondary]
                if not secondary_ids:
                    _fail()
                primary = self._secondary[secondary_ids[0]][0]
                if set(allowed) != {primary, *secondary_ids}:
                    _fail()
                if row["role"] == "promiscuous-trunk":
                    if row["primary-vlan"] != primary or set(row["secondary-vlan"]) != set(
                        secondary_ids
                    ):
                        _fail()
                else:
                    row.update({"primary-vlan": primary, "secondary-vlan": secondary_ids})
            if self.profile == "eos" and row.get("role") == "host" and "primary-vlan" not in row:
                secondary = row.get("secondary-vlan", [None])[0]
                mapping = self._secondary.get(secondary)
                if mapping is not None:
                    row["primary-vlan"] = mapping[0]
            if "role" not in row or "primary-vlan" not in row or "secondary-vlan" not in row:
                _fail()
            result["pvlan-port"].append(row)
        validate(result)
        return result


def validate_device(data, device):
    validate(data)
    vlan_ids = {row["vlan-id"] for row in device.get("vlans", {}).get("vlan", [])}
    interfaces = {
        row["name"]: row["config"] for row in device.get("interfaces", {}).get("interface", [])
    }
    required_vlans = set()
    for domain in data["pvlan-domain"]:
        required_vlans.add(domain["primary-vlan"])
        required_vlans.update(row["vlan-id"] for row in domain["pvlan-secondary"])
    if not required_vlans <= vlan_ids:
        _fail()
    if data["profile"] == "nxos" and data.get("nxos-feature-enabled") is not True:
        _fail()
    for port in data["pvlan-port"]:
        cfg = interfaces.get(port["interface"])
        if cfg is None:
            _fail()
        if set(cfg) - {"name", "description", "routed"} or cfg.get("routed") is True:
            _fail()


def vlan_ids(data):
    return {
        vlan_id
        for domain in data["pvlan-domain"]
        for vlan_id in [
            domain["primary-vlan"],
            *(row["vlan-id"] for row in domain["pvlan-secondary"]),
        ]
    }


def vlan_lines(profile, vlan_id, data):
    for domain in data["pvlan-domain"]:
        if vlan_id == domain["primary-vlan"]:
            if profile == "eos":
                return []
            return [
                "private-vlan primary",
                "private-vlan association "
                + _compact([row["vlan-id"] for row in domain["pvlan-secondary"]]),
            ]
        for row in domain["pvlan-secondary"]:
            if vlan_id == row["vlan-id"]:
                if profile == "eos":
                    return [f"private-vlan {row['kind']} primary vlan {domain['primary-vlan']}"]
                return ["private-vlan " + row["kind"]]
    return []


def _compact(values):
    return ",".join(str(value) for value in values)


def interface_names(data):
    return {row["interface"] for row in data["pvlan-port"]}


def interface_lines(profile, name, data):
    for row in data["pvlan-port"]:
        if row["interface"] != name:
            continue
        if profile == "eos":
            if row["role"] in {"secondary-trunk", "promiscuous-trunk"}:
                matches = _compact(row["secondary-vlan"])
                return [
                    "switchport mode trunk",
                    f"switchport trunk allowed vlan {row['primary-vlan']},{matches}",
                    (
                        "switchport trunk private-vlan secondary"
                        if row["role"] == "secondary-trunk"
                        else f"switchport vlan translation out {matches} {row['primary-vlan']}"
                    ),
                ]
            return [f"switchport access vlan {row['secondary-vlan'][0]}"]
        if row["role"] == "host":
            return [
                "switchport mode private-vlan host",
                f"switchport private-vlan host-association {row['primary-vlan']} {row['secondary-vlan'][0]}",
            ]
        return [
            "switchport mode private-vlan promiscuous",
            f"switchport private-vlan mapping {row['primary-vlan']} add {_compact(row['secondary-vlan'])}",
        ]
    return []


def render_definitions(profile, data):
    validate(data)
    if profile != data["profile"]:
        _fail()
    if profile in {"ios", "iosxe"}:
        return "vtp mode transparent\n"
    if profile == "nxos":
        return "feature private-vlan\n"
    return ""


def render(profile, data):
    validate(data)
    if profile != data["profile"]:
        _fail()
    lines = render_definitions(profile, data).splitlines()
    for vlan_id in sorted(vlan_ids(data)):
        lines.append(f"vlan {vlan_id}")
        lines.extend(" " + line for line in vlan_lines(profile, vlan_id, data))
        lines.append("!")
    for name in sorted(interface_names(data)):
        lines.append("interface " + name)
        lines.extend(" " + line for line in interface_lines(profile, name, data))
        lines.append("!")
    return "\n".join(lines) + "\n"
