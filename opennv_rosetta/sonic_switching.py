"""Community SONiC CONFIG_DB spanning tree, FDB and MCLAG settings."""

import re
from ipaddress import AddressValueError, IPv4Address

from .model import ConfigError

PROFILES = {"sonic"}
PORT = re.compile(r"(?:Ethernet[0-9]+|PortChannel[0-9]+)")
PORTCHANNEL = re.compile(r"PortChannel[0-9]+")
MODES = {"pvst", "mst"}
TIMERS = {"keepalive_interval": (1, 60), "session_timeout": (30, 3600)}
DOMAIN_FIELDS = {"source_ip", "peer_ip", "peer_link"}
FIELDS = {
    "enabled",
    "bpdu_guard",
    "bpdu_guard_do_disable",
    "edge_port",
    "portfast",
    "root_guard",
    "uplink_fast",
    "link_type",
    "path_cost",
    "priority",
}


def _bool(value):
    if value == "true":
        return True
    if value == "false":
        return False
    raise ConfigError("Invalid SONiC STP boolean")


def _uint(value, low, high):
    if isinstance(value, str) and re.fullmatch(r"0|[1-9][0-9]{0,9}", value):
        value = int(value)
    return _integer(value, low, high)


def parse(tables):
    result = {"profile": "sonic"}
    stp = tables.get("STP", {})
    if stp:
        if set(stp) != {"GLOBAL"} or not isinstance(stp["GLOBAL"], dict):
            raise ConfigError("Unsupported SONiC STP global rows")
        row = stp["GLOBAL"]
        if not row or set(row) - {"mode", "priority", "hello_time", "forward_delay", "max_age"}:
            raise ConfigError("Unsupported SONiC STP global field")
        global_cfg = {}
        if "mode" in row:
            if row["mode"] not in MODES:
                raise ConfigError("Unsupported SONiC STP mode")
            global_cfg["mode"] = row["mode"]
        for native, leaf, bounds in (
            ("priority", "priority", (0, 61440)),
            ("hello_time", "hello-time", (1, 10)),
            ("forward_delay", "forward-delay", (4, 30)),
            ("max_age", "max-age", (6, 40)),
        ):
            if native in row:
                global_cfg[leaf] = _uint(row[native], *bounds)
        if global_cfg:
            result["global"] = global_cfg
    ports = tables.get("STP_PORT", {})
    if ports:
        result["port"] = []
        for name, fields in ports.items():
            if not PORT.fullmatch(name) or not isinstance(fields, dict) or set(fields) - FIELDS:
                raise ConfigError("Unsupported SONiC STP port row")
            row = {"interface": name}
            for native in FIELDS & fields.keys():
                value = fields[native]
                if native in {"link_type"}:
                    if value not in {"point-to-point", "shared", "auto"}:
                        raise ConfigError("Invalid SONiC STP link type")
                    row[native.replace("_", "-")] = value
                elif native in {"path_cost", "priority"}:
                    row[native.replace("_", "-")] = _uint(
                        value,
                        0 if native == "priority" else 1,
                        240 if native == "priority" else 200000000,
                    )
                else:
                    row[native.replace("_", "-")] = _bool(value)
            result["port"].append(row)
    fdb = tables.get("FDB_SYNC", {})
    if fdb:
        if (
            set(fdb) != {"global"}
            or not isinstance(fdb["global"], dict)
            or set(fdb["global"]) != {"mac_sync_mode"}
        ):
            raise ConfigError("Unsupported SONiC FDB synchronization row")
        mode = fdb["global"]["mac_sync_mode"]
        if mode not in {"kernel", "fpm"}:
            raise ConfigError("Invalid SONiC FDB synchronization mode")
        result["fdb-sync-mode"] = mode
    domains = tables.get("MCLAG_DOMAIN", {})
    if domains:
        if len(domains) > 1:
            raise ConfigError("SONiC supports one MCLAG domain")
        result["mclag-domain"] = []
        for name, fields in domains.items():
            if (
                not re.fullmatch(r"[1-9][0-9]{0,3}", name)
                or not isinstance(fields, dict)
                or not DOMAIN_FIELDS <= set(fields) <= DOMAIN_FIELDS | TIMERS.keys()
            ):
                raise ConfigError("Unsupported SONiC MCLAG domain row")
            result["mclag-domain"].append(
                {
                    "domain-id": int(name),
                    "source-address": _ipv4(fields["source_ip"]),
                    "peer-address": _ipv4(fields["peer_ip"]),
                    "peer-link": fields["peer_link"],
                    **{
                        key.replace("_", "-"): _uint(fields[key], 1, limit)
                        for key, (_, limit) in TIMERS.items()
                        if key in fields
                    },
                }
            )
    unique = tables.get("MCLAG_UNIQUE_IP", {})
    if unique:
        result["mclag-unique-ip"] = []
        for name, fields in unique.items():
            vlan = re.fullmatch(r"Vlan([1-9][0-9]{0,3})", name)
            if not vlan or fields != {"unique_ip": "enable"}:
                raise ConfigError("Expected an enabled SONiC MCLAG unique IP VLAN")
            result["mclag-unique-ip"].append({"vlan-id": int(vlan[1]), "enabled": True})
    members = tables.get("MCLAG_INTERFACE", {})
    if members:
        result["mclag-member"] = []
        for key, fields in members.items():
            domain, sep, interface = key.partition("|")
            if (
                not sep
                or not re.fullmatch(r"[1-9][0-9]{0,3}", domain)
                or not PORTCHANNEL.fullmatch(interface)
                or not isinstance(fields, dict)
                or set(fields) != {"if_type"}
                or fields["if_type"] != "PortChannel"
            ):
                raise ConfigError("Unsupported SONiC MCLAG member row")
            result["mclag-member"].append(
                {"domain-id": int(domain), "interface": interface, "type": fields["if_type"]}
            )
    validate(result)
    return result


