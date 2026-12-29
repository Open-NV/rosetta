"""Bounded Cisco Nexus 7000 NX-OS OTV configuration projection."""

from __future__ import annotations

import ipaddress
import re

from .model import ConfigError
from .switching import compact, expand

KEY = "nxos-otv"
PROFILES = {"nxos"}
_OVERLAY = re.compile(r"(?i:interface overlay) (0|[1-9][0-9]{0,4})")
_JOIN = re.compile(
    r"(?i:ethernet ?[1-9][0-9]{0,2}/[1-9][0-9]{0,2}(?:/[1-9][0-9]{0,2})?|port-channel ?[1-9][0-9]{0,3})"
)
_VALID_VLANS = frozenset(range(1, 3968)) | frozenset(range(4048, 4094))


def _fail(message="Unsupported or malformed Nexus 7000 OTV configuration"):
    raise ConfigError(message)


def consume(platform, statement, data):
    """Consume one inspected NX-OS statement into data; return whether recognized."""
    if platform != "nxos":
        return False
    cmd, parents = statement.command, statement.parents
    if not parents:
        m = re.fullmatch(r"otv site-vlan ([1-9][0-9]{0,3})", cmd)
        if m:
            if "site-vlan" in data:
                _fail("Duplicate OTV site VLAN")
            data["site-vlan"] = int(m[1])
            return True
        m = re.fullmatch(
            r"otv site-identifier (0[xX][0-9A-Fa-f]{1,8}|[0-9A-Fa-f]{4}(?:\.[0-9A-Fa-f]{4}){2})",
            cmd,
        )
        if m:
            if "site-identifier" in data:
                _fail("Duplicate OTV site identifier")
            data["site-identifier"] = m[1]
            return True
    if parents and (header := _OVERLAY.fullmatch(parents[0])):
        oid = int(header[1])
        if oid > 65535:
            _fail("OTV overlay ID is outside 0 through 65535")
        row = next((r for r in data.setdefault("overlay-interface", []) if r["id"] == oid), None)
        if row is None:
            _fail("Missing OTV overlay interface header")
        if len(parents) != 1:
            _fail("Unexpected nested OTV context")
        if cmd in ("shutdown", "no shutdown"):
            if "enabled" in row:
                _fail("Duplicate OTV interface state")
            row["enabled"] = cmd == "no shutdown"
            return True
        match = re.fullmatch(r"otv join-interface (.+)", cmd)
        if match:
            value = match[1]
            if not _JOIN.fullmatch(value):
                _fail("OTV join interface must be Ethernet or port-channel")
            if "join-interface" in row:
                _fail("Duplicate OTV join interface")
            row["join-interface"] = value
            return True
        match = re.fullmatch(r"otv control-group (\S+)", cmd)
        if match:
            try:
                group = ipaddress.IPv4Address(match[1])
            except ipaddress.AddressValueError:
                _fail("OTV control group must be IPv4 multicast")
            if (
                str(group) != match[1]
                or not group.is_multicast
                or group in ipaddress.IPv4Network("232.0.0.0/8")
            ):
                _fail("OTV control group must be a canonical ASM multicast address")
            if "control-group" in row:
                _fail("Duplicate OTV control group")
            row["control-group"] = str(group)
            return True
        match = re.fullmatch(r"otv data-group (\S+)", cmd)
        if match:
            try:
                prefix = ipaddress.IPv4Network(match[1], strict=True)
            except ValueError:
                _fail("OTV data group must be an IPv4 prefix")
            if (
                not prefix.subnet_of(ipaddress.IPv4Network("232.0.0.0/8"))
                or str(prefix) != match[1]
            ):
                _fail("OTV data group must be inside 232.0.0.0/8")
            row.setdefault("data-group", []).append(str(prefix))
            return True
        match = re.fullmatch(r"otv extend-vlan (?:(add|remove) )?([0-9,-]+)", cmd)
        if match:
            op, value = match.groups()
            vlans = expand(value)
            if not vlans <= _VALID_VLANS or data.get("site-vlan") in vlans:
                _fail("Invalid OTV VLAN or site VLAN in extension")
            # A delta alone has no known starting membership. Never change
            # it into a replacement list or infer a VLAN from device state.
            if op is None:
                if "extend-vlan" in row:
                    _fail("Duplicate OTV extend-vlan setting")
            else:
                if "extend-vlan" not in row:
                    _fail("OTV VLAN edit requires an explicit base list")
                previous = set(row["extend-vlan"])
                if op == "add":
                    if previous & vlans:
                        _fail("OTV add repeats an extended VLAN")
                    vlans = previous | vlans
                else:
                    if not vlans < previous:
                        _fail("OTV removal must leave a nonempty extension list")
                    vlans = previous - vlans
            row["extend-vlan"] = sorted(vlans)
            return True
        _fail("Unsupported OTV overlay command")
    if not parents and (header := _OVERLAY.fullmatch(cmd)):
        oid = int(header[1])
        if oid > 65535:
            _fail("OTV overlay ID is outside 0 through 65535")
        rows = data.setdefault("overlay-interface", [])
        if any(r["id"] == oid for r in rows):
            _fail("Duplicate OTV overlay interface")
        rows.append({"id": oid})
        return True
    return False


