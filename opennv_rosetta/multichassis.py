"""Selected two-switch control and downstream bundle bindings, scoped to EOS or NX-OS."""

from __future__ import annotations

import re
from ipaddress import ip_address

from .model import ConfigError, ip
from .policy import store

PROFILES = {"eos", "nxos"}
_LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,31}")
_PORT = re.compile(r"(?i:port-channel)([1-9][0-9]{0,4})")


def _unicast(address):
    obj = ip_address(ip(address, family=4))
    if (
        obj.is_unspecified
        or obj.is_multicast
        or obj.is_loopback
        or obj.is_reserved
        or obj.is_link_local
        or int(obj) < 2**24
    ):
        raise ConfigError("Expected a unicast peer endpoint")
    return str(obj)


def _number(number, maximum):
    if type(number) is not int or not 1 <= number <= maximum:
        raise ConfigError("Multichassis identifier outside profile bounds")


def _label(value):
    if not isinstance(value, str) or not _LABEL.fullmatch(value):
        raise ConfigError("Invalid multichassis identifier")


def _heartbeat_address(value):
    try:
        parsed = ip_address(value)
    except (TypeError, ValueError):
        raise ConfigError("Invalid MLAG heartbeat address") from None
    if (
        str(parsed) != value
        or parsed.is_unspecified
        or parsed.is_multicast
        or parsed.is_loopback
        or parsed.is_reserved
        or parsed.is_link_local
    ):
        raise ConfigError("Invalid MLAG heartbeat address")
    return value


def _delay(value):
    if value == "infinity":
        return value
    if not isinstance(value, str) or not re.fullmatch(r"0|[1-9][0-9]{0,4}", value):
        raise ConfigError("Invalid MLAG reload delay")
    number = int(value)
    if not 0 <= number <= 86400:
        raise ConfigError("MLAG reload delay outside documented range")
    return number


def _port(value):
    match = _PORT.fullmatch(value) if isinstance(value, str) else None
    if not match or int(match[1]) > 65535:
        raise ConfigError("Expected a port-channel interface")
    return int(match[1])


class Projection:
    def __init__(self, profile):
        self.profile = profile
        self.header = None
        self.row = {"profile": profile}

    def consume(self, stmt):
        cmd = stmt.command
        eos = self.profile == "eos"
        if not stmt.parents:
            domain = re.fullmatch(r"vpc domain ([1-9][0-9]{0,3})", cmd)
            if (cmd == "mlag configuration" and eos) or (domain and not eos):
                if self.header:
                    raise ConfigError("Repeated multichassis domain")
                self.header = cmd
                if not eos:
                    self.row["domain"] = domain[1]
                return True
            return False
        if len(stmt.parents) != 1:
            return False
        parent = stmt.parents[0]
        if parent == self.header:
            if eos and (
                match := re.fullmatch(
                    r"(domain-id|local-interface|peer-address|peer-link) (\S+)", cmd
                )
            ):
                key = "domain" if match[1] == "domain-id" else match[1]
                store(self.row, key, match[2])
                return True
            if eos and (
                match := re.fullmatch(r"peer-link (?i:port-channel) ([1-9][0-9]{0,4})", cmd)
            ):
                store(self.row, "peer-link", "Port-Channel" + match[1])
                return True
            if eos and (match := re.fullmatch(r"peer-address heartbeat (\S+)(?: vrf (\S+))?", cmd)):
                heartbeat = {"peer-address": _heartbeat_address(match[1])}
                if match[2] is not None:
                    _label(match[2])
                    heartbeat["vrf"] = match[2]
                store(self.row, "heartbeat", heartbeat)
                return True
            if eos and (
                match := re.fullmatch(r"reload-delay(?: mlag)? (infinity|0|[1-9][0-9]{0,4})", cmd)
            ):
                store(self.row, "reload-delay", _delay(match[1]))
                return True
            if eos and (
                match := re.fullmatch(r"reload-delay non-mlag (infinity|0|[1-9][0-9]{0,4})", cmd)
            ):
                store(self.row, "reload-delay-non-mlag", _delay(match[1]))
                return True
            if eos and cmd == "reload-delay mode lacp standby":
                store(self.row, "reload-delay-mode", "lacp-standby")
                return True
            if not eos and (match := re.fullmatch(r"role priority ([1-9][0-9]{0,4})", cmd)):
                store(self.row, "role-priority", int(match[1]))
                return True
            if not eos and (
                match := re.fullmatch(
                    r"peer-keepalive destination (\S+) source (\S+) vrf (\S+)", cmd
                )
            ):
                store(
                    self.row,
                    "keepalive",
                    {"destination": match[1], "source": match[2], "vrf": match[3]},
                )
                return True
        if not parent.startswith("interface "):
            return False
        name = parent[10:]
        if not eos and cmd == "vpc peer-link":
            store(self.row, "peer-link", name)
            return True
        keyword = "mlag" if eos else "vpc"
        if match := re.fullmatch(keyword + r" ([1-9][0-9]{0,3})", cmd):
            self.row.setdefault("mc-member", []).append({"interface": name, "id": int(match[1])})
            return True
        return False

    def data(self):
        if self.header and "domain" not in self.row:
            raise ConfigError("Missing multichassis domain identifier")
        if len(self.row) == 1:
            return None
        validate(self.row)
        return self.row


