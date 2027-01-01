"""Autonomous IOS XE Ethernet over GRE fragments and device interfaces."""

from __future__ import annotations

import json
import re
from copy import deepcopy
from functools import lru_cache
from ipaddress import ip_address, ip_interface
from pathlib import Path

from yangson.datamodel import DataModel
from yangson.enumerations import ContentType
from yangson.exceptions import YangsonException

from .model import ConfigError

ROOT = "opennv-iosxe-eogre:eogre"
_MAC = re.compile(r"[0-9a-fA-F]{4}(?:\.[0-9a-fA-F]{4}){2}\Z")
_ETHERNET = re.compile(
    r"(?:GigabitEthernet|TenGigabitEthernet)(?:0|[1-9][0-9]{0,4})(?:/(?:0|[1-9][0-9]{0,4})){0,3}\Z"
)
_LOOPBACK = re.compile(r"Loopback(0|[1-9][0-9]{0,4})\Z")


def _require(ok: bool) -> None:
    if not ok:
        raise ConfigError("Invalid Cisco IOS XE EoGRE configuration")


@lru_cache(maxsize=1)
def _schema() -> DataModel:
    folder = Path(__file__).with_name("yang")
    return DataModel.from_file(str(folder / "iosxe-eogre-library.json"), [str(folder)])


def _unicast(value: str):
    try:
        address = ip_address(value)
    except ValueError:
        raise ConfigError("Invalid EoGRE transport source address") from None
    _require(
        not (
            address.is_unspecified
            or address.is_multicast
            or address.is_loopback
            or address.is_link_local
        )
    )
    if address.version == 4:
        _require(not address.is_reserved and address.packed[0] != 0)
    else:
        _require(not address.scope_id and address.ipv4_mapped is None)

    return address


def validate(candidate: object) -> dict:
    """Validate the exact typed shape and EoGRE's cross-field constraints."""
    _require(type(candidate) is dict and set(candidate) == {ROOT})
    try:
        node = _schema().from_raw(deepcopy(candidate))
        node.validate(ctype=ContentType.config)
        checked = node.raw_value()
        _require(json.dumps(checked, sort_keys=True) == json.dumps(candidate, sort_keys=True))
    except (
        YangsonException,
        TypeError,
        AttributeError,
        ValueError,
        KeyError,
        IndexError,
        RecursionError,
    ):
        raise ConfigError("Invalid Cisco IOS XE EoGRE YANG data") from None
    data = checked[ROOT]
    _require(data["profile"] == "iosxe")
    _require(type(data["tunnel-id"]) is int and 1 <= data["tunnel-id"] <= 65535)
    _require(type(data["tunnel-key"]) is int and 1 <= data["tunnel-key"] <= 4294967295)
    _require(type(data["vlan-id"]) is int and 1 <= data["vlan-id"] <= 4094)
    mac = data.get("virtual-mac")
    if mac is not None:
        _require(type(mac) is str and mac == mac.lower() and _MAC.fullmatch(mac) is not None)
        octets = bytes.fromhex(mac.replace(".", ""))
        _require(octets[0] & 1 == 0 and octets[0] & 2 == 2 and any(octets))
    address = data["address"]
    _require(type(address) is dict)
    if set(address) == {"dhcp"}:
        _require(address["dhcp"] is True)
    else:
        _require(set(address) == {"ipv4", "mask"})
        _require(type(address["ipv4"]) is str and type(address["mask"]) is str)
        try:
            interface = ip_interface(f"{address['ipv4']}/{address['mask']}")
        except ValueError:
            raise ConfigError("Invalid EoGRE IPv4 interface address or mask") from None
        _require(interface.version == 4 and str(interface.ip) == address["ipv4"])
        _require(str(interface.netmask) == address["mask"])
        _unicast(address["ipv4"])
        _require(interface.network.prefixlen > 0)
        _require(
            interface.network.prefixlen >= 31
            or interface.ip
            not in (interface.network.network_address, interface.network.broadcast_address)
        )
    source = data["source"]
    _require(type(source) is str and re.fullmatch(r"[A-Za-z0-9:./]+", source) is not None)
    match = _LOOPBACK.fullmatch(source)
    if match:
        _require(0 <= int(match[1]) <= 65535)
    elif not _ETHERNET.fullmatch(source):
        transport_ip = _unicast(source)
        _require(("ipv4" if transport_ip.version == 4 else "ipv6") == data["transport"])
        _require(str(transport_ip) == source and source != address.get("ipv4"))
    return checked


