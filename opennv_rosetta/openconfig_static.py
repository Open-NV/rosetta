"""Map same-table static IP next hops to OpenConfig network instances."""

from ipaddress import ip_address

from .model import ConfigError
from .openconfig_switching import DEFAULT

STATIC = "openconfig-policy-types:STATIC"
PROTOCOL = {"identifier": STATIC, "name": "STATIC"}
GLOBAL = "static-route"
SCOPED = "vrf-static-route"


def _gateway(value):
    try:
        gateway = ip_address(value)
    except ValueError:
        raise ConfigError("Expected an IP next hop without discard or reject semantics") from None
    if (
        gateway.is_unspecified
        or gateway.is_loopback
        or gateway.is_multicast
        or (gateway.version == 4 and (gateway.is_reserved or int(gateway) < 2**24))
        or (
            gateway.version == 6
            and (gateway.is_link_local or gateway.ipv4_mapped or gateway.scope_id)
        )
    ):
        raise ConfigError("Expected a unicast next hop usable without an interface reference")
    return value


def export_routes(routing, instances):
    """Combine native rows with the same prefix, keeping every routing table distinct."""
    if not routing or routing.keys() - {GLOBAL, SCOPED} or not all(routing.values()):
        raise ConfigError("OpenConfig routing requires nonempty static route lists only")
    tables = {}
    for kind, rows in routing.items():
        for row in rows:
            if row.keys() - {"vrf", "prefix", "next-hop"}:
                raise ConfigError("OpenConfig cannot preserve these native static route options")
            if kind == SCOPED:
                name = row["vrf"]
                if name == "default" or name not in instances:
                    raise ConfigError("Declare the named VRF for each scoped static route")
            else:
                name = "default"
                instances.setdefault(name, {"name": name, "config": dict(DEFAULT)})
            paths = tables.setdefault(name, {}).setdefault(row["prefix"], [])
            hop = _gateway(row["next-hop"])
            # IP-only routes do not constrain resolution to a single egress port.
            paths.append({"index": hop, "config": {"index": hop, "next-hop": hop, "recurse": True}})
    for name, prefixes in tables.items():
        rows = [
            {"prefix": prefix, "config": {"prefix": prefix}, "next-hops": {"next-hop": paths}}
            for prefix, paths in prefixes.items()
        ]
        protocol = {**PROTOCOL, "config": dict(PROTOCOL), "static-routes": {"static": rows}}
        instances[name]["protocols"] = {"protocol": [protocol]}


def import_routes(instance, device):
    """Consume one STATIC protocol, leaving VLANs and VRF memberships to their mappers."""
    protocols = instance.pop("protocols")["protocol"]
    if len(protocols) != 1 or protocols[0]["config"] != PROTOCOL:
        raise ConfigError("Expected one STATIC protocol named STATIC per network instance")
    name = instance["name"]
    kind = GLOBAL if name == "default" else SCOPED
    rows = device.setdefault("routing", {}).setdefault(kind, [])
    for route in protocols[0]["static-routes"]["static"]:
        for path in route["next-hops"]["next-hop"]:
            cfg = path["config"]
            if cfg.get("recurse") is not True:
                raise ConfigError("IP-only static routes require explicit recursive resolution")
            row = {"prefix": route["prefix"], "next-hop": _gateway(cfg["next-hop"])}
            if kind == SCOPED:
                row["vrf"] = name
            rows.append(row)


def normalize_paths(instance):
    """Ignore list order and nonsemantic next-hop identifiers after schema validation."""
    for protocol in instance.get("protocols", {}).get("protocol", []):
        routes = protocol["static-routes"]["static"]
        routes.sort(key=lambda row: row["prefix"])
        for route in routes:
            paths = route["next-hops"]["next-hop"]
            for path in paths:
                cfg = path["config"]
                if path["index"] != cfg["index"]:
                    raise ConfigError("The next-hop index and its configuration must agree")
                path["index"] = cfg["index"] = cfg["next-hop"]
            paths.sort(key=lambda path: path["index"])
