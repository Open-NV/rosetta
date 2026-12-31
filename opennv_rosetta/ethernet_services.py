"""Profile-bound IOS and autonomous IOS XE Ethernet service instances."""

import re

from .model import ConfigError
from .native import Statement
from .qos import NAME as POLICY_NAME

PROFILES = {"ios", "iosxe"}
IFACE = re.compile(
    r"(?:GigabitEthernet|TenGigabitEthernet|FastEthernet|Ethernet|Gi|Te|Fa)[0-9]+(?:/[0-9]+){0,4}"
)
HEADER = re.compile(r"service instance ([1-9][0-9]{0,4}) ethernet")
ENCAP = re.compile(r"encapsulation dot1q ([1-9][0-9]{0,3})(?: second-dot1q ([1-9][0-9]{0,3}))?")
EVC_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}")
# Keep HEADER restricted to the unnamed grammar also used by OTV.
XE_HEADER = re.compile(HEADER.pattern + rf"(?: ({EVC_NAME.pattern}))?")
SINGLE_TRANSLATE = re.compile(
    r"rewrite ingress tag translate 1-to-1 dot1q ([1-9][0-9]{0,3}) symmetric"
)
REWRITE_POP2 = "rewrite ingress tag pop 2 symmetric"
REWRITE_TRANSLATE = re.compile(
    r"rewrite ingress tag translate 2-to-2 dot1q ([1-9][0-9]{0,3}) second-dot1q ([1-9][0-9]{0,3}) symmetric"
)


def _fail():
    raise ConfigError("Invalid or unsupported Ethernet service instance")


def _vlan(value):
    if type(value) is not int and not (
        isinstance(value, str) and re.fullmatch(r"[1-9][0-9]{0,3}", value)
    ):
        _fail()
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
        self.header = XE_HEADER if profile == "iosxe" else HEADER
        self.evcs = []
        self.headers = {}
        self.no_ipv4 = set()

    def consume(self, statement: Statement):
        if not isinstance(statement, Statement):
            return False
        line, parents = statement.command, statement.parents
        if self.profile == "iosxe" and not parents and line.startswith("ethernet evc "):
            name = line.removeprefix("ethernet evc ")
            if not EVC_NAME.fullmatch(name):
                _fail()
            self.evcs.append(name)
            return True
        if not parents or not re.fullmatch(rf"interface {IFACE.pattern}", parents[0]):
            return False
        interface = parents[0][10:]
        if len(parents) == 1:
            if self.profile == "iosxe" and line == "no ip address":
                if interface in self.no_ipv4:
                    _fail()
                self.no_ipv4.add(interface)
                return True
            m = self.header.fullmatch(line)
            if not m:
                return False
            key = (interface, int(m[1]))
            if key in self.rows:
                _fail()
            row = {"interface": interface, "id": key[1]}
            self.rows[key] = row
            if self.profile == "iosxe" and m[2]:
                row["evc-name"] = m[2]
            self.headers[key] = line
            return True
        if len(parents) != 2:
            return False
        service = self.header.fullmatch(parents[1])
        if not service:
            return False
        key = (interface, int(service[1]))
        if self.headers.get(key) != parents[1]:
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
        if self.profile == "iosxe":
            if single := SINGLE_TRANSLATE.fullmatch(line):
                if not row.get("outer-vlan") or "inner-vlan" in row or "rewrite" in row:
                    _fail()
                row["rewrite"] = "translate-1-to-1-symmetric"
                row["rewrite-outer-vlan"] = _vlan(single[1])
                return True
            if binding := re.fullmatch(r"service-policy (input|output) (\S+)", line):
                leaf = "policy-" + binding[1]
                if leaf in row:
                    _fail()
                row[leaf] = binding[2]
                return True
            if line.startswith("bridge domain "):
                line = "bridge-domain " + line.removeprefix("bridge domain ")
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
        if not self.rows and not self.no_ipv4 and not self.evcs:
            return None
        data = {"profile": self.profile, "service-instance": list(self.rows.values())}
        if self.evcs:
            data["evc"] = sorted(self.evcs)
        if self.no_ipv4:
            data["no-ipv4-interface"] = sorted(self.no_ipv4)
        validate(data)
        return data


