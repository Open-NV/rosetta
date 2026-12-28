"""Cisco IOS XE autonomous OTV overlay configuration projection.

This intentionally models only the IOS XE OTV command family. OTV support is
hardware and release dependent; it is not a classic IOS, IOSv, or SD-WAN model.
"""

from __future__ import annotations

import ipaddress
import re

from .ethernet_services import ENCAP, HEADER
from .model import ConfigError

PROFILES = {"iosxe"}
_SITE_ID = re.compile(r"(?:0000(?:\.[0-9A-Fa-f]{4}){2}|0[xX][0-9A-Fa-f]{1,8})")
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,19}")
_IFACE = re.compile(
    r"(?i:(?:GigabitEthernet|TenGigabitEthernet|FastEthernet|TwentyFiveGigE|"
    r"FortyGigabitEthernet|HundredGigE|Port-channel)) ?[0-9]+(?:/[0-9]+){0,3}(?:\.[0-9]+)?"
)


def _fail(message="Unsupported or malformed IOS XE OTV configuration"):
    raise ConfigError(message)


def _iface(value):
    if not isinstance(value, str) or not _IFACE.fullmatch(value):
        _fail("OTV join-interface must be a supported physical, subinterface, or port-channel")
    # Keep the caller's valid native spelling; IOS accepts both compact and spaced forms.
    return value


def _overlay_id(value):
    if type(value) is not int or not 0 <= value <= 512:
        _fail("OTV overlay ID must be from 0 through 512")


def _server_address(value):
    if not isinstance(value, str):
        _fail("Expected a unicast IPv4 server address")
    try:
        addr = ipaddress.IPv4Address(value)
    except ipaddress.AddressValueError:
        _fail("Expected a unicast IPv4 server address")
    if (
        str(addr) != value
        or addr.is_multicast
        or addr.is_loopback
        or addr.is_link_local
        or addr.is_reserved
        or addr in ipaddress.IPv4Network("0.0.0.0/8")
    ):
        _fail("Expected a routable unicast IPv4 server address")


def _multicast(value):
    if not isinstance(value, str):
        _fail("OTV multicast address must be IPv4")
    try:
        address = ipaddress.IPv4Address(value)
    except ipaddress.AddressValueError:
        _fail("OTV multicast address must be IPv4")
    if str(address) != value or not address.is_multicast:
        _fail("OTV group must be a canonical IPv4 multicast address")
    return address


def _data_prefix(value):
    if not isinstance(value, str):
        _fail("OTV data-group must be an IPv4 prefix")
    try:
        network = ipaddress.IPv4Network(value, strict=True)
    except ValueError:
        _fail("OTV data-group must be a canonical IPv4 network")
    if str(network) != value or not network.subnet_of(ipaddress.IPv4Network("232.0.0.0/8")):
        _fail("OTV data-group prefix must be inside 232.0.0.0/8")
    return network


