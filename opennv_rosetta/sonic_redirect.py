"""SONiC ingress ACL redirection to a port, routed next hop or next-hop group."""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError

_PORT = re.compile(r"(?:Ethernet[0-9]+|PortChannel[0-9]{1,4})")
_INTERFACE = re.compile(_PORT.pattern + r"(?:\.[1-9][0-9]{0,3})?|Vlan[1-9][0-9]{0,3}")


def _invalid():
    raise ConfigError("Invalid or unsupported SONiC ACL redirect")


def _hop(value, position, family):
    host, sep, interface = value.partition("@")
    if "%" in host or position > 65535:
        _invalid()
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        raise ConfigError("Invalid SONiC ACL next hop") from None
    if (
        (family is not None and family != f"ipv{addr.version}")
        or addr.is_unspecified
        or addr.is_multicast
        or addr.is_loopback
        or str(addr) == "255.255.255.255"
        or (addr.version == 6 and addr.is_link_local and not sep)
    ):
        _invalid()
    hop = {"position": position, "address": str(addr)}
    if sep:
        if not _INTERFACE.fullmatch(interface):
            _invalid()
        if (interface.startswith("Vlan") and int(interface[4:]) > 4094) or (
            "." in interface and int(interface.split(".")[1]) > 4094
        ):
            _invalid()
        hop["outgoing-interface"] = interface
    return hop


def action(fields, family):
    """Read exactly one forwarding action, even when the rule precedes the table."""
    packet = fields.get("PACKET_ACTION")
    if "REDIRECT_ACTION" in fields:
        if packet is not None:
            _invalid()
        target = fields["REDIRECT_ACTION"]
        encoding = "redirect-action"
    elif packet in {"FORWARD", "DROP"}:
        return {"action": "accept" if packet == "FORWARD" else "drop"}
    elif packet and packet.startswith("REDIRECT:"):
        target = packet.removeprefix("REDIRECT:")
        encoding = "packet-action"
    else:
        _invalid()
    redirect = {"encoding": encoding}
    if _PORT.fullmatch(target):
        redirect["port"] = target
    else:
        hops = [_hop(value, i, family) for i, value in enumerate(target.split(","), 1)]
        if len({(h["address"], h.get("outgoing-interface")) for h in hops}) != len(hops):
            _invalid()
        redirect["redirect-next-hop"] = hops
    return {"action": "redirect", "sonic-redirect": redirect}


def fields(redirect, family):
    """Rebuild one native action and reject noncanonical or lossy structured input."""
    if not isinstance(redirect, dict):
        _invalid()
    if "port" in redirect:
        target = redirect["port"]
        if not isinstance(target, str) or not _PORT.fullmatch(target):
            _invalid()
    else:
        hops = redirect.get("redirect-next-hop")
        if not isinstance(hops, list) or not hops:
            _invalid()
        parts = []
        for hop in hops:
            if not isinstance(hop, dict) or type(hop.get("position")) is not int:
                _invalid()
            address = hop.get("address")
            interface = hop.get("outgoing-interface", "")
            if not isinstance(address, str) or not isinstance(interface, str):
                _invalid()
            parts.append(address + ("@" + interface if interface else ""))
        target = ",".join(parts)
    result = (
        {"REDIRECT_ACTION": target}
        if redirect.get("encoding") == "redirect-action"
        else {"PACKET_ACTION": "REDIRECT:" + target}
    )
    if action(result, family)["sonic-redirect"] != redirect:
        _invalid()
    return result


def validate(acl, rule):
    """Custom packet-only table definitions do not declare redirect capability."""
    if rule["action"] != "redirect":
        if "sonic-redirect" in rule:
            _invalid()
        return
    if acl["native-platform"] != "sonic" or "sonic-type" in acl or acl["stage"] != "INGRESS":
        _invalid()
    ports = acl["ports"]
    if (
        not ports
        or not all(isinstance(p, str) and _PORT.fullmatch(p) for p in ports)
        or len(set(ports)) != len(ports)
    ):
        _invalid()
    fields(rule.get("sonic-redirect"), acl["family"])