def validate(data):
    if not isinstance(data, dict) or data.get("profile") != "nxos":
        _fail("Expected OTV object")
    allowed = {"profile", "site-vlan", "site-identifier", "overlay-interface"}
    if set(data) - allowed or len(data) < 2:
        _fail("Unsupported OTV data")
    if "site-vlan" in data and (
        type(data["site-vlan"]) is not int
        or not (1 <= data["site-vlan"] <= 3967 or 4048 <= data["site-vlan"] <= 4093)
    ):
        _fail("OTV site VLAN is out of range")
    if "site-identifier" in data and (
        not isinstance(data["site-identifier"], str)
        or not re.fullmatch(
            r"0[xX][0-9A-Fa-f]{1,8}|[0-9A-Fa-f]{4}(?:\.[0-9A-Fa-f]{4}){2}", data["site-identifier"]
        )
        or not 1 <= int(data["site-identifier"].replace(".", ""), 16) <= 0xFFFFFFFF
    ):
        _fail("Invalid OTV site identifier")
    rows = data.get("overlay-interface", [])
    if not isinstance(rows, list) or ("overlay-interface" in data and not rows):
        _fail("Invalid OTV overlay list")
    ids, groups, vlans = set(), set(), set()
    for row in rows:
        if not isinstance(row, dict) or set(row) - {
            "id",
            "join-interface",
            "control-group",
            "data-group",
            "extend-vlan",
            "enabled",
        }:
            _fail("Unsupported OTV overlay data")
        if type(row.get("id")) is not int or not 0 <= row["id"] <= 65535 or row["id"] in ids:
            _fail("Invalid or duplicate OTV overlay ID")
        ids.add(row["id"])
        if not {"join-interface", "control-group"} <= row.keys():
            _fail("OTV overlay requires a join interface and control group")
        if "join-interface" in row and (
            not isinstance(row["join-interface"], str) or not _JOIN.fullmatch(row["join-interface"])
        ):
            _fail("Invalid OTV join interface")
        if "control-group" in row:
            try:
                group = ipaddress.IPv4Address(row["control-group"])
            except (ipaddress.AddressValueError, TypeError):
                _fail("Invalid OTV control group")
            if (
                not group.is_multicast
                or group in ipaddress.IPv4Network("232.0.0.0/8")
                or str(group) != row["control-group"]
                or str(group) in groups
            ):
                _fail("Invalid or duplicate OTV control group")
            groups.add(str(group))
        if "data-group" in row:
            prefixes = row["data-group"]
            if not isinstance(prefixes, list) or not 1 <= len(prefixes) <= 8:
                _fail("OTV supports one through eight data-group prefixes")
            previous = []
            for value in prefixes:
                try:
                    prefix = ipaddress.IPv4Network(value, strict=True)
                except (ValueError, TypeError):
                    _fail("Invalid OTV data-group prefix")
                if str(prefix) != value or not prefix.subnet_of(
                    ipaddress.IPv4Network("232.0.0.0/8")
                ):
                    _fail("OTV data-group must be inside 232.0.0.0/8")
                if any(prefix.overlaps(other) for other in previous):
                    _fail("Overlapping OTV multicast data groups")
                previous.append(prefix)
        if "extend-vlan" in row:
            values = row["extend-vlan"]
            if (
                not isinstance(values, list)
                or not values
                or any(
                    type(v) is not int or not (1 <= v <= 3967 or 4048 <= v <= 4093) for v in values
                )
                or len(values) != len(set(values))
            ):
                _fail("Invalid OTV extended VLAN list")
            if data.get("site-vlan") in values:
                _fail("OTV site VLAN cannot be extended")
            if vlans.intersection(values):
                _fail("VLAN cannot be extended by multiple overlays")
            vlans.update(values)
        if "enabled" in row and type(row["enabled"]) is not bool:
            _fail("OTV enabled must be boolean")
    if rows and "site-identifier" not in data:
        _fail("Nexus 7000 OTV requires a site identifier")


def lines(data):
    validate(data)
    output = []
    if "site-vlan" in data:
        output.append(f"otv site-vlan {data['site-vlan']}")
    if "site-identifier" in data:
        output.append(f"otv site-identifier {data['site-identifier']}")
    for row in data.get("overlay-interface", []):
        output.append(f"interface overlay {row['id']}")
        if "join-interface" in row:
            output.append(" otv join-interface " + row["join-interface"])
        if "control-group" in row:
            output.append(" otv control-group " + row["control-group"])
        for group in row.get("data-group", []):
            output.append(" otv data-group " + group)
        if "extend-vlan" in row:
            output.append(" otv extend-vlan " + compact(row["extend-vlan"]))
        if "enabled" in row:
            output.append(" no shutdown" if row["enabled"] else " shutdown")
    return output


class Projection:
    def __init__(self, platform):
        if platform not in PROFILES:
            _fail("OTV projection requires NX-OS")
        self.platform = platform
        self.row = {"profile": platform}

    def consume(self, statement):
        return consume(self.platform, statement, self.row)

    def data(self):
        if len(self.row) == 1:
            return None
        validate(self.row)
        return self.row


def render(platform, data):
    if platform not in PROFILES:
        _fail("OTV configuration cannot change profiles")
    return "".join(line + "\n" for line in lines(data))
