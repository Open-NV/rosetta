"""Profile-bound IOS and autonomous IOS XE Ethernet service instances."""

import re

from .model import ConfigError
from .native import Statement

PROFILES = {"ios", "iosxe"}
IFACE = re.compile(
    r"(?:GigabitEthernet|TenGigabitEthernet|FastEthernet|Ethernet|Gi|Te|Fa)[0-9]+(?:/[0-9]+){0,4}"
)
HEADER = re.compile(r"service instance ([1-9][0-9]{0,4}) ethernet")
ENCAP = re.compile(r"encapsulation dot1q ([1-9][0-9]{0,3})(?: second-dot1q ([1-9][0-9]{0,3}))?")
REWRITE_POP2 = "rewrite ingress tag pop 2 symmetric"
REWRITE_TRANSLATE = re.compile(
    r"rewrite ingress tag translate 2-to-2 dot1q ([1-9][0-9]{0,3}) second-dot1q ([1-9][0-9]{0,3}) symmetric"
)


def _fail():
    raise ConfigError("Invalid or unsupported Ethernet service instance")


def _vlan(value):
    result = int(value)
    if not 1 <= result <= 4094:
        _fail()
    return result


class Projection:
    def __init__(self, profile):
        if profile not in PROFILES:
            _fail()
        self.profile = profile
        self.rows = {}
        self.active = None
        self.headers = {}
        self.no_ipv4 = set()

    def consume(self, statement: Statement):
        if not isinstance(statement, Statement):
            return False
        line, parents = statement.command, statement.parents
        if not parents or not re.fullmatch(rf"interface {IFACE.pattern}", parents[0]):
            return False
        interface = parents[0][10:]
        if len(parents) == 1:
            if self.profile == "iosxe" and line == "no ip address":
                if interface in self.no_ipv4:
                    _fail()
                self.no_ipv4.add(interface)
                return True
            m = HEADER.fullmatch(line)
            if not m:
                return False
            key = (interface, int(m[1]))
            if key in self.rows:
                _fail()
            row = {"interface": interface, "id": key[1]}
            self.rows[key] = row
            self.active = key
            self.headers[key] = line
            return True
        if len(parents) != 2:
            return False
        service = HEADER.fullmatch(parents[1])
        if not service:
            return False
        key = (interface, int(service[1]))
        if key not in self.rows:
            return False
        row = self.rows[key]
        if line.startswith("encapsulation "):
            tag = ENCAP.fullmatch(line)
            if not tag or "outer-vlan" in row:
                _fail()
            row["outer-vlan"] = _vlan(tag[1])
            if tag[2]:
                row["inner-vlan"] = _vlan(tag[2])
            return True
        if line == REWRITE_POP2:
            if row.get("inner-vlan") is None or "rewrite" in row:
                _fail()
            row["rewrite"] = "pop-2-symmetric"
            return True
        if rewrite := REWRITE_TRANSLATE.fullmatch(line):
            if row.get("inner-vlan") is None or "rewrite" in row:
                _fail()
            row["rewrite"] = "translate-2-to-2-symmetric"
            row["rewrite-outer-vlan"] = _vlan(rewrite[1])
            row["rewrite-inner-vlan"] = _vlan(rewrite[2])
            return True
        if m := re.fullmatch(r"bridge-domain ([1-9][0-9]{0,4})", line):
            if "bridge-domain" in row:
                _fail()
            row["bridge-domain"] = int(m[1])
            return True
        return False

    def data(self):
        if not self.rows and not self.no_ipv4:
            return None
        data = {"profile": self.profile, "service-instance": list(self.rows.values())}
        if self.no_ipv4:
            data["no-ipv4-interface"] = sorted(self.no_ipv4)
        validate(data)
        return data