def validate(data):
    if not isinstance(data, dict) or data.get("profile") != "iosxe":
        _fail("OTV is available here only as the autonomous IOS XE profile")
    allowed = {"profile", "site-identifier", "site-bridge-domain", "overlay-interface"}
    if set(data) - allowed or len(data) == 1:
        _fail("Unsupported OTV data")
    if "site-identifier" in data and (
        not isinstance(data["site-identifier"], str)
        or not _SITE_ID.fullmatch(data["site-identifier"])
        or not int(data["site-identifier"].replace(".", ""), 16)
    ):
        _fail("OTV site identifier must be a nonzero 32-bit dotted or hexadecimal identifier")
    if "site-bridge-domain" in data and (
        type(data["site-bridge-domain"]) is not int or not 1 <= data["site-bridge-domain"] <= 4096
    ):
        _fail("OTV site bridge-domain is out of range")
    rows = data.get("overlay-interface", [])
    if not isinstance(rows, list) or ("overlay-interface" in data and not rows):
        _fail("Invalid OTV overlay list")
    ids, names, controls, all_data = set(), set(), set(), set()
    for row in rows:
        keys = {
            "id",
            "vpn-name",
            "description",
            "control-group",
            "data-group",
            "adjacency-server",
            "use-adjacency-server",
            "join-interface",
            "enabled",
            "no-ip-address",
            "overlay-service-instance",
            "isis-timers",
        }
        if not isinstance(row, dict) or set(row) - keys or "id" not in row:
            _fail("Incomplete OTV overlay")
        unicast = bool({"adjacency-server", "use-adjacency-server"} & row.keys())
        multicast = bool({"control-group", "data-group"} & row.keys())
        if unicast and multicast:
            _fail("Unicast and multicast OTV transport cannot share one overlay")
        if unicast or multicast:
            _iface(row.get("join-interface"))
        elif (
            "overlay-service-instance" not in row
            or {"join-interface", "vpn-name", "isis-timers"} & row.keys()
        ):
            _fail("Incomplete OTV control plane")
        if multicast and not {"control-group", "data-group"} <= row.keys():
            _fail("Incomplete OTV multicast groups")
        if "adjacency-server" in row and row["adjacency-server"] is not True:
            _fail("Only explicit unicast server configuration is represented")
        if "use-adjacency-server" in row:
            servers = row["use-adjacency-server"]
            if not isinstance(servers, list) or not 1 <= len(servers) <= 2:
                _fail("OTV requires a primary and optionally a secondary server")
            for server in servers:
                _server_address(server)
            if len(set(servers)) != len(servers):
                _fail("OTV server addresses must be distinct")
        _overlay_id(row["id"])
        if row["id"] in ids:
            _fail("Duplicate OTV overlay ID")
        ids.add(row["id"])
        if "vpn-name" in row:
            name = row["vpn-name"]
            if not isinstance(name, str) or not _NAME.fullmatch(name) or name in names:
                _fail("Invalid or duplicate OTV VPN name")
            names.add(name)
        if "description" in row and (
            not isinstance(row["description"], str)
            or not row["description"]
            or not row["description"].isprintable()
            or row["description"].strip() != row["description"]
            or len(row["description"]) > 200
        ):
            _fail("OTV description must contain 1 through 200 characters")
        if "overlay-service-instance" in row:
            _validate_services(row["overlay-service-instance"])
        if "no-ip-address" in row and row["no-ip-address"] is not True:
            _fail("Expected explicit no ip address")
        if "enabled" in row and type(row["enabled"]) is not bool:
            _fail("OTV enabled must be boolean")
        if multicast:
            control = _multicast(row["control-group"])
            if control in ipaddress.IPv4Network("232.0.0.0/8") or control in ipaddress.IPv4Network(
                "224.0.0.0/24"
            ):
                _fail("OTV control group requires a routable ASM address")
            if control in controls:
                _fail("OTV control-group must be unique per overlay")
            controls.add(control)
            prefixes = row["data-group"]
            if not isinstance(prefixes, list) or not 1 <= len(prefixes) <= 8:
                _fail("OTV requires one through eight data-group ranges")
            for value in prefixes:
                network = _data_prefix(value)
                if any(network.overlaps(other) for other in all_data):
                    _fail("Duplicate OTV data-group range")
                all_data.add(network)
        timers = row.get("isis-timers", {})
        if not isinstance(timers, dict) or set(timers) - {
            "csnp-interval",
            "hello-interval",
            "hello-multiplier",
            "lsp-interval",
            "hello-padding",
            "priority",
        }:
            _fail("Unsupported OTV IS-IS timer data")
        for key in ("csnp-interval", "hello-multiplier", "lsp-interval"):
            if key in timers and (type(timers[key]) is not int or not 1 <= timers[key] <= 65535):
                _fail("OTV IS-IS timer value must be from 1 through 65535")
        if (
            "hello-interval" in timers
            and timers["hello-interval"] != "minimal"
            and (
                type(timers["hello-interval"]) is not int
                or not 1 <= timers["hello-interval"] <= 65535
            )
        ):
            _fail("OTV IS-IS hello interval must be minimal or from 1 through 65535")
        if "isis-timers" in row and not timers:
            _fail("Empty OTV timer container")
        if "priority" in timers and (
            type(timers["priority"]) is not int or not 0 <= timers["priority"] <= 127
        ):
            _fail("OTV election priority outside modeled range")
        if "hello-padding" in timers and timers["hello-padding"] is not False:
            _fail("Only the documented no-hello-padding form is represented")


