"""SONiC VRRP adaptation CONFIG_DB rows, separate from interface declarations."""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError
from .sonic import interface_table

NUMBERS = {"priority": "priority", "adv_interval": "advertisement-seconds", "version": "version"}
TABLES = {"VRRP": "ipv4", "VRRP6": "ipv6"}


def _number(value):
    if not isinstance(value, str) or not re.fullmatch(r"[1-9][0-9]{0,2}", value):
        raise ConfigError("Expected a canonical SONiC VRRP number")
    return int(value)


def parse_row(table, key, fields):
    name, sep, group = key.partition("|")
    if not sep or fields.get("vrid") != group:
        raise ConfigError("Missing or conflicting VRRP identifier")
    if set(fields) - {"vrid", "vip", "pre_empt", *NUMBERS} or not isinstance(
        fields.get("vip"), str
    ):
        raise ConfigError("Unknown VRRP field or missing address list")
    row = {
        "interface": name,
        "vrid": _number(group),
        "family": TABLES[table],
        "virtual-address": fields["vip"].split(","),
    }
    for source, target in NUMBERS.items():
        if source in fields:
            row[target] = _number(fields[source])
    if "pre_empt" in fields:
        flag = fields["pre_empt"]
        if flag not in ("true", "false", "True", "False"):
            raise ConfigError("Invalid VRRP preemption spelling")
        row["preempt"] = flag.lower() == "true"
        if flag[0].isupper():
            row["preempt-format"] = "title-case"
    validate([row])
    return row


def validate(rows):
    for row in rows:
        if interface_table(row["interface"]) not in {
            "INTERFACE",
            "VLAN_INTERFACE",
            "PORTCHANNEL_INTERFACE",
        }:
            raise ConfigError("Expected a SONiC VRRP parent interface")
        version = 4 if row["family"] == "ipv4" else 6
        if version == 6 and "version" in row:
            raise ConfigError("VRRP6 has no version selector")
        if "preempt-format" in row and "preempt" not in row:
            raise ConfigError("Preemption spelling needs an explicit value")
        if row.get("version", 3) == 3 and row.get("advertisement-seconds", 1) > 40:
            raise ConfigError("Interval exceeds the VRRPv3 12-bit centisecond field")
        seen = set()
        for text in row["virtual-address"]:
            try:
                addr = ipaddress.ip_interface(text)
            except ValueError as exc:
                raise ConfigError("Invalid VRRP virtual address") from exc
            if (
                text not in {str(addr.ip), str(addr)}
                or addr.version != version
                or addr.ip.is_multicast
                or addr.ip.is_unspecified
                or addr.ip.is_loopback
                or addr.ip in seen
            ):
                raise ConfigError(
                    "Expected distinct canonical VRRP unicast addresses of the selected family"
                )
            if version == 4 and (
                int(addr.ip) == 0xFFFFFFFF
                or (
                    addr.network.prefixlen < 31
                    and addr.ip in {addr.network.network_address, addr.network.broadcast_address}
                )
            ):
                raise ConfigError("Expected a unicast IPv4 host")
            seen.add(addr.ip)


def render(rows):
    result = {}
    for row in rows:
        table = "VRRP" if row["family"] == "ipv4" else "VRRP6"
        group = str(row["vrid"])
        fields = {"vrid": group, "vip": ",".join(row["virtual-address"])}
        fields.update(
            {source: str(row[target]) for source, target in NUMBERS.items() if target in row}
        )
        if "preempt" in row:
            flag = str(row["preempt"])
            fields["pre_empt"] = flag if "preempt-format" in row else flag.lower()
        result.setdefault(table, {})[row["interface"] + "|" + group] = fields
    return result