def _integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ConfigError("Invalid SONiC switching number")
    return value


def effective_timers(domain):
    """Apply YANG defaults for comparison without adding them to the saved model."""
    return {
        key: _integer(domain.get(key.replace("_", "-"), default), 1, limit)
        for key, (default, limit) in TIMERS.items()
    }


def validate(data):
    if (
        not isinstance(data, dict)
        or data.get("profile") != "sonic"
        or set(data)
        - {
            "profile",
            "global",
            "port",
            "fdb-sync-mode",
            "mclag-domain",
            "mclag-member",
            "mclag-unique-ip",
        }
    ):
        raise ConfigError("Invalid SONiC switching profile")
    if len(data) == 1 or any(
        k in data and not data[k]
        for k in ("port", "global", "mclag-member", "mclag-domain", "mclag-unique-ip")
    ):
        raise ConfigError("Empty SONiC switching settings")
    if "global" in data:
        g = data["global"]
        if not isinstance(g, dict) or set(g) - {
            "mode",
            "priority",
            "hello-time",
            "forward-delay",
            "max-age",
        }:
            raise ConfigError("Invalid SONiC STP global configuration")
        if g.get("mode") not in ("pvst", "mst"):
            raise ConfigError("Invalid SONiC STP mode")
        for k, (lo, hi) in {
            "priority": (0, 61440),
            "hello-time": (1, 10),
            "forward-delay": (4, 30),
            "max-age": (6, 40),
        }.items():
            if k in g:
                _integer(g[k], lo, hi)
    if not isinstance(data.get("port", []), list) or any(
        not isinstance(row, dict) for row in data.get("port", [])
    ):
        raise ConfigError("Invalid SONiC STP port list")
    mode = data.get("global", {}).get("mode")
    pvst = any(p.get("portfast") is True for p in data.get("port", []))
    mst = any(p.get("edge-port") is True or "link-type" in p for p in data.get("port", []))
    if (pvst and mst) or (pvst and mode == "mst") or (mst and mode == "pvst"):
        raise ConfigError("Conflicting spanning tree mode and port settings")
    seen = set()
    for row in data.get("port", []):
        if (
            not isinstance(row, dict)
            or set(row) - ({"interface"} | {x.replace("_", "-") for x in FIELDS})
            or not PORT.fullmatch(row.get("interface", ""))
        ):
            raise ConfigError("Invalid SONiC STP port configuration")
        if len(row) == 1:
            raise ConfigError("SONiC port has no STP settings")
        if row["interface"] in seen:
            raise ConfigError("Duplicate SONiC STP port")
        seen.add(row["interface"])
        if "link-type" in row and row["link-type"] not in ("auto", "point-to-point", "shared"):
            raise ConfigError("Invalid SONiC STP link type")
        for leaf, bounds in (("path-cost", (1, 200000000)), ("priority", (0, 240))):
            if leaf in row:
                _integer(row[leaf], *bounds)
        for k, v in row.items():
            if (
                k
                in {
                    "enabled",
                    "bpdu-guard",
                    "bpdu-guard-do-disable",
                    "edge-port",
                    "portfast",
                    "root-guard",
                    "uplink-fast",
                }
                and type(v) is not bool
            ):
                raise ConfigError("Invalid SONiC STP port boolean")
    if "fdb-sync-mode" in data and data["fdb-sync-mode"] not in {"kernel", "fpm"}:
        raise ConfigError("Invalid SONiC FDB synchronization mode")
    domains = data.get("mclag-domain", [])
    if not isinstance(domains, list) or len(domains) > 1:
        raise ConfigError("SONiC supports one MCLAG domain")
    domain_ids = set()
    addresses = set()
    for domain in domains:
        required = {"domain-id", "source-address", "peer-address", "peer-link"}
        if not isinstance(domain, dict) or not required <= set(domain) <= required | {
            "keepalive-interval",
            "session-timeout",
        }:
            raise ConfigError("Invalid SONiC MCLAG domain")
        did = _integer(domain["domain-id"], 1, 4095)
        source, peer = _ipv4(domain["source-address"]), _ipv4(domain["peer-address"])
        if source == peer or source in addresses or peer in addresses:
            raise ConfigError("Duplicate or conflicting SONiC MCLAG peer address")
        addresses.update((source, peer))
        domain_ids.add(did)
        if not isinstance(domain["peer-link"], str) or not PORT.fullmatch(domain["peer-link"]):
            raise ConfigError("Invalid SONiC MCLAG peer link")
        timers = effective_timers(domain)
        if timers["keepalive_interval"] * 3 > timers["session_timeout"]:
            raise ConfigError("SONiC MCLAG timeout must be at least three keepalive intervals")
    unique = data.get("mclag-unique-ip", [])
    if not isinstance(unique, list) or (unique and not domains):
        raise ConfigError("MCLAG unique IP requires an MCLAG domain")
    vlans = set()
    for row in unique:
        if (
            not isinstance(row, dict)
            or set(row) != {"vlan-id", "enabled"}
            or row["enabled"] is not True
        ):
            raise ConfigError("Invalid MCLAG unique IP row")
        vlan = _integer(row["vlan-id"], 1, 4094)
        if vlan in vlans:
            raise ConfigError("Duplicate MCLAG unique IP VLAN")
        vlans.add(vlan)
    member_keys = set()
    member_ports = set()
    for member in data.get("mclag-member", []):
        if (
            not isinstance(member, dict)
            or set(member) != {"domain-id", "interface", "type"}
            or member["type"] != "PortChannel"
            or not PORTCHANNEL.fullmatch(member["interface"])
        ):
            raise ConfigError("Invalid SONiC MCLAG member")
        _integer(member["domain-id"], 1, 4095)
        key = (member["domain-id"], member["interface"])
        if any(row["peer-link"] == member["interface"] for row in domains):
            raise ConfigError("SONiC peer link cannot be a multichassis member")
        if key in member_keys or member["interface"] in member_ports:
            raise ConfigError("Duplicate or conflicting SONiC MCLAG member")
        if domain_ids and member["domain-id"] not in domain_ids:
            raise ConfigError("SONiC MCLAG member references an undefined domain")
        member_keys.add(key)
        member_ports.add(member["interface"])
    return data