def parse(text: str) -> dict:
    """Parse one explicit, supported EoGRE tunnel and no surrounding config."""
    _require(type(text) is str and text.isascii() and 0 < len(text) <= 65536)
    text = text.replace("\r\n", "\n").removesuffix("\n")
    _require(not re.search(r"[^\x0a\x20-\x7e]", text))
    lines = text.split("\n")
    _require(all(lines))
    header = (
        re.fullmatch(r"interface (?:Tunnel([0-9]{1,5})|tunnel ([0-9]{1,5}))", lines[0])
        if lines
        else None
    )
    _require(header is not None)
    tunnel_digits = header[1] or header[2]
    tid = int(tunnel_digits)
    _require(1 <= tid <= 65535 and str(tid) == tunnel_digits)
    children = lines[1:]
    _require(all(line.startswith(" ") and not line.startswith("  ") for line in children))
    values: dict[str, str] = {}
    for line in children:
        body = line[1:]
        if body.startswith("mac-address "):
            key = "mac"
        elif body.startswith("ip address "):
            key = "address"
        elif body.lower().startswith("tunnel source "):
            key = "source"
        elif body.startswith("tunnel mode "):
            key = "mode"
        elif body.startswith("tunnel key "):
            key = "key"
        elif body.startswith("tunnel vlan "):
            key = "vlan"
        else:
            raise ConfigError("Unsupported Cisco IOS XE EoGRE command")
        _require(key not in values)
        values[key] = body
    prefix = ["mac"] if "mac" in values else []
    orders = (
        prefix + ["address", "source", "mode", "key", "vlan"],
        prefix + ["address", "mode", "source", "key", "vlan"],
    )
    _require(list(values) in orders)
    data: dict = {"profile": "iosxe", "tunnel-id": tid}
    if "mac" in values:
        m = re.fullmatch(r"mac-address ([0-9a-fA-F]{4}(?:\.[0-9a-fA-F]{4}){2})", values["mac"])
        _require(m is not None)
        data["virtual-mac"] = m[1].lower()
    a = re.fullmatch(r"ip address (dhcp|([^ ]+) ([^ ]+))", values["address"])
    _require(a is not None)
    data["address"] = {"dhcp": True} if a[1] == "dhcp" else {"ipv4": a[2], "mask": a[3]}
    sm = re.fullmatch(
        r"(?i)tunnel source ((?:loopback|(?:ten)?gigabitethernet) ?[0-9/]+|[^ ]+)", values["source"]
    )
    _require(sm is not None)
    source = sm[1]
    loopback_match = re.fullmatch(r"(?i)loopback ?(0|[1-9][0-9]{0,4})", source)
    if loopback_match:
        source = "Loopback" + str(int(loopback_match[1]))
    elif m := re.fullmatch(r"(?i)(ten)?gigabitethernet ?([0-9/]+)", source):
        source = ("TenGigabitEthernet" if m[1] else "GigabitEthernet") + m[2]
    elif ":" in source:
        # Compressed IPv6 text and the capital hex used by IOS XE both
        # identify the same numeric address. A zone ID is outside the model.
        source = str(_unicast(source))
    data["source"] = source
    mode = re.fullmatch(r"tunnel mode ethernet gre (ipv4|ipv6)", values["mode"])
    _require(mode is not None)
    data["transport"] = mode[1]
    km = re.fullmatch(r"tunnel key ([0-9]{1,10})", values["key"])
    vm = re.fullmatch(r"tunnel vlan ([0-9]{1,4})", values["vlan"])
    _require(km is not None and vm is not None)
    _require(str(int(km[1])) == km[1] and str(int(vm[1])) == vm[1])
    data["tunnel-key"], data["vlan-id"] = int(km[1]), int(vm[1])
    return validate({ROOT: data})


def render(candidate: object) -> str:
    """Render one validated model in canonical IOS XE command order."""
    data = validate(candidate)[ROOT]
    lines = [f"interface Tunnel{data['tunnel-id']}"]
    if "virtual-mac" in data:
        lines.append(f" mac-address {data['virtual-mac']}")
    addr = data["address"]
    if addr == {"dhcp": True}:
        lines.append(" ip address dhcp")
    else:
        lines.append(f" ip address {addr['ipv4']} {addr['mask']}")
    lines.append(f" tunnel source {data['source']}")
    lines.append(f" tunnel mode ethernet gre {data['transport']}")
    lines.append(f" tunnel key {data['tunnel-key']}")
    lines.append(f" tunnel vlan {data['vlan-id']}")
    return "\n".join(lines) + "\n"


def _source_field(source: str) -> str:
    return (
        "source-interface"
        if _LOOPBACK.fullmatch(source) or _ETHERNET.fullmatch(source)
        else "source-address"
    )


def to_interface(candidate: dict) -> dict:
    """Project the independent tunnel model onto the shared device interface."""
    data = validate(candidate)[ROOT].copy()
    cfg = {"name": f"Tunnel{data.pop('tunnel-id')}"}
    addr = data.pop("address")
    if "dhcp" in addr:
        cfg["address-client"] = {"profile": "iosxe", "ipv4": True}
    else:
        cfg["address"] = [str(ip_interface(f"{addr['ipv4']}/{addr['mask']}"))]
    source = data.pop("source")
    data[_source_field(source)] = source
    cfg["iosxe-eogre"] = data
    return cfg