def validate(data):
    if (
        not isinstance(data, dict)
        or data.get("profile") not in PROFILES
        or "service-instance" not in data
        or set(data) - {"profile", "service-instance", "no-ipv4-interface"}
    ):
        _fail()
    if "no-ipv4-interface" in data:
        names = data["no-ipv4-interface"]
        if (
            data["profile"] != "iosxe"
            or not isinstance(names, list)
            or not names
            or not all(isinstance(name, str) and IFACE.fullmatch(name) for name in names)
            or len(set(names)) != len(names)
        ):
            _fail()
    rows = data["service-instance"]
    if not isinstance(rows, list) or not rows:
        _fail()
    seen = set()
    for row in rows:
        required = {"interface", "id"}
        if (
            not isinstance(row, dict)
            or set(row)
            - (
                required
                | {
                    "outer-vlan",
                    "inner-vlan",
                    "rewrite",
                    "rewrite-outer-vlan",
                    "rewrite-inner-vlan",
                    "bridge-domain",
                }
            )
            or not required <= set(row)
        ):
            _fail()
        if (
            not IFACE.fullmatch(row["interface"])
            or type(row["id"]) is not int
            or not 1 <= row["id"] <= 65535
        ):
            _fail()
        key = (row["interface"].casefold(), row["id"])
        if key in seen:
            _fail()
        seen.add(key)
        if "outer-vlan" in row:
            _vlan(row["outer-vlan"])
        if "inner-vlan" in row:
            _vlan(row["inner-vlan"])
            if "outer-vlan" not in row:
                _fail()
        if row.get("rewrite") == "pop-2-symmetric":
            if "inner-vlan" not in row or set(row) & {"rewrite-outer-vlan", "rewrite-inner-vlan"}:
                _fail()
        elif row.get("rewrite") == "translate-2-to-2-symmetric":
            if "inner-vlan" not in row or not {"rewrite-outer-vlan", "rewrite-inner-vlan"} <= set(
                row
            ):
                _fail()
            _vlan(row["rewrite-outer-vlan"])
            _vlan(row["rewrite-inner-vlan"])
        elif "rewrite" in row:
            _fail()
        if "rewrite-outer-vlan" in row and row.get("rewrite") != "translate-2-to-2-symmetric":
            _fail()
        if "rewrite-inner-vlan" in row and row.get("rewrite") != "translate-2-to-2-symmetric":
            _fail()
        if "bridge-domain" in row and (
            type(row["bridge-domain"]) is not int or not 1 <= row["bridge-domain"] <= 65535
        ):
            _fail()

    if set(data.get("no-ipv4-interface", [])) - {service["interface"] for service in rows}:
        _fail()


def validate_device(data, interfaces):
    validate(data)
    ports = {row["name"]: row["config"] for row in interfaces}
    for name in data.get("no-ipv4-interface", []):
        if any(":" not in addr for addr in ports.get(name, {}).get("address", [])):
            raise ConfigError("Conflicting IPv4 assignment on Ethernet service interface")
    classifiers = set()
    for service in data["service-instance"]:
        name = service["interface"]
        if name not in ports or "mode" in ports[name]:
            _fail()
        if "outer-vlan" in service:
            key = (name.casefold(), service["outer-vlan"], service.get("inner-vlan"))
            if key in classifiers:
                raise ConfigError("Duplicate Ethernet service tag classifier")
            classifiers.add(key)


def render_definitions(profile, data):
    return ""


def interface_commands(profile, data):
    validate(data)
    if profile != data["profile"]:
        _fail()
    result = {name: ["no ip address"] for name in data.get("no-ipv4-interface", [])}
    for row in data["service-instance"]:
        lines = result.setdefault(row["interface"], [])
        lines.append(f"service instance {row['id']} ethernet")
        if "outer-vlan" in row:
            tags = f"encapsulation dot1q {row['outer-vlan']}"
            if "inner-vlan" in row:
                tags += f" second-dot1q {row['inner-vlan']}"
            lines.append(" " + tags)
        if row.get("rewrite") == "pop-2-symmetric":
            lines.append(" " + REWRITE_POP2)
        elif row.get("rewrite") == "translate-2-to-2-symmetric":
            lines.append(
                " rewrite ingress tag translate 2-to-2 dot1q "
                + str(row["rewrite-outer-vlan"])
                + " second-dot1q "
                + str(row["rewrite-inner-vlan"])
                + " symmetric"
            )
        if "bridge-domain" in row:
            lines.append(f" bridge-domain {row['bridge-domain']}")
        lines.append("!")
    return result


def render(profile, data):
    return "".join(
        f"interface {name}\n" + "".join(" " + line + "\n" for line in commands)
        for name, commands in interface_commands(profile, data).items()
    )