def _validate_services(services):
    if not isinstance(services, list) or not services:
        _fail("An OTV service instance is required")
    ids, tags = set(), set()
    for item in services:
        if not isinstance(item, dict) or item.keys() != {"id", "vlan", "bridge-domain"}:
            _fail("Incomplete OTV Ethernet service")
        for key, limit in (("id", 8000), ("vlan", 4094), ("bridge-domain", 4094)):
            if type(item[key]) is not int or not 1 <= item[key] <= limit:
                _fail("Invalid OTV Ethernet service identifier")
        if item["id"] in ids or item["vlan"] in tags:
            _fail("Ambiguous OTV service or tag")
        ids.add(item["id"])
        tags.add(item["vlan"])


class Projection:
    def __init__(self, profile):
        if profile not in PROFILES:
            _fail("OTV projection requires autonomous IOS XE")
        self.profile = profile
        self.row = {"profile": profile}
        self._overlays = {}

    def consume(self, stmt):
        cmd, parents = stmt.command, stmt.parents
        if not parents and (
            header := re.fullmatch(r"(?i:interface overlay) ?(0|[1-9][0-9]{0,2})", cmd)
        ):
            oid = int(header[1])
            if not 0 <= oid <= 512:
                _fail("OTV overlay ID must be from 0 through 512")
            if oid in self._overlays:
                _fail("Duplicate OTV overlay interface")
            self._overlays[oid] = {"id": oid}
            return True
        if not parents:
            if m := re.fullmatch(r"otv site-identifier (\S+)", cmd):
                if "site-identifier" in self.row:
                    _fail("Duplicate OTV site identifier")
                self.row["site-identifier"] = m[1]
                return True
            if m := re.fullmatch(r"otv site bridge-domain ([1-9][0-9]{0,7})", cmd):
                if "site-bridge-domain" in self.row:
                    _fail("Duplicate OTV site bridge-domain")
                self.row["site-bridge-domain"] = int(m[1])
                return True
        if parents and (
            m := re.fullmatch(r"(?i:interface overlay) ?(0|[1-9][0-9]{0,2})", parents[0])
        ):
            oid = int(m[1])
            if not 0 <= oid <= 512:
                _fail("OTV overlay ID must be from 0 through 512")
            row = self._overlays.get(oid)
            if row is None:
                _fail("Missing overlay parent")
            if len(parents) == 2 and (instance := HEADER.fullmatch(parents[1])):
                services = row.get("overlay-service-instance", [])
                if not services or services[-1]["id"] != int(instance[1]):
                    _fail("Wrong OTV service parent")
                if match := ENCAP.fullmatch(cmd):
                    if match[2]:
                        _fail("Stacked tags are outside the OTV service profile")
                    key = "vlan"
                elif match := re.fullmatch(r"bridge-domain ([1-9][0-9]{0,3})", cmd):
                    key = "bridge-domain"
                else:
                    _fail("Unsupported Ethernet service field")
                if key in services[-1]:
                    _fail("Duplicate Ethernet service field")
                services[-1][key] = int(match[1])
                return True
            if len(parents) > 1:
                _fail("Unexpected nested OTV interface context")
            if service := HEADER.fullmatch(cmd):
                row.setdefault("overlay-service-instance", []).append({"id": int(service[1])})
                return True
            if cmd in ("shutdown", "no shutdown", "no ip address"):
                key = "no-ip-address" if cmd == "no ip address" else "enabled"
                if key in row:
                    _fail("Duplicate OTV interface setting")
                row[key] = cmd != "shutdown"
                return True
            if cmd == "otv adjacency-server unicast-only":
                if "adjacency-server" in row:
                    _fail("Duplicate OTV server role")
                row["adjacency-server"] = True
                return True
            if found := re.fullmatch(r"otv use-adjacency-server (\S+(?: \S+)?) unicast-only", cmd):
                if "use-adjacency-server" in row:
                    _fail("Duplicate OTV adjacency-server list")
                row["use-adjacency-server"] = found[1].split()
                return True
            matchers = (
                (r"otv vpn-name (\S+)", "vpn-name"),
                (r"description (.+)", "description"),
                (r"otv control-group (\S+)", "control-group"),
                (r"otv join-interface (.+)", "join-interface"),
            )
            for pattern, key in matchers:
                found = re.fullmatch(pattern, cmd)
                if found:
                    if key in row:
                        _fail("Duplicate OTV overlay command: " + key)
                    row[key] = found[1]
                    return True
            if found := re.fullmatch(r"otv data-group (\S+)", cmd):
                row.setdefault("data-group", []).append(found[1])
                return True
            timer_patterns = (
                (r"otv isis priority (0|[1-9][0-9]{0,2})", "priority"),
                (r"otv isis csnp-interval ([1-9][0-9]{0,4})", "csnp-interval"),
                (r"otv isis hello-interval (minimal|[1-9][0-9]{0,4})", "hello-interval"),
                (r"otv isis hello-multiplier ([1-9][0-9]{0,4})", "hello-multiplier"),
                (r"otv isis lsp-interval ([1-9][0-9]{0,4})", "lsp-interval"),
            )
            for pattern, key in timer_patterns:
                found = re.fullmatch(pattern, cmd)
                if found:
                    timers = row.setdefault("isis-timers", {})
                    if key in timers:
                        _fail("Duplicate OTV IS-IS timer: " + key)
                    timers[key] = (
                        found[1]
                        if key == "hello-interval" and found[1] == "minimal"
                        else int(found[1])
                    )
                    return True
            if cmd == "no otv isis hello padding":
                timers = row.setdefault("isis-timers", {})
                if "hello-padding" in timers:
                    _fail("Duplicate OTV hello padding command")
                timers["hello-padding"] = False
                return True
            _fail("Unsupported OTV overlay command")
        return False

    def data(self):
        if not self._overlays and len(self.row) == 1:
            return None
        if self._overlays:
            self.row["overlay-interface"] = list(self._overlays.values())
        validate(self.row)
        return self.row


