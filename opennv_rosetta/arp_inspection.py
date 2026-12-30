"""Typed static-host ARP ACLs for selected Catalyst IOS families."""

from __future__ import annotations

import re

from .model import ConfigError
from .source_binding import host_ipv4, host_mac

PROFILES = {"ios", "iosxe"}
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,31}")


def _fail(message="Unsupported ARP inspection configuration"):
    raise ConfigError(message)


def _vlan_list(values):
    # Import locally to keep this adapter independent of l2_protection's imports.
    from .l2_protection import format_vlans

    if not isinstance(values, list) or not values:
        _fail("ARP inspection filter requires VLANs")
    if any(type(value) is not int or not 1 <= value <= 4094 for value in values):
        _fail("Invalid ARP inspection VLAN")
    if values != sorted(set(values)):
        _fail("ARP inspection VLANs must be sorted and unique")
    return format_vlans(values)


def validate(data):
    if not isinstance(data, dict) or set(data) != {"profile", "arp-acl", "filter"}:
        _fail("Expected an ARP inspection object")
    profile = data["profile"]
    if not isinstance(profile, str) or profile not in PROFILES:
        _fail("Unsupported ARP inspection profile")
    acls, filters = data["arp-acl"], data["filter"]
    if not isinstance(acls, list) or not isinstance(filters, list) or not acls or not filters:
        _fail("ARP inspection requires ACLs and filters")
    names = {}
    for acl in acls:
        if not isinstance(acl, dict) or set(acl) != {"name", "permit"}:
            _fail("Invalid ARP ACL row")
        name = acl["name"]
        if not isinstance(name, str) or not _NAME.fullmatch(name) or name.casefold() in names:
            _fail("Invalid or duplicate ARP ACL name")
        names[name.casefold()] = name
        permits = acl["permit"]
        if not isinstance(permits, list) or not permits:
            _fail("ARP ACL requires at least one permit")
        entries = set()
        for permit in permits:
            if not isinstance(permit, dict) or set(permit) != {"ipv4", "mac"}:
                _fail("Invalid ARP ACL permit")
            ip, mac = host_ipv4(permit["ipv4"]), host_mac(permit["mac"])
            if ip != permit["ipv4"] or mac != permit["mac"]:
                _fail("ARP ACL addresses must be canonical")
            pair = (ip, mac)
            if pair in entries:
                _fail("Duplicate ARP ACL permit")
            entries.add(pair)
    all_vlans = set()
    filtered_names = set()
    for row in filters:
        if not isinstance(row, dict) or set(row) not in (
            {"name", "vlan"},
            {"name", "vlan", "static"},
        ):
            _fail("Invalid ARP inspection filter")
        if "static" in row and row["static"] is not True:
            _fail("Only explicit static ARP ACL filters are modeled")
        name = row["name"]
        if not isinstance(name, str) or names.get(name.casefold()) != name:
            _fail("ARP inspection filter references an unknown ACL")
        if name.casefold() in filtered_names:
            _fail("Duplicate ARP ACL filter")
        filtered_names.add(name.casefold())
        _vlan_list(row["vlan"])
        overlap = all_vlans.intersection(row["vlan"])
        if overlap:
            _fail("Overlapping ARP inspection filters")
        all_vlans.update(row["vlan"])
    return data


def static_vlans(data):
    validate(data)
    return {vlan for row in data["filter"] if row.get("static") is True for vlan in row["vlan"]}


class Projection:
    def __init__(self, profile):
        if profile not in PROFILES:
            _fail("Unsupported ARP inspection profile")
        self.profile = profile
        self.acls = {}
        self.filters = []

    def cli(self, statement):
        command = statement.command
        if not statement.parents:
            acl = re.fullmatch(r"arp access-list (\S+)", command)
            if acl:
                name = acl[1]
                if not _NAME.fullmatch(name):
                    _fail("Invalid ARP ACL name")
                key = name.casefold()
                if key in self.acls:
                    _fail("Duplicate ARP ACL")
                self.acls[key] = {"name": name, "permit": []}
                return True
            match = re.fullmatch(r"ip arp inspection filter (\S+) vlan (.+?)( static)?", command)
            if match:
                from .l2_protection import parse_vlans

                name = match[1]
                if not _NAME.fullmatch(name):
                    _fail("Invalid ARP ACL name")
                values = list(parse_vlans(match[2]))
                if any(row["name"].casefold() == name.casefold() for row in self.filters):
                    _fail("Duplicate ARP ACL filter")
                if any(set(values).intersection(row["vlan"]) for row in self.filters):
                    _fail("Overlapping ARP inspection filters")
                row = {"name": name, "vlan": values}
                if match[3]:
                    row["static"] = True
                self.filters.append(row)
                return True
            return False
        if len(statement.parents) == 1 and (
            parent := re.fullmatch(r"arp access-list (\S+)", statement.parents[0])
        ):
            key = parent[1].casefold()
            if key not in self.acls:
                _fail("ARP ACL child without its definition")
            permit = re.fullmatch(r"permit ip host (\S+) mac host (\S+)", command)
            if permit:
                row = {"ipv4": host_ipv4(permit[1]), "mac": host_mac(permit[2])}
                if row in self.acls[key]["permit"]:
                    _fail("Duplicate ARP ACL permit")
                self.acls[key]["permit"].append(row)
                return True
            if command.startswith(("permit ", "deny ")):
                _fail("Only exact host-to-host ARP permits are modeled")
        return False

    def data(self):
        if not self.acls and not self.filters:
            return {}
        data = {
            "profile": self.profile,
            "arp-acl": list(self.acls.values()),
            "filter": self.filters,
        }
        validate(data)
        return data


def render(data):
    validate(data)
    lines = []
    for acl in data["arp-acl"]:
        lines.append(f"arp access-list {acl['name']}")
        for permit in acl["permit"]:
            lines.append(f" permit ip host {permit['ipv4']} mac host {permit['mac']}")
    for row in data["filter"]:
        from .l2_protection import format_vlans

        suffix = " static" if row.get("static") is True else ""
        lines.append(
            f"ip arp inspection filter {row['name']} vlan {format_vlans(row['vlan'])}{suffix}"
        )
    return lines
