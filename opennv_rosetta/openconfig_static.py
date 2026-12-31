"""Map same-table static IP next hops to OpenConfig network instances."""

from ipaddress import ip_address, ip_interface

from .bfd import IOS_ETHERNET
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
        raise ConfigError("Expected a unicast static route gateway in the supported address range")
    return value


def _key(row):
    return (row.get("vrf"), row["prefix"], row["next-hop"])


def _interface_ref(row, name, ports):
    # The route must point at an existing L3 unit in this network instance.
    # Do not manufacture an interface to make an isolated route pass validation.
    port = ports.get(name)
    parent, dot, index = name.partition(".")
    if not port or not IOS_ETHERNET.fullmatch(parent) or port.get("vrf") != row.get("vrf"):
        raise ConfigError("Include the routed Ethernet interface for these static route options")
    gateway = ip_address(row["next-hop"])
    addresses = [ip_interface(value) for value in port.get("address", [])]
    if any(gateway == address.ip for address in addresses) or not any(
        gateway in address.network
        and (
            gateway.version != 4
            or address.network.prefixlen >= 31
            or gateway not in {address.network.network_address, address.network.broadcast_address}
        )
        for address in addresses
    ):
        raise ConfigError("A constrained gateway must be on the specified Ethernet link")
    return {"config": {"interface": parent, "subinterface": int(index) if dot else 0}}


def export_routes(routing, instances, ports, platform, imported_egresses):
    """Combine native rows with the same prefix, keeping every routing table distinct."""
    if not routing or routing.keys() - {GLOBAL, SCOPED} or not all(routing.values()):
        raise ConfigError("OpenConfig routing requires nonempty static route lists only")
    tables = {}
    for kind, rows in routing.items():
        for row in rows:
            options = row.keys() - {"vrf", "prefix", "next-hop"}
            egress = (imported_egresses or {}).get(_key(row))
            if options == {"outgoing-interface"} and platform == "sonic":
                egress = row["outgoing-interface"]
            elif (
                options == {"profile", "exit-interface"}
                and platform in {"ios", "iosxe"}
                and row["profile"] == platform
            ):
                egress = row["exit-interface"]
            elif options:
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
            path = {
                "index": hop,
                "config": {"index": hop, "next-hop": hop, "recurse": egress is None},
            }
            if egress is not None:
                path["interface-ref"] = _interface_ref(row, egress, ports)
            paths.append(path)
    for name, prefixes in tables.items():
        rows = [
            {"prefix": prefix, "config": {"prefix": prefix}, "next-hops": {"next-hop": paths}}
            for prefix, paths in prefixes.items()
        ]
        protocol = {**PROTOCOL, "config": dict(PROTOCOL), "static-routes": {"static": rows}}
        instances[name]["protocols"] = {"protocol": [protocol]}


def import_routes(instance, device, egresses):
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
            row = {"prefix": route["prefix"], "next-hop": _gateway(cfg["next-hop"])}
            if kind == SCOPED:
                row["vrf"] = name
            if "interface-ref" in path:
                ref = path["interface-ref"]["config"]
                unit = ref["subinterface"]
                if type(unit) is not int or cfg.get("recurse") is not False:
                    raise ConfigError(
                        "Interface-specific next hops require explicit nonrecursive resolution"
                    )
                egresses[_key(row)] = ref["interface"] + (f".{unit}" if unit else "")
            elif cfg.get("recurse") is not True:
                raise ConfigError("IP-only static routes require explicit recursive resolution")
            rows.append(row)


def bind_egresses(device, egresses, platform, interface_map):
    """Apply the same parent-port rename to the route and its L3 interface."""
    if not egresses:
        return
    for kind in (GLOBAL, SCOPED):
        for row in device["routing"].get(kind, []):
            if _key(row) not in egresses:
                continue
            parent, dot, unit = egresses[_key(row)].partition(".")
            name = interface_map.get(parent, parent) + dot + unit
            if platform == "sonic":
                row["outgoing-interface"] = name
            elif (
                platform in {"ios", "iosxe"}
                and kind == GLOBAL
                and not dot
                and ":" not in row["prefix"]
            ):
                row.update({"profile": platform, "exit-interface": name})
            else:
                raise ConfigError("Target cannot preserve this static route's Ethernet interface")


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