def render_definitions(profile, data):
    validate(data)
    if profile != data["profile"]:
        _fail("OTV configuration cannot change profiles")
    lines = []
    if "site-bridge-domain" in data:
        lines.append(f"otv site bridge-domain {data['site-bridge-domain']}")
    if "site-identifier" in data:
        lines.append("otv site-identifier " + data["site-identifier"])
    return "".join(line + "\n" for line in lines)


def interface_commands(profile, data):
    validate(data)
    if profile != data["profile"]:
        _fail("OTV configuration cannot change profiles")
    result = {}
    for row in data.get("overlay-interface", []):
        lines = []
        if row.get("no-ip-address"):
            lines.append("no ip address")
        if "enabled" in row:
            lines.append("no shutdown" if row["enabled"] else "shutdown")
        if "vpn-name" in row:
            lines.append("otv vpn-name " + row["vpn-name"])
        if "description" in row:
            lines.append("description " + row["description"])
        if "control-group" in row:
            lines.append("otv control-group " + row["control-group"])
            lines.extend("otv data-group " + prefix for prefix in row["data-group"])
        if "join-interface" in row:
            lines.append("otv join-interface " + row["join-interface"])
        if "use-adjacency-server" in row:
            lines.append(
                "otv use-adjacency-server "
                + " ".join(row["use-adjacency-server"])
                + " unicast-only"
            )
        if row.get("adjacency-server"):
            lines.append("otv adjacency-server unicast-only")
        timers = row.get("isis-timers", {})
        for key, command in (
            ("priority", "priority"),
            ("csnp-interval", "csnp-interval"),
            ("hello-interval", "hello-interval"),
            ("hello-multiplier", "hello-multiplier"),
            ("lsp-interval", "lsp-interval"),
        ):
            if key in timers:
                lines.append(f"otv isis {command} {timers[key]}")
        if timers.get("hello-padding") is False:
            lines.append("no otv isis hello padding")
        for entry in row.get("overlay-service-instance", []):
            lines.extend(
                [
                    f"service instance {entry['id']} ethernet",
                    f" encapsulation dot1q {entry['vlan']}",
                    f" bridge-domain {entry['bridge-domain']}",
                ]
            )
        result[f"Overlay{row['id']}"] = lines
    return result


def render(profile, data):
    lines = [render_definitions(profile, data)]
    for name, commands in interface_commands(profile, data).items():
        lines.append(f"interface {name}\n")
        lines.extend(" " + command + "\n" for command in commands)
    return "".join(lines)
