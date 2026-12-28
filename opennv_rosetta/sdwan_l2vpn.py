"""Managed IOS XE Ethernet L2VPN instances and explicit L2 control packet handling."""

import re

from .model import ConfigError

PROFILES = {"iosxe_sdwan"}
_HEADER = re.compile(r"l2vpn sdwan instance ([1-9][0-9]{0,4}) (point-to-point|multipoint)")
_ACTION = {"point-to-point": "peer", "multipoint": "forward"}
_PROTOCOLS = frozenset(
    "R4 R5 R6 R8 R9 RA RB RC RD RF cdp dot1x dtp elmi esmc lacp lldp ptppd stp udld vtp".split()
)


def _require(condition):
    if not condition:
        raise ConfigError("Invalid managed IOS XE L2VPN instance or control protocol")


_LAN = r"(?:GigabitEthernet[0-9]{1,3}(?:/[0-9]{1,3}){0,3}|Vlan[1-9][0-9]{0,3})"
_EFP = re.compile(r"service instance ([1-9][0-9]{0,4}) ethernet")
_DOMAIN = re.compile(r"bridge-domain ([1-9][0-9]{0,4})")
_MEMBER = re.compile(rf"member ({_LAN}) service-instance ([1-9][0-9]{{0,4}})")
_OVERLAY = re.compile(
    r"member sdwan-instance ([1-9][0-9]{0,4})(?: remote-site (0|[1-9][0-9]{0,9}))?"
    r" vc-id (0|[1-9][0-9]{0,9}) (single-homing|dual-homing)"
)


def _bound(value, maximum, minimum=1):
    _require(type(value) is int and minimum <= value <= maximum)


def _validate_bridges(bridges, instances):
    _require(isinstance(bridges, list) and bridges)
    domains, local, tags, circuits = set(), set(), set(), set()
    for row in bridges:
        fields = {
            "domain-id",
            "interface",
            "service-instance",
            "vlan-id",
            "instance-id",
            "vc-id",
            "homing",
        }
        _require(isinstance(row, dict) and set(row) in (fields, fields | {"remote-site"}))
        _bound(row["domain-id"], 16000)
        _bound(row["service-instance"], 65535)
        _bound(row["vlan-id"], 4094)
        _bound(row["instance-id"], 65527)
        _bound(row["vc-id"], 4294967295, 0)
        _require(row["homing"] in ("single-homing", "dual-homing"))
        name = row["interface"]
        _require(isinstance(name, str) and re.fullmatch(_LAN, name))
        if name.startswith("Vlan"):
            _require(name == f"Vlan{row['vlan-id']}")
        mode = instances.get(row["instance-id"])
        _require(mode and (mode == "point-to-point") == ("remote-site" in row))
        if "remote-site" in row:
            _bound(row["remote-site"], 4294967295, 0)
        for group, key in (
            (domains, row["domain-id"]),
            (local, (name, row["service-instance"])),
            (tags, (name, row["vlan-id"])),
            (circuits, (row["instance-id"], row["vc-id"])),
        ):
            _require(key not in group)
            group.add(key)


def validate_device(data, interfaces):
    bindings = {row["name"]: row["config"] for row in interfaces}
    for bridge in data.get("sdwan-bridge", []):
        config = bindings.get(bridge["interface"])
        _require(config and not set(config) - {"name", "description", "mtu", "enabled"})


def validate(data):
    _require(
        isinstance(data, dict)
        and set(data)
        in (
            {"profile", "sdwan-l2vpn-instance"},
            {"profile", "sdwan-l2vpn-instance", "sdwan-bridge"},
        )
        and data["profile"] == "iosxe_sdwan"
    )
    rows = data["sdwan-l2vpn-instance"]
    _require(isinstance(rows, list) and rows)
    seen = set()
    for row in rows:
        _require(isinstance(row, dict) and set(row) in ({"id", "mode"}, {"id", "mode", "control"}))
        number = row["id"]
        _require(
            type(number) is int and 1 <= number <= 65527 and number != 512 and number not in seen
        )
        seen.add(number)
        _require(isinstance(row["mode"], str) and row["mode"] in _ACTION)
        if "control" in row:
            control = row["control"]
            _require(
                isinstance(control, dict)
                and set(control) == {"action", "protocol"}
                and control["action"] == _ACTION[row["mode"]]
            )
            protocols = control["protocol"]
            _require(
                isinstance(protocols, list)
                and protocols
                and all(isinstance(p, str) and p in _PROTOCOLS for p in protocols)
                and len(protocols) == len(set(protocols))
            )

    if "sdwan-bridge" in data:
        _validate_bridges(data["sdwan-bridge"], {r["id"]: r["mode"] for r in rows})


