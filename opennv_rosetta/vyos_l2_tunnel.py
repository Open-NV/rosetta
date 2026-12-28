"""Point-to-point Ethernet tunnels on VyOS. Keep L2 GRE separate from routed GRE."""

from __future__ import annotations

import re
from ipaddress import ip_address, ip_interface

from .model import ConfigError, ip

KEY = "vyos-ethernet-tunnel"
GRETAP = {"gretap", "ip6gretap"}
NAME = re.compile(r"(gnv|tun)(?:0|[1-9][0-9]{0,11})")


def require(condition):
    if not condition:
        raise ConfigError("Invalid or ambiguous VyOS Ethernet tunnel")


def gretap_names(statements):
    """Resolve the owner even when the encapsulation command follows its operands."""
    return {
        row.fields[3]
        for row in statements
        if len(row.fields) == 6
        and row.fields[:3] == ("set", "interfaces", "tunnel")
        and row.fields[4] == "encapsulation"
        and row.fields[5] in GRETAP
    }


def put(target, key, value):
    require(key not in target)
    target[key] = value


def number(value):
    require(re.fullmatch(r"0|[1-9][0-9]{0,7}", value))
    return int(value)


def consume(words, names, interface):
    if words[:3] == ("set", "interfaces", "geneve"):
        geneve = True
    elif words[:3] == ("set", "interfaces", "tunnel") and len(words) > 3 and words[3] in names:
        geneve = False
    else:
        return False
    require(len(words) >= 5)
    name = words[3]
    require(NAME.fullmatch(name) and name.startswith("gnv" if geneve else "tun"))
    cfg = interface(name)
    settings = cfg.setdefault(KEY, {"encapsulation": "geneve"} if geneve else {})
    match words[4:]:
        case ("remote", target):
            put(settings, "remote", ip(target))
        case ("encapsulation", kind) if not geneve and kind in GRETAP:
            put(settings, "encapsulation", kind)
        case ("source-address", source) if not geneve:
            put(settings, "source-address", ip(source))
        case ("vni", value) if geneve:
            put(settings, "vni", number(value))
        case ("port", value) if geneve:
            put(settings, "destination-port", number(value))
        case ("mac", value) if geneve:
            put(settings, "mac", value.lower())
        case ("mtu", value):
            put(cfg, "mtu", number(value))
        case ("description" | "vrf" as key, value):
            put(cfg, key, value)
        case ("disable",):
            put(cfg, "enabled", False)
        case ("address", address):
            prefixes = cfg.setdefault("address", [])
            canonical = ip(address, "interface")
            require(canonical not in prefixes)
            prefixes.append(canonical)
        case _:
            require(False)
    return True


def endpoint(value):
    address = ip_address(ip(value))
    require(
        not (
            address.is_unspecified
            or address.is_multicast
            or address.is_loopback
            or address.is_link_local
            or str(address) == "255.255.255.255"
        )
    )
    return address


def validate(interfaces):
    seen = set()
    for row in interfaces:
        cfg = row["config"]
        if KEY not in cfg:
            continue
        require(not set(cfg) - {"name", KEY, "address", "description", "mtu", "vrf", "enabled"})
        require(cfg.get("enabled", False) is False)
        name = cfg["name"]
        require(NAME.fullmatch(name))
        settings = cfg[KEY]
        encap = settings["encapsulation"]
        remote = endpoint(settings["remote"])
        if encap == "geneve":
            require(
                name.startswith("gnv") and "vni" in settings and "source-address" not in settings
            )
            require(1200 <= cfg.get("mtu", 1400) <= 16000)
            if "mac" in settings:
                mac = settings["mac"]
                require(
                    re.fullmatch("(?:[0-9a-f]{2}:){5}[0-9a-f]{2}", mac)
                    and int(mac[:2], 16) % 2 == 0
                    and mac != "00:00:00:00:00:00"
                )
            key = (encap, settings["vni"], settings.get("destination-port", 6081))
        else:
            require(name.startswith("tun") and encap in GRETAP)
            require(set(settings) == {"encapsulation", "source-address", "remote"})
            source = endpoint(settings["source-address"])
            require(
                source != remote
                and source.version == remote.version == (4 if encap == "gretap" else 6)
            )
            key = (encap, source, remote)
        require(key not in seen)
        seen.add(key)
        for prefix in cfg.get("address", []):
            inner = ip_interface(prefix)
            require(not (inner.ip.is_unspecified or inner.ip.is_multicast or inner.ip == remote))
            require(inner.version != 6 or cfg.get("mtu", 1280) >= 1280)


def lines(base, settings):
    if settings["encapsulation"] == "geneve":
        yield f"{base} vni {settings['vni']}"
        if "destination-port" in settings:
            yield f"{base} port {settings['destination-port']}"
        if "mac" in settings:
            yield f"{base} mac {settings['mac']}"
    else:
        yield f"{base} encapsulation {settings['encapsulation']}"
        yield f"{base} source-address {settings['source-address']}"
    yield f"{base} remote {settings['remote']}"