def from_interface(cfg: dict) -> dict:
    """Recover the single-tunnel model. Reject mixed routed and Ethernet modes."""
    _require(
        set(cfg)
        <= {"name", "description", "mtu", "enabled", "address", "address-client", "iosxe-eogre"}
    )
    match = re.fullmatch(r"Tunnel([1-9][0-9]{0,4})", cfg.get("name", ""))
    _require(match is not None)
    data = cfg["iosxe-eogre"].copy()
    data["tunnel-id"] = int(match[1])
    fields = {"source-interface", "source-address"} & data.keys()
    _require(len(fields) == 1)
    field = fields.pop()
    source = data.pop(field)
    _require(isinstance(source, str) and _source_field(source) == field)
    data["source"] = source
    if "address-client" in cfg:
        _require(
            cfg["address-client"] == {"profile": "iosxe", "ipv4": True} and "address" not in cfg
        )
        data["address"] = {"dhcp": True}
    else:
        _require(len(cfg.get("address", [])) == 1)
        try:
            addr = ip_interface(cfg["address"][0])
        except ValueError:
            raise ConfigError("Invalid EoGRE client address") from None
        _require(addr.version == 4 and str(addr) == cfg["address"][0])
        data["address"] = {"ipv4": str(addr.ip), "mask": str(addr.netmask)}
    return validate({ROOT: data})


def device_blocks(statements):
    """Reserve complete Ethernet tunnels before routed GRE consumes their sources."""
    from .ospfv3 import interface_name

    headers = {
        s.parents[0]
        for s in statements
        if len(s.parents) == 1
        and s.command.startswith("tunnel mode ethernet gre ")
        and s.parents[0].startswith("interface ")
    }
    if not headers:
        return {}

    def name(header):
        return interface_name("iosxe", header.removeprefix("interface "))

    names = {name(header).casefold() for header in headers}
    declared = [
        s.command
        for s in statements
        if not s.parents
        and s.command.startswith("interface ")
        and name(s.command).casefold() in names
    ]
    _require(len(declared) == len(names) and set(declared) == headers)
    groups = {header: {} for header in headers}
    for stmt in statements:
        if not stmt.parents or stmt.parents[0] not in groups:
            continue
        _require(len(stmt.parents) == 1)
        line = stmt.command
        if is_common(line):
            continue
        # Command order in saved IOS XE configurations can differ from entered order.
        prefixes = (
            "mac-address ",
            "ip address ",
            "tunnel source ",
            "tunnel mode ",
            "tunnel key ",
            "tunnel vlan ",
        )
        fields = groups[stmt.parents[0]]
        position = next(
            (i for i, prefix in enumerate(prefixes) if line.lower().startswith(prefix)), None
        )
        _require(position is not None and position not in fields)
        fields[position] = line
    return {
        header: to_interface(
            parse(
                "interface "
                + name(header)
                + "\n"
                + "".join(" " + fields[i] + "\n" for i in sorted(fields))
            )
        )
        for header, fields in groups.items()
    }


def is_common(command):
    return command in {"shutdown", "no shutdown"} or command.startswith(("description ", "mtu "))


def source_index(ports):
    """Index local address owners once for all tunnels on this device."""
    names, addresses = {}, {}
    for port in ports:
        if "iosxe-eogre" in port or "ip-tunnel" in port:
            continue
        names.setdefault(port["name"].casefold(), []).append(port)
        for address in {str(ip_interface(raw).ip) for raw in port.get("address", ())}:
            addresses.setdefault(address, []).append(port)
    return names, addresses


def source_ports(settings, index):
    names, addresses = index
    if source := settings.get("source-interface"):
        return names.get(source.casefold(), ())
    return addresses.get(settings["source-address"], ())


def source_addresses(settings, index):
    """Return possible outer source addresses for one unambiguous interface."""
    if source := settings.get("source-address"):
        return {source}
    matches = source_ports(settings, index)
    if len(matches) != 1:
        return set()
    return {
        str(addr.ip)
        for raw in matches[0].get("address", ())
        if "ipv" + str((addr := ip_interface(raw)).version) == settings["transport"]
    }


def source_findings(settings, index):
    """Resolve the outer source independently from the address on the tunnel."""
    matches = source_ports(settings, index)
    if not matches:
        return {"iosxe-eogre-source-missing"}
    if len(matches) != 1:
        return {"iosxe-eogre-source-ambiguous"}
    port = matches[0]
    issues = set()
    if port.get("enabled") is False:
        issues.add("iosxe-eogre-source-shutdown")
    if port.get("routed") is False or "vrf" in port:
        issues.add("iosxe-eogre-source-scope-review-required")
    if not any(
        "ipv" + str(ip_interface(raw).version) == settings["transport"]
        for raw in port.get("address", ())
    ):
        issues.add("iosxe-eogre-source-address-family-unconfirmed")
    return issues