class Projection:
    def __init__(self, profile):
        _require(profile == "iosxe_sdwan")
        self.rows = {}
        self.bridges = {}
        self.ports = {}

    def _member(self, domain, line):
        row = self.bridges.get(domain)
        _require(row is not None)
        if member := _MEMBER.fullmatch(line):
            _require("interface" not in row)
            row.update({"interface": member[1], "service-instance": int(member[2])})
        elif member := _OVERLAY.fullmatch(line):
            _require("instance-id" not in row)
            row.update(
                {"instance-id": int(member[1]), "vc-id": int(member[3]), "homing": member[4]}
            )
            if member[2] is not None:
                row["remote-site"] = int(member[2])
        else:
            raise ConfigError("Unsupported managed bridge member")
        return True

    def _attachment(self, name, parents, line):
        if len(parents) == 1 and (service := _EFP.fullmatch(line)):
            key = (name, int(service[1]))
            _require(key not in self.ports)
            self.ports[key] = None
            return True
        if len(parents) > 1 and (service := _EFP.fullmatch(parents[1])):
            key = (name, int(service[1]))
            tag = re.fullmatch(r"encapsulation dot1q ([1-9][0-9]{0,3})", line)
            _require(len(parents) == 2 and key in self.ports and self.ports[key] is None and tag)
            self.ports[key] = int(tag[1])
            return True
        return False

    def consume(self, statement):
        line, parents = statement.command, statement.parents
        if not parents:
            if domain := _DOMAIN.fullmatch(line):
                number = int(domain[1])
                _require(number not in self.bridges)
                self.bridges[number] = {"domain-id": number}
                return True
            if not (header := _HEADER.fullmatch(line)):
                return False
            number = int(header[1])
            _require(number not in self.rows)
            self.rows[number] = {"id": number, "mode": header[2]}
            return True
        if domain := _DOMAIN.fullmatch(parents[0]):
            _require(len(parents) == 1)
            return self._member(int(domain[1]), line)
        if port := re.fullmatch(rf"interface ({_LAN})", parents[0]):
            return self._attachment(port[1], parents, line)
        if not (header := _HEADER.fullmatch(parents[0])):
            return False
        row = self.rows.get(int(header[1]))
        _require(len(parents) == 1 and row and row["mode"] == header[2] and "control" not in row)
        tokens = line.split()
        _require(len(tokens) >= 3 and tokens[0] == "l2protocol")
        row["control"] = {"action": tokens[1], "protocol": sorted(tokens[2:])}
        return True

    def data(self):
        if not self.rows:
            _require(not self.bridges and not self.ports)
            return None
        data = {
            "profile": "iosxe_sdwan",
            "sdwan-l2vpn-instance": [self.rows[k] for k in sorted(self.rows)],
        }
        if self.bridges or self.ports:
            unused = self.ports.copy()
            bindings = []
            for domain in sorted(self.bridges):
                row = self.bridges[domain]
                tag = unused.pop((row.get("interface"), row.get("service-instance")), None)
                _require(tag is not None)
                bindings.append({**row, "vlan-id": tag})
            _require(not unused)
            data["sdwan-bridge"] = bindings
        validate(data)
        return data


def render_definitions(profile, data):
    _require(profile == "iosxe_sdwan")
    validate(data)
    lines = []
    for row in data["sdwan-l2vpn-instance"]:
        lines.append(f"l2vpn sdwan instance {row['id']} {row['mode']}")
        if control := row.get("control"):
            lines.append(f" l2protocol {control['action']} " + " ".join(control["protocol"]))
        lines.append("!")
    return "\n".join(lines) + "\n"


def interface_commands(profile, data):
    _require(profile == "iosxe_sdwan")
    commands = {}
    for row in data.get("sdwan-bridge", []):
        commands.setdefault(row["interface"], []).extend(
            [
                f"service instance {row['service-instance']} ethernet",
                f" encapsulation dot1q {row['vlan-id']}",
                "!",
            ]
        )
    return commands


def render_bridges(profile, data):
    _require(profile == "iosxe_sdwan")
    lines = []
    for row in data.get("sdwan-bridge", []):
        lines.append(f"bridge-domain {row['domain-id']}")
        lines.append(f" member {row['interface']} service-instance {row['service-instance']}")
        remote = f" remote-site {row['remote-site']}" if "remote-site" in row else ""
        lines.append(
            f" member sdwan-instance {row['instance-id']}{remote} vc-id {row['vc-id']} {row['homing']}"
        )
        lines.append("!")
    return "".join(line + "\n" for line in lines)