def validate(data):
    if (
        not isinstance(data, dict)
        or data.get("profile") not in PROFILES
        or "service-instance" not in data
        or set(data) - {"profile", "service-instance", "no-ipv4-interface", "evc"}
    ):
        _fail()
    if "evc" in data:
        evcs = data["evc"]
        if (
            data["profile"] != "iosxe"
            or not isinstance(evcs, list)
            or not evcs
            or not all(isinstance(name, str) and EVC_NAME.fullmatch(name) for name in evcs)
            or len({name.casefold() for name in evcs}) != len(evcs)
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
    if not isinstance(rows, list) or not (rows or data.get("evc") or data.get("no-ipv4-interface")):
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
                    "evc-name",
                    "policy-input",
                    "policy-output",
                }
            )
            or not required <= set(row)
        ):
            _fail()
        if (
            not isinstance(row["interface"], str)
            or not IFACE.fullmatch(row["interface"])
            or type(row["id"]) is not int
            or not 1 <= row["id"] <= 65535
        ):
            _fail()
        key = (row["interface"].casefold(), row["id"])
        if key in seen:
            _fail()
        seen.add(key)
        if any(
            type(row[k]) is not int
            for k in ("outer-vlan", "inner-vlan", "rewrite-outer-vlan", "rewrite-inner-vlan")
            if k in row
        ):
            _fail()
        if "outer-vlan" in row:
            _vlan(row["outer-vlan"])
        if "inner-vlan" in row:
            _vlan(row["inner-vlan"])
            if "outer-vlan" not in row:
                _fail()
        for leaf, pattern in (
            ("evc-name", EVC_NAME),
            ("policy-input", POLICY_NAME),
            ("policy-output", POLICY_NAME),
        ):
            if leaf in row and (
                data["profile"] != "iosxe"
                or not isinstance(row[leaf], str)
                or not pattern.fullmatch(row[leaf])
            ):
                _fail()
        if row.get("rewrite") == "translate-1-to-1-symmetric":
            if (
                data["profile"] != "iosxe"
                or "outer-vlan" not in row
                or "inner-vlan" in row
                or "rewrite-inner-vlan" in row
                or "rewrite-outer-vlan" not in row
            ):
                _fail()
            _vlan(row["rewrite-outer-vlan"])
        elif row.get("rewrite") == "pop-2-symmetric":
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
        if "rewrite-outer-vlan" in row and row.get("rewrite") not in {
            "translate-1-to-1-symmetric",
            "translate-2-to-2-symmetric",
        }:
            _fail()
        if "rewrite-inner-vlan" in row and row.get("rewrite") != "translate-2-to-2-symmetric":
            _fail()
        if "bridge-domain" in row and (
            type(row["bridge-domain"]) is not int or not 1 <= row["bridge-domain"] <= 65535
        ):
            _fail()


def validate_device(data, interfaces):
    validate(data)
    ports = {row["name"]: row["config"] for row in interfaces}
    for name in data.get("no-ipv4-interface", []):
        if name not in ports or "mode" in ports[name] or ports[name].get("routed") is False:
            _fail()
        cfg = ports[name]
        if cfg.get("address-client", {}).get("ipv4") or any(
            ":" not in addr for addr in cfg.get("address", [])
        ):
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


def validate_policies(data, qos):
    """Resolve local ingress policies only after validating the QoS subtree."""
    if data["profile"] != "iosxe":
        return
    attached = {row["policy-input"] for row in data["service-instance"] if "policy-input" in row}
    if not attached:
        return
    if qos["profile"] != "iosxe":
        raise ConfigError("Incompatible Ethernet service policy profile")
    for policy in qos["qos-policy-map"]:
        if policy["name"] not in attached:
            continue
        for traffic_class in policy["qos-policy-class"]:
            for action in traffic_class["qos-action"]:
                if action["kind"] not in {"police", "set-dscp", "set-cos", "set-qos-group"}:
                    raise ConfigError("Unsupported ingress Ethernet service queueing action")


def render_definitions(profile, data):
    validate(data)
    if data["profile"] != profile:
        _fail()
    return "".join(f"ethernet evc {name}\n!\n" for name in data.get("evc", []))


def interface_commands(profile, data):
    validate(data)
    if profile != data["profile"]:
        _fail()
    result = {name: ["no ip address"] for name in data.get("no-ipv4-interface", [])}
    for row in data["service-instance"]:
        lines = result.setdefault(row["interface"], [])
        suffix = " " + row["evc-name"] if "evc-name" in row else ""
        lines.append(f"service instance {row['id']} ethernet{suffix}")
        if "outer-vlan" in row:
            tags = f"encapsulation dot1q {row['outer-vlan']}"
            if "inner-vlan" in row:
                tags += f" second-dot1q {row['inner-vlan']}"
            lines.append(" " + tags)
        if row.get("rewrite") == "translate-1-to-1-symmetric":
            lines.append(
                f" rewrite ingress tag translate 1-to-1 dot1q {row['rewrite-outer-vlan']} symmetric"
            )
        elif row.get("rewrite") == "pop-2-symmetric":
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
        for direction in ("input", "output"):
            if policy := row.get("policy-" + direction):
                lines.append(f" service-policy {direction} {policy}")
        lines.append("!")
    return result


def render(profile, data):
    return render_definitions(profile, data) + "".join(
        f"interface {name}\n" + "".join(" " + line + "\n" for line in commands)
        for name, commands in interface_commands(profile, data).items()
    )