def config_db(data):
    validate(data)
    out = {}
    if g := data.get("global"):
        out["STP"] = {"GLOBAL": {k.replace("-", "_"): str(v) for k, v in g.items()}}
    if ports := data.get("port"):
        out["STP_PORT"] = {
            r["interface"]: {
                k.replace("-", "_"): str(v).lower() if type(v) is bool else str(v)
                for k, v in r.items()
                if k != "interface"
            }
            for r in ports
        }
    if "fdb-sync-mode" in data:
        out["FDB_SYNC"] = {"global": {"mac_sync_mode": data["fdb-sync-mode"]}}
    if domains := data.get("mclag-domain"):
        out["MCLAG_DOMAIN"] = {
            str(row["domain-id"]): {
                "source_ip": row["source-address"],
                "peer_ip": row["peer-address"],
                "peer_link": row["peer-link"],
                **{
                    key: str(row[key.replace("_", "-")])
                    for key in TIMERS
                    if key.replace("_", "-") in row
                },
            }
            for row in domains
        }
    if unique := data.get("mclag-unique-ip"):
        out["MCLAG_UNIQUE_IP"] = {
            f"Vlan{row['vlan-id']}": {"unique_ip": "enable"} for row in unique
        }
    if members := data.get("mclag-member"):
        out["MCLAG_INTERFACE"] = {
            f"{row['domain-id']}|{row['interface']}": {"if_type": row["type"]} for row in members
        }
    return out


def _ipv4(value):
    try:
        parsed = IPv4Address(value)
    except (AddressValueError, TypeError, ValueError):
        raise ConfigError("Invalid SONiC MCLAG IPv4 address") from None
    if str(parsed) != value:
        raise ConfigError("Noncanonical SONiC MCLAG IPv4 address")
    return str(parsed)


class Projection:
    def __init__(self, platform):
        if platform != "sonic":
            raise ConfigError("SONiC switching is profile-bound")
        self.tables = {}

    def consume(self, stmt):
        if stmt.parents and stmt.parents[0] in {
            "STP",
            "STP_PORT",
            "FDB_SYNC",
            "MCLAG_DOMAIN",
            "MCLAG_INTERFACE",
            "MCLAG_UNIQUE_IP",
        }:
            table = stmt.parents[0]
            rows = self.tables.setdefault(table, {})
            if stmt.command in rows:
                raise ConfigError("Duplicate SONiC STP row")
            if (
                len(stmt.parents) != 1
                or not isinstance(stmt.command, str)
                or not isinstance(stmt.fields, dict)
                or not stmt.fields
                or any(not isinstance(v, str) for v in stmt.fields.values())
            ):
                raise ConfigError("Expected CONFIG_DB string attributes")
            rows[stmt.command] = dict(stmt.fields)
            return True
        return False

    def data(self):
        return parse(self.tables) if self.tables else None