def validate(row):
    if not isinstance(row, dict) or row.get("profile") not in ("nxos", "eos"):
        raise ConfigError("Invalid multichassis profile")
    eos = row["profile"] == "eos"
    common = {"profile", "domain", "peer-link", "mc-member"}
    extra = (
        {
            "local-interface",
            "peer-address",
            "heartbeat",
            "reload-delay",
            "reload-delay-non-mlag",
            "reload-delay-mode",
        }
        if eos
        else {"keepalive", "role-priority"}
    )
    if row.keys() - common - extra or len(row) == 1:
        raise ConfigError("Unsupported multichassis setting")
    if "domain" not in row and (extra & row.keys() or (eos and "peer-link" in row)):
        raise ConfigError("Missing multichassis domain context")
    if "domain" in row:
        domain = row["domain"]
        _label(domain)
        if not eos and (not re.fullmatch(r"[1-9][0-9]{0,3}", domain) or int(domain) > 1000):
            raise ConfigError("Invalid vPC domain")
    if "role-priority" in row:
        _number(row["role-priority"], 65535)
    if "local-interface" in row:
        name = row["local-interface"]
        if (
            not isinstance(name, str)
            or not re.fullmatch(r"Vlan[1-9][0-9]{0,3}", name)
            or int(name[4:]) > 4094
        ):
            raise ConfigError("Expected the MLAG control SVI")
    if "peer-address" in row:
        _unicast(row["peer-address"])
    if "heartbeat" in row:
        heartbeat = row["heartbeat"]
        if not isinstance(heartbeat, dict) or set(heartbeat) not in (
            {"peer-address"},
            {"peer-address", "vrf"},
        ):
            raise ConfigError("Incomplete MLAG heartbeat setting")
        _heartbeat_address(heartbeat["peer-address"])
        if "vrf" in heartbeat:
            _label(heartbeat["vrf"])
    for key in ("reload-delay", "reload-delay-non-mlag"):
        if key in row:
            value = row[key]
            if value != "infinity" and (type(value) is not int or not 0 <= value <= 86400):
                raise ConfigError("MLAG reload delay outside documented range")
    if "reload-delay-mode" in row and row["reload-delay-mode"] != "lacp-standby":
        raise ConfigError("Invalid MLAG reload-delay mode")
    if "keepalive" in row:
        ka = row["keepalive"]
        if not isinstance(ka, dict) or set(ka) != {"destination", "source", "vrf"}:
            raise ConfigError("Incomplete keepalive")
        _label(ka["vrf"])
        if _unicast(ka["source"]) == _unicast(ka["destination"]):
            raise ConfigError("Keepalive endpoints must be distinct")
    members = row.get("mc-member", [])
    if not isinstance(members, list) or ("mc-member" in row and not members):
        raise ConfigError("Invalid downstream links")
    used_ports = {_port(row["peer-link"])} if "peer-link" in row else set()
    used_ids = set()
    for member in members:
        if not isinstance(member, dict) or set(member) != {"interface", "id"}:
            raise ConfigError("Invalid downstream link")
        index = _port(member["interface"])
        _number(member["id"], 2000 if eos else 4096)
        if index in used_ports or member["id"] in used_ids:
            raise ConfigError("Duplicate bundle binding or peer link reused downstream")
        used_ports.add(index)
        used_ids.add(member["id"])


def render(platform, row):
    validate(row)
    if row["profile"] != platform:
        raise ConfigError("Multichassis configuration requires the original platform")
    lines = []
    if platform == "eos" and "domain" in row:
        lines.extend(["mlag configuration", " domain-id " + row["domain"]])
        for key in ("local-interface", "peer-address", "peer-link"):
            if key in row:
                lines.append(f" {key} {row[key]}")
        if heartbeat := row.get("heartbeat"):
            suffix = f" vrf {heartbeat['vrf']}" if "vrf" in heartbeat else ""
            lines.append(f" peer-address heartbeat {heartbeat['peer-address']}{suffix}")
        if "reload-delay" in row:
            lines.append(f" reload-delay mlag {row['reload-delay']}")
        if "reload-delay-non-mlag" in row:
            lines.append(f" reload-delay non-mlag {row['reload-delay-non-mlag']}")
        if row.get("reload-delay-mode") == "lacp-standby":
            lines.append(" reload-delay mode lacp standby")
    if platform == "nxos":
        if "domain" in row:
            lines.append("vpc domain " + row["domain"])
            if "role-priority" in row:
                lines.append(f" role priority {row['role-priority']}")
            if ka := row.get("keepalive"):
                lines.append(
                    f" peer-keepalive destination {ka['destination']} source {ka['source']} vrf {ka['vrf']}"
                )
        if "peer-link" in row:
            lines.extend(["interface " + row["peer-link"], " vpc peer-link"])
    keyword = "mlag" if platform == "eos" else "vpc"
    for member in row.get("mc-member", []):
        lines.extend(["interface " + member["interface"], f" {keyword} {member['id']}"])
    return "\n".join(lines) + "\n"
