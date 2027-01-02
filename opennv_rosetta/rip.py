"""Typed, profile-scoped RIP/RIPng configuration projection."""

from __future__ import annotations

import ipaddress
import re
from dataclasses import dataclass, field

from .model import ConfigError, ip, validate_data_interface_name
from .xr_interfaces import normalize_name

PROFILES = {"ios", "iosxe", "iosxe_sdwan", "nxos", "iosxr", "eos", "vyos"}
CLASSIC = {"ios", "iosxe"}
MANAGED = "iosxe_sdwan"
_IDENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,31}")


def _fail(message="Invalid RIP configuration"):
    raise ConfigError(message)


def _ipv4(value, prefix=False):
    if not isinstance(value, str):
        _fail("Invalid RIP IPv4 address")
    try:
        return (
            str(ipaddress.IPv4Network(value, strict=True))
            if prefix
            else str(ipaddress.IPv4Address(value))
        )
    except ValueError:
        _fail("Invalid RIP IPv4 address")


def major_network(ip: ipaddress.IPv4Address) -> str:
    """Return the unmasked class A, B or C selector used by classic IOS RIP."""
    octet = ip.packed[0]
    if octet in {0, 127} or octet >= 224:
        _fail("Expected a unicast RIP network")
    width = 8 if octet < 128 else 16 if octet < 192 else 24
    return str(ipaddress.IPv4Network((ip, width), strict=False).network_address)


def _name(value):
    if not isinstance(value, str) or not _IDENT.fullmatch(value):
        _fail("Invalid RIP process name")
    return value


def _iface(value):
    if not isinstance(value, str):
        _fail("Invalid RIP interface")
    if m := re.fullmatch(r"([A-Za-z][A-Za-z-]*) ([0-9]+(?:/[0-9]+){1,3}(?:\.[0-9]+)?)", value):
        value = m[1] + m[2]
    for prefix, canonical in (
        ("ethernet", "Ethernet"),
        ("gigabitethernet", "GigabitEthernet"),
        ("tengigabitethernet", "TenGigabitEthernet"),
        ("port-channel", "Port-channel"),
        ("loopback", "Loopback"),
        ("vlan", "Vlan"),
    ):
        if value.lower().startswith(prefix) and re.fullmatch(
            re.escape(prefix) + r"[0-9].*", value.lower()
        ):
            value = canonical + value[len(prefix) :]
            break
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9./_-]{0,63}", value):
        _fail("Invalid RIP interface")
    return validate_data_interface_name(value)


_NX_FILTERS = ("route-filter-in", "route-filter-out")
_NX_BINDING = re.compile(r"(ip|ipv6) rip route-filter (prefix-list|route-map) (\S+) (in|out)")
_XR_FILTERS = ("route-policy-in", "route-policy-out")
_XR_POLICY = re.compile(r"route-policy (\S+) (in|out)")


def _xr_policy_commands(scope, indent):
    for direction in ("in", "out"):
        if policy := scope.get("route-policy-" + direction):
            yield f"{indent}route-policy {policy} {direction}"


_EOS_FILTERS = ("distribute-route-map-in", "distribute-route-map-out")
_EOS_ETHER = re.compile(r"Ethernet[1-9][0-9]{0,3}(?:/[1-9][0-9]{0,3}){0,2}")


def _eos_filter_port(name):
    # The local unit number is independent of the dot1q VLAN on the wire.
    parent, dot, unit = name.partition(".")
    return _EOS_ETHER.fullmatch(parent) and (
        not dot or (re.fullmatch(r"[1-9][0-9]{0,4}", unit) and int(unit) <= 65535)
    )


def _filter_scope(scope, syntax, family):
    for key in _XR_FILTERS:
        if key in scope:
            if syntax != "xr" or family != "ipv4":
                _fail("RIP route policies require IOS XR IPv4")
            _name(scope[key])
    for key in _EOS_FILTERS:
        if key not in scope:
            continue
        if syntax != "eos" or family != "ipv4":
            _fail("RIP route-map filtering requires EOS IPv4")
        _name(scope[key])
        if "name" in scope and not _eos_filter_port(scope["name"]):
            _fail("Expected an EOS Ethernet interface for a scoped RIP filter")


def _eos_filter_commands(scope):
    suffix = " " + scope["name"] if "name" in scope else ""
    for direction in ("in", "out"):
        if policy := scope.get("distribute-route-map-" + direction):
            yield f"   distribute-list {direction} route-map {policy}{suffix}"


_TIMERS = ("update", "invalid", "holddown", "flush")
_OFFSETS = ("offset-in", "offset-out")
_AUTH = ("authentication-mode", "authentication-key-chain")


def _number(value, low, high):
    return type(value) is int and low <= value <= high


def _check_offsets(row, syntax):
    for key in _OFFSETS:
        if key not in row:
            continue
        item = row[key]
        if (
            syntax != "classic"
            or not isinstance(item, dict)
            or set(item) != {"access-list", "metric"}
            or not _number(item["metric"], 0, 16)
        ):
            _fail("Invalid RIP offset")
        name = _name(item["access-list"])
        if name[0].isdigit() and (
            not re.fullmatch(r"0|[1-9][0-9]{0,3}", name)
            or not (int(name) <= 99 or 1300 <= int(name) <= 1999)
        ):
            _fail("Expected standard IPv4 ACL for RIP offset")


def _classic_settings(row, syntax):
    _check_offsets(row, syntax)
    if syntax != "classic" and {"basic-timers", "output-delay", "default-originate"} & row.keys():
        _fail("IOS RIP process setting outside classic IPv4 profile")
    if "basic-timers" in row:
        timers = row["basic-timers"]
        if (
            not isinstance(timers, dict)
            or set(timers) != set(_TIMERS)
            or any(not _number(timers[k], 0 if k == "holddown" else 1, 65535) for k in _TIMERS)
        ):
            _fail("Invalid RIP timer tuple")
    if "output-delay" in row and not _number(row["output-delay"], 8, 50):
        _fail("Invalid RIP output delay")
    if "default-originate" in row:
        origin = row["default-originate"]
        if not isinstance(origin, dict) or origin.get("mode") not in (
            "unconditional",
            "on-passive",
            "route-map",
        ):
            _fail("Invalid RIP default origination")
        if origin["mode"] == "route-map":
            if set(origin) != {"mode", "route-map"}:
                _fail("Expected RIP default route map")
            _name(origin["route-map"])
        elif set(origin) != {"mode"}:
            _fail("Unexpected RIP default route map")


def _render_offsets(row, suffix=""):
    for key in _OFFSETS:
        if key in row:
            item = row[key]
            yield f"offset-list {item['access-list']} {key[7:]} {item['metric']}{suffix}"


def _process(rows, ident, family, syntax, vrf="default"):
    for row in rows:
        if (row["id"], row["family"], row["vrf"]) == (ident, family, vrf):
            if row["syntax"] != syntax:
                _fail("Conflicting RIP process syntax")
            return row
    row = {"id": ident, "family": family, "vrf": vrf, "syntax": syntax}
    rows.append(row)
    return row


def _put(row, key, value):
    if key in row and row[key] != value:
        _fail("Conflicting RIP setting")
    row[key] = value


def _network(row, address, cidr=False, strict=True):
    if cidr and not strict:
        try:
            value = str(ipaddress.IPv4Network(address, strict=False))
        except (TypeError, ValueError):
            _fail("Invalid RIP IPv4 address")
    else:
        value = _ipv4(address, prefix=cidr)
    row.setdefault("rip-network", []).append({"address": value})


@dataclass
class Projection:
    """Consume native statements in order and retain protocol/profile boundaries."""

    platform: str
    processes: list[dict] = field(default_factory=list)

    _ripng_vrf_mode: bool | None = field(default=None, init=False)
    _ripng_af: str | None = field(default=None, init=False, repr=False, compare=False)
    _links: dict = field(default_factory=dict, init=False, repr=False, compare=False)

    # NX-OS filter commands name a family and port but omit the process tag.
    # Bind them only once all interface attachments have been read.
    _nx_pending: dict = field(default_factory=dict, init=False, repr=False, compare=False)

    def _attach(self, row, name, **values):
        # One index per process. Keep the ordered model free of parser metadata.
        name = _iface(name)
        key = (row["id"], row["family"], row["vrf"])
        links = row.setdefault("rip-interface", [])
        if key not in self._links:
            self._links[key] = {item["name"]: item for item in links}
        by_name = self._links[key]
        if name not in by_name:
            by_name[name] = {"name": name}
            links.append(by_name[name])
        for leaf, value in values.items():
            if leaf in {"metric-offset", "summary-address"} and leaf in by_name[name]:
                _fail("Duplicate managed RIPng interface control")
            if leaf in (*_EOS_FILTERS, *_XR_FILTERS) and leaf in by_name[name]:
                _fail("Duplicate RIP interface filter")
            _put(by_name[name], leaf, value)

    def __post_init__(self):
        if not isinstance(self.platform, str) or self.platform not in PROFILES:
            _fail("Unsupported RIP platform")

    def _get(self, ident, family, vrf="default", syntax=None):
        for row in self.processes:
            if (row["id"], row["family"], row["vrf"]) == (ident, family, vrf):
                if syntax and row["syntax"] != syntax:
                    _fail("Conflicting RIP syntax")
                return row
        return _process(self.processes, ident, family, syntax or self._default_syntax(family), vrf)

    def _default_syntax(self, family):
        return {
            "ios": "classic",
            "iosxe": "classic",
            MANAGED: "managed",
            "nxos": "nxos",
            "iosxr": "xr",
            "eos": "eos",
            "vyos": "set",
        }[self.platform]

    def consume(self, stmt):
        if self.platform == "vyos":
            return self._vyos(stmt)
        head, *tail = (*stmt.parents, stmt.command)
        previous_af, self._ripng_af = self._ripng_af, None
        if head == previous_af and tail == ["exit-address-family"]:
            return True

        if (
            self.platform == MANAGED
            and not tail
            and head in {"ipv6 rip vrf-mode enable", "no ipv6 rip vrf-mode enable"}
        ):
            if self._ripng_vrf_mode is not None:
                _fail("Duplicate RIPng VRF mode")
            self._ripng_vrf_mode = not head.startswith("no ")
            return True

        # Protocol attachments beneath the main parser's interface header.
        if self.platform in CLASSIC | {MANAGED} and head.startswith("interface "):
            name = head[len("interface ") :]
            if (
                self.platform in CLASSIC
                and len(tail) == 1
                and (m := re.fullmatch(r"ip rip authentication (mode|key-chain) (\S+)", tail[0]))
            ):
                self._attach(self._get("default", "ipv4"), name, **{"authentication-" + m[1]: m[2]})
                return True
            if len(tail) == 1 and (
                m := re.fullmatch(r"ip rip (send|receive) version (1 2|[12])", tail[0])
            ):
                row = self._get(
                    "default", "ipv4", syntax="classic" if self.platform in CLASSIC else "managed"
                )
                self._attach(row, name, **{m[1] + "-version": m[2]})
                return True
            if (
                self.platform == MANAGED
                and len(tail) == 1
                and (
                    m := re.fullmatch(
                        r"ipv6 rip sdwan (metric-offset|summary-address) (\S+)", tail[0]
                    )
                )
            ):
                key, value = m.groups()
                if key == "metric-offset":
                    if not re.fullmatch(r"[1-9][0-9]?", value):
                        _fail("Invalid managed RIPng metric offset")
                    value = int(value)
                else:
                    value = ip(value, "network", 6)
                row = self._get("sdwan", "ipv6", syntax="ripng")
                self._attach(row, name, **{key: value})
                return True
            if len(tail) == 1 and (m := re.fullmatch(r"ipv6 rip (\S+) enable", tail[0])):
                if self.platform not in {"ios", "iosxe", MANAGED}:
                    return False
                row = self._get(_name(m[1]), "ipv6", syntax="ripng")
                self._attach(row, name, enabled=True)
                return True
            return False
        if self.platform == "nxos" and head.startswith("interface ") and len(tail) == 1:
            if m := re.fullmatch(r"(ip|ipv6) router rip (\S+)", tail[0]):
                name = _iface(head[len("interface ") :])
                row = self._get(_name(m[2]), "ipv4" if m[1] == "ip" else "ipv6", syntax="nxos")
                self._attach(row, name, enabled=True)
                return True
            if m := re.fullmatch(r"(no )?(ip|ipv6) rip poison-reverse", tail[0]):
                name = _iface(head[len("interface ") :])
                family = "ipv4" if m[2] == "ip" else "ipv6"
                _put(self._nx_pending.setdefault((family, name), {}), "poison-reverse", not m[1])
                return True
            if tail[0] == "ip rip passive-interface":
                name = _iface(head[len("interface ") :])
                self._nx_pending.setdefault(("ipv4", name), {})["passive"] = True
                return True
            if m := _NX_BINDING.fullmatch(tail[0]):
                name = _iface(head[len("interface ") :])
                family = "ipv4" if m[1] == "ip" else "ipv6"
                options = self._nx_pending.setdefault((family, name), {})
                key = "route-filter-" + m[4]
                if key in options:
                    _fail("Duplicate NX-OS RIP route filter")
                options[key] = {m[2]: _name(m[3])}
                return True
            return False

        # IOS/XE classic RIP and named RIPng router processes.
        if self.platform in CLASSIC | {MANAGED}:
            if head == "router rip":
                if not tail:
                    row = self._get("default", "ipv4")
                    return True
                if tail[0].startswith("address-family "):
                    if self.platform != MANAGED:
                        return False
                    m = re.fullmatch(r"address-family ipv4(?: vrf ([0-9]+))?", tail[0])
                    if not m:
                        return False
                    vrf = m[1] or "default"
                    if vrf != "default" and not re.fullmatch(r"[1-9][0-9]{0,4}", vrf):
                        _fail("Invalid cEdge service VPN")
                    row = self._get("default", "ipv4", vrf, "managed")
                    return True if len(tail) == 1 else self._classic_command(row, tail[1:])
                if self.platform == MANAGED and tail == ["exit-address-family"]:
                    return True
                row = self._get("default", "ipv4")
                return self._classic_command(row, tail)
            if m := re.fullmatch(r"ipv6 router rip (\S+)", head):
                if (
                    self.platform in CLASSIC
                    and len(tail) == 1
                    and (option := re.fullmatch(r"(no )?(split-horizon|poison-reverse)", tail[0]))
                ):
                    row = self._get(_name(m[1]), "ipv6", syntax="ripng")
                    _put(row, option[2], not option[1])
                    return True
                if not tail:
                    self._get(_name(m[1]), "ipv6", syntax="ripng")
                    return True
                if (
                    self.platform == MANAGED
                    and len(tail) == 1
                    and (af := re.fullmatch(r"address-family ipv6 vrf ([1-9][0-9]{0,4})", tail[0]))
                ):
                    row = self._get(_name(m[1]), "ipv6", syntax="ripng")
                    self._ripng_af = head
                    row.setdefault("service-vpn", []).append(int(af[1]))
                    return True
            return False

        if self.platform == "nxos":
            m = re.fullmatch(r"router rip (\S+)", head)
            if not m:
                return False
            ident = _name(m[1])
            if not tail:
                # Process header alone does not select an address family.
                return True
            fam = re.fullmatch(r"address-family ipv(4|6) unicast", tail[0])
            if not fam:
                return False
            family = "ipv" + fam[1]
            row = self._get(ident, family, syntax="nxos")
            if len(tail) == 1:
                return True
            if len(tail) != 2:
                return False
            return self._nxos_command(row, tail[1])

        if self.platform == "iosxr":
            if head == "router rip":
                row = self._get("default", "ipv4", syntax="xr")
                if not tail:
                    return True
                if m := re.fullmatch(r"interface (\S+(?: \S+)?)", tail[0]):
                    name = normalize_name(m[1])
                    if len(tail) == 1:
                        self._attach(row, name, enabled=True)
                        return True
                    return self._xr_interface(row, name, tail[1:])
                if len(tail) == 1 and (m := _XR_POLICY.fullmatch(tail[0])):
                    field = "route-policy-" + m[2]
                    if field in row:
                        _fail("Duplicate global RIP policy")
                    _put(row, field, _name(m[1]))
                    return True
            return False

        if self.platform == "eos":
            if m := re.fullmatch(r"router rip(?: vrf (\S+))?", head):
                if m[1] == "default":
                    _fail("Use the global RIP header for the default VRF")
                row = self._get("default", "ipv4", _name(m[1] or "default"), "eos")
                if not tail:
                    return True
                return self._eos_command(row, tail)
            return False
        return False

    def _classic_command(self, row, tail):
        if len(tail) != 1:
            return False
        cmd = tail[0]
        if self.platform in CLASSIC:
            if m := re.fullmatch(
                r"timers basic ([0-9]{1,5}) ([0-9]{1,5}) ([0-9]{1,5}) ([0-9]{1,5})", cmd
            ):
                _put(row, "basic-timers", dict(zip(_TIMERS, map(int, m.groups()), strict=True)))
                return True
            if m := re.fullmatch(r"output-delay ([0-9]{1,2})", cmd):
                _put(row, "output-delay", int(m[1]))
                return True
            if m := re.fullmatch(
                r"default-information originate(?: (on-passive)| route-map (\S+))?", cmd
            ):
                value = {"mode": m[1] or "unconditional"}
                if m[2]:
                    value = {"mode": "route-map", "route-map": _name(m[2])}
                _put(row, "default-originate", value)
                return True
            if m := re.fullmatch(r"offset-list (\S+) (in|out) ([0-9]{1,2})(?: (.+))?", cmd):
                key = "offset-" + m[2]
                item = {"access-list": _name(m[1]), "metric": int(m[3])}
                if m[4]:
                    self._attach(row, m[4], **{key: item})
                else:
                    _put(row, key, item)
                return True
        if self.platform in CLASSIC and (
            m := re.fullmatch(r"distribute-list prefix (\S+) (in|out) (.+)", cmd)
        ):
            key = "distribute-list-" + m[2]
            self._attach(row, m[3], **{key: _name(m[1])})
            return True
        if m := re.fullmatch(r"version ([12])", cmd):
            _put(row, "version", int(m[1]))
            return True
        if m := re.fullmatch(r"network ([0-9.]+)", cmd):
            _network(row, m[1])
            return True
        if cmd in {"auto-summary", "no auto-summary"}:
            _put(row, "auto-summary", cmd == "auto-summary")
            return True
        if m := re.fullmatch(r"(no )?passive-interface (default|[A-Za-z][A-Za-z0-9./_-]*)", cmd):
            # validate() checks uniqueness in a single pass over each list.
            row.setdefault("rip-passive-interface", []).append(
                {"name": m[2], "passive": not bool(m[1])}
            )
            return True
        return False

    def _nxos_command(self, row, cmd):
        if m := re.fullmatch(r"distance ([1-9][0-9]{0,2})", cmd):
            _put(row, "distance", int(m[1]))
            return True
        if m := re.fullmatch(r"maximum-paths ([1-9][0-9]{0,1})", cmd):
            _put(row, "maximum-paths", int(m[1]))
            return True
        if m := re.fullmatch(r"redistribute (static|direct) route-map (\S+)", cmd):
            _put(row, f"redistribute-{m[1]}-map", _name(m[2]))
            return True
        return False

    def _xr_interface(self, row, name, tail):
        if len(tail) != 1:
            return False
        cmd = tail[0]
        if m := _XR_POLICY.fullmatch(cmd):
            self._attach(row, name, **{"route-policy-" + m[2]: _name(m[1])})
            return True
        if cmd in {"split-horizon disable", "no split-horizon disable"}:
            self._attach(row, name, **{"split-horizon": cmd.startswith("no ")})
            return True
        if cmd in {"poison-reverse", "no poison-reverse"}:
            self._attach(row, name, **{"poison-reverse": not cmd.startswith("no ")})
            return True
        if cmd == "passive-interface":
            self._attach(row, name, passive=True)
            return True
        if m := re.fullmatch(r"(send|receive) version (1|2|1 2)", cmd):
            self._attach(row, name, **{m[1] + "-version": m[2]})
            return True
        return False

    def _eos_command(self, row, tail):
        if len(tail) != 1:
            return False
        cmd = tail[0]
        if m := re.fullmatch(r"redistribute static route-map (\S+)", cmd):
            _put(row, "redistribute-static-map", _name(m[1]))
            return True
        if m := re.fullmatch(r"network ([0-9.]+/\d{1,2})", cmd):
            # EOS documents interface-address prefixes such as 10.168.1.1/24.
            # RIP uses the containing network, so canonicalize host bits here.
            _network(row, m[1], cidr=True, strict=False)
            return True
        if m := re.fullmatch(
            r"distribute-list (in|out) route-map (\S+)(?: (Ethernet[0-9/.]+))?", cmd
        ):
            key = "distribute-route-map-" + m[1]
            policy = _name(m[2])
            if not m[3]:
                if key in row:
                    _fail("Duplicate global EOS RIP filter")
                _put(row, key, policy)
            else:
                if not _eos_filter_port(m[3]):
                    _fail("Invalid EOS Ethernet interface for RIP")
                self._attach(row, m[3], **{key: policy})
            return True
        if cmd in {"shutdown", "no shutdown"}:
            _put(row, "enabled", cmd == "no shutdown")
            return True
        if m := re.fullmatch(r"timers ([0-9]{1,10}) ([0-9]{1,10}) ([0-9]{1,10})", cmd):
            for key, value in zip(
                ("update-interval", "expiration-time", "deletion-time"), map(int, m.groups())
            ):
                if not 5 <= value <= 2147483647:
                    _fail("EOS RIP timer out of range")
                _put(row, key, value)
            return True
        return False

    def _vyos(self, stmt):
        fields = stmt.fields
        if (
            not isinstance(fields, tuple)
            or len(fields) < 3
            or fields[0] != "set"
            or fields[1] != "protocols"
        ):
            return False
        proto = fields[2]
        if proto not in {"rip", "ripng"}:
            return False
        family = "ipv4" if proto == "rip" else "ipv6"
        row = self._get("default", family, syntax="set")
        rest = fields[3:]
        if (
            family == "ipv4"
            and len(rest) == 4
            and rest[:3]
            == (
                "redistribute",
                "static",
                "route-map",
            )
        ):
            _put(row, "redistribute-static-map", _name(rest[3]))
            return True
        if len(rest) == 2 and rest[0] == "network":
            if family == "ipv4":
                _network(row, rest[1], cidr=True)
            else:
                try:
                    value = str(ipaddress.IPv6Network(rest[1], strict=True))
                except ValueError:
                    _fail("Invalid RIPng network")
                row.setdefault("rip-network", []).append({"address": value})
            return True
        if (
            len(rest) == 5
            and rest[0] == "interface"
            and rest[2] in {"send", "receive"}
            and rest[3] == "version"
            and rest[4] in {"1", "2"}
        ):
            self._attach(row, rest[1], **{rest[2] + "-version": rest[4]})
            return True
        if (
            len(rest) == 4
            and rest[0] == "interface"
            and rest[2] == "split-horizon"
            and rest[3] in {"disable", "poison-reverse"}
        ):
            self._attach(row, rest[1], **{"split-horizon-mode": rest[3]})
            return True
        if family == "ipv4" and len(rest) == 2 and rest[0] == "passive-interface":
            name = rest[1] if rest[1] == "default" else _iface(rest[1])
            row.setdefault("rip-passive-interface", []).append({"name": name, "passive": True})
            return True
        if family == "ipv4" and rest[:1] == ("distribute-list",):
            if len(rest) == 4 and rest[1] == "prefix-list" and rest[2] in ("in", "out"):
                _put(row, "distribute-list-" + rest[2], rest[3])
                return True
            if (
                len(rest) == 6
                and rest[1] == "interface"
                and rest[3] == "prefix-list"
                and rest[4] in ("in", "out")
            ):
                self._attach(row, rest[2], **{"distribute-list-" + rest[4]: rest[5]})
                return True
        if (
            len(rest) == 3
            and rest[0] == "timers"
            and (
                rest[1] in {"timeout", "garbage-collection"}
                or (family == "ipv4" and rest[1] == "update")
            )
            and re.fullmatch(r"[0-9]{1,10}", rest[2])
        ):
            _put(row, rest[1], int(rest[2]))
            return True
        if len(rest) == 2 and rest[0] == "interface":
            self._attach(row, rest[1], enabled=True)
            return True
        return False

    def data(self):
        if self._nx_pending:
            attached = {}
            for process in self.processes:
                for link in process.get("rip-interface", []):
                    key = (process["family"], link["name"])
                    if key in attached:
                        _fail("Ambiguous NX-OS RIP interface process")
                    attached[key] = link
            for key, options in self._nx_pending.items():
                if key not in attached:
                    _fail("NX-OS RIP settings require an attachment in the same family")
                attached[key].update(options)
        if not self.processes and self._ripng_vrf_mode is None:
            return None
        result = {"profile": self.platform}
        if self._ripng_vrf_mode is not None:
            result["ripng-vrf-mode"] = self._ripng_vrf_mode
        if self.processes:
            result["rip-process"] = self.processes
        validate(result)
        return result


def validate(data):
    if (
        not isinstance(data, dict)
        or "profile" not in data
        or not data.keys() & {"rip-process", "ripng-vrf-mode"}
        or data.keys() - {"profile", "rip-process", "ripng-vrf-mode"}
    ):
        _fail("Invalid RIP subtree")
    profile = data["profile"]
    if (
        not isinstance(profile, str)
        or profile not in PROFILES
        or (
            "rip-process" in data
            and (not isinstance(data["rip-process"], list) or not data["rip-process"])
        )
        or (
            "ripng-vrf-mode" in data
            and (profile != MANAGED or type(data["ripng-vrf-mode"]) is not bool)
        )
    ):
        _fail("Invalid RIP profile or process list")
    keys = set()
    nx_attachments = set()
    for row in data.get("rip-process", []):
        if not isinstance(row, dict) or not {"id", "family", "vrf", "syntax"} <= row.keys():
            _fail("Incomplete RIP process")
        if set(row) - {
            "id",
            "family",
            "vrf",
            "syntax",
            "version",
            "auto-summary",
            "basic-timers",
            "output-delay",
            "default-originate",
            *_OFFSETS,
            "rip-network",
            "rip-passive-interface",
            "service-vpn",
            "split-horizon",
            "poison-reverse",
            "rip-interface",
            "distance",
            "maximum-paths",
            "redistribute-static-map",
            "redistribute-direct-map",
            "distribute-list-in",
            "distribute-list-out",
            *_EOS_FILTERS,
            *_XR_FILTERS,
            "update",
            "timeout",
            "garbage-collection",
            "enabled",
            "update-interval",
            "expiration-time",
            "deletion-time",
        }:
            _fail("Unsupported RIP field")
        ident, family, vrf, syntax = row["id"], row["family"], row["vrf"], row["syntax"]
        if (
            not isinstance(ident, str)
            or not isinstance(family, str)
            or family not in {"ipv4", "ipv6"}
            or not isinstance(vrf, str)
            or not isinstance(syntax, str)
        ):
            _fail("Invalid RIP process identity")
        _name(ident) if ident != "default" else None
        if syntax in {"classic", "managed", "xr", "eos", "set"} and ident != "default":
            _fail("This RIP syntax does not preserve a named process ID")
        if profile == MANAGED and syntax == "ripng" and ident != "sdwan":
            _fail("Managed RIPng requires the sdwan instance")
        for control in ("split-horizon", "poison-reverse"):
            if control in row and (
                profile not in CLASSIC or syntax != "ripng" or type(row[control]) is not bool
            ):
                _fail("Router-level RIPng controls require IOS or standalone IOS XE")
        if "service-vpn" in row:
            vpns = row["service-vpn"]
            if (
                profile != MANAGED
                or syntax != "ripng"
                or data.get("ripng-vrf-mode") is not True
                or not isinstance(vpns, list)
                or not vpns
                or any(not _number(v, 1, 65530) or v == 512 for v in vpns)
                or len(vpns) != len(set(vpns))
            ):
                _fail("Expected unique RIPng service VPNs with managed VRF mode enabled")
        if profile == "eos":
            _name(vrf)
        elif profile == MANAGED and syntax == "ripng" and vrf != "default":
            _fail("Named RIPng processes require explicit native VRF support")
        elif profile != MANAGED and vrf != "default":
            _fail("This RIP profile does not preserve a VRF scope")
        if (ident, family, vrf) in keys:
            _fail("Duplicate RIP process")
        keys.add((ident, family, vrf))
        allowed = {
            "ios": {"classic", "ripng"},
            "iosxe": {"classic", "ripng"},
            MANAGED: {"managed", "ripng"},
            "nxos": {"nxos"},
            "iosxr": {"xr"},
            "eos": {"eos"},
            "vyos": {"set"},
        }[profile]
        if (
            syntax not in allowed
            or (syntax == "ripng" and family != "ipv6")
            or (family == "ipv6" and syntax not in {"ripng", "nxos", "set"})
        ):
            _fail("RIP syntax is unsupported for profile or family")
        if (
            profile == MANAGED
            and vrf != "default"
            and (
                not re.fullmatch(r"[1-9][0-9]{0,4}", vrf)
                or not ((1 <= int(vrf) <= 511) or (513 <= int(vrf) <= 65530))
            )
        ):
            _fail("Invalid cEdge service VPN")
        if "version" in row and (
            not isinstance(row["version"], int)
            or isinstance(row["version"], bool)
            or row["version"] not in {1, 2}
        ):
            _fail("Invalid RIP version")
        if "version" in row and family == "ipv6":
            _fail("RIPng has no RIPv2 version setting")
        if "version" in row and syntax not in {"classic", "managed"}:
            _fail("This RIP syntax does not support the version setting")
        if "auto-summary" in row and (
            not isinstance(row["auto-summary"], bool)
            or family != "ipv4"
            or syntax not in {"classic", "managed"}
        ):
            _fail("Unsupported RIP auto-summary setting")
        if "enabled" in row and (
            syntax != "eos" or family != "ipv4" or not isinstance(row["enabled"], bool)
        ):
            _fail("Unsupported RIP process state")
        timer_keys = ("update-interval", "expiration-time", "deletion-time")
        timer_count = sum(key in row for key in timer_keys)
        if timer_count and (syntax != "eos" or timer_count != len(timer_keys)):
            _fail("EOS RIP timers must be configured together")
        for key in timer_keys:
            if key in row and (
                not isinstance(row[key], int)
                or isinstance(row[key], bool)
                or not 5 <= row[key] <= 2147483647
            ):
                _fail("EOS RIP timer out of range")
        _classic_settings(row, syntax)
        if "rip-network" in row:
            if not isinstance(row["rip-network"], list) or not row["rip-network"]:
                _fail("Invalid RIP network list")
            seen = set()
            for net in row["rip-network"]:
                if not isinstance(net, dict) or set(net) != {"address"}:
                    _fail("Invalid RIP network")
                address = net["address"]
                if family == "ipv4":
                    _ipv4(address, prefix=syntax in {"eos", "set"})
                else:
                    if not isinstance(address, str):
                        _fail("Invalid RIPng network")
                    try:
                        ipaddress.IPv6Network(address, strict=True)
                    except ValueError:
                        _fail("Invalid RIPng network")
                if net["address"] in seen:
                    _fail("Duplicate RIP network")
                seen.add(net["address"])
                if syntax == "classic" and major_network(ipaddress.IPv4Address(address)) != address:
                    _fail("Classic RIP selector contains subnet or host bits")
                if syntax in {"nxos", "xr", "ripng"}:
                    _fail("This profile does not use RIP network statements")
        _filter_scope(row, syntax, family)
        vyos_v4 = syntax == "set" and family == "ipv4"
        for filter_key in ("distribute-list-in", "distribute-list-out"):
            if filter_key in row and (
                not vyos_v4
                or not isinstance(row[filter_key], str)
                or not _IDENT.fullmatch(row[filter_key])
            ):
                _fail("Invalid process-wide RIP prefix filter")
        if "update" in row and (not vyos_v4 or not _number(row["update"], 5, 2147483647)):
            _fail("Unsupported RIP update timer")
        if "rip-passive-interface" in row:
            if (not vyos_v4 and syntax not in {"classic", "managed"}) or not isinstance(
                row["rip-passive-interface"], list
            ):
                _fail("Unsupported RIP passive interface setting")
            seen = set()
            for item in row["rip-passive-interface"]:
                if (
                    not isinstance(item, dict)
                    or set(item) != {"name", "passive"}
                    or not isinstance(item["passive"], bool)
                    or (vyos_v4 and item["passive"] is not True)
                ):
                    _fail("Invalid RIP passive interface")
                if item["name"] != "default":
                    _iface(item["name"])
                if item["name"] in seen:
                    _fail("Duplicate RIP passive interface")
                seen.add(item["name"])
        if "rip-interface" in row:
            if not isinstance(row["rip-interface"], list):
                _fail("Invalid RIP interfaces")
            seen = set()
            for link in row["rip-interface"]:
                if not isinstance(link, dict) or "name" not in link:
                    _fail("Invalid RIP interface")
                name = _iface(link["name"])
                _filter_scope(link, syntax, family)
                if "split-horizon" in link and (
                    syntax != "xr" or type(link["split-horizon"]) is not bool
                ):
                    _fail("Boolean interface split horizon requires IOS XR RIP")
                if "poison-reverse" in link and (
                    syntax not in {"xr", "nxos"} or type(link["poison-reverse"]) is not bool
                ):
                    _fail("Interface poison reverse requires IOS XR or NX-OS RIP")
                if "split-horizon-mode" in link and (
                    syntax != "set"
                    or link["split-horizon-mode"] not in ("disable", "poison-reverse")
                    or not re.fullmatch(r"eth(?:0|[1-9][0-9]{0,3})(?:\.[1-9][0-9]{0,3})?", name)
                    or ("." in name and int(name.split(".")[1]) > 4094)
                ):
                    _fail("Expected a VyOS RIP split horizon choice on an Ethernet port")
                if syntax == "nxos":
                    key = (family, name.casefold())
                    if key in nx_attachments:
                        _fail("Only one NX-OS RIP attachment per port and family is supported")
                    nx_attachments.add(key)
                    if family != "ipv4" and "passive" in link:
                        _fail("The ip rip passive-interface form requires IPv4")
                for key in _NX_FILTERS:
                    if key not in link:
                        continue
                    binding = link[key]
                    if (
                        syntax != "nxos"
                        or not isinstance(binding, dict)
                        or set(binding) not in ({"route-map"}, {"prefix-list"})
                    ):
                        _fail("Expected a single NX-OS RIP route filter target")
                    _name(next(iter(binding.values())))
                if len(link) == 1:
                    _fail("Empty RIP attachment")
                if syntax in {"ripng", "nxos", "xr"} and not link.get("enabled"):
                    _fail("RIP attachment is missing interface enablement")
                if syntax == "managed" and vrf != "default":
                    _fail("RIP interface versions require global interface scope")
                if link["name"] in seen:
                    _fail("Duplicate RIP interface")
                seen.add(link["name"])
                if set(link) - {
                    "name",
                    "enabled",
                    "send-version",
                    "receive-version",
                    "passive",
                    "split-horizon",
                    "poison-reverse",
                    "split-horizon-mode",
                    "metric-offset",
                    "summary-address",
                    *_OFFSETS,
                    *_AUTH,
                    "distribute-list-in",
                    "distribute-list-out",
                    *_NX_FILTERS,
                    *_EOS_FILTERS,
                    *_XR_FILTERS,
                }:
                    _fail("Unsupported RIP interface field")
                if link.keys() & {"metric-offset", "summary-address"}:
                    if profile != MANAGED or syntax != "ripng" or family != "ipv6":
                        _fail("Metric offset and summary require managed RIPng")
                    if "metric-offset" in link and not _number(link["metric-offset"], 1, 16):
                        _fail("Invalid managed RIPng metric offset")
                    if (
                        "summary-address" in link
                        and ip(link["summary-address"], "network", 6) != link["summary-address"]
                    ):
                        _fail("Expected a canonical IPv6 summary prefix")
                if "enabled" in link and (
                    not isinstance(link["enabled"], bool)
                    or not link["enabled"]
                    or syntax not in {"ripng", "nxos", "set", "xr"}
                ):
                    _fail("Invalid RIP interface enable")
                for key in ("send-version", "receive-version"):
                    if key in link and (
                        not isinstance(link[key], str)
                        or link[key]
                        not in ({"1", "2", "1 2"} if syntax in {"xr", "classic"} else {"1", "2"})
                        or syntax not in {"classic", "managed", "xr", "set"}
                        or (family == "ipv6" and syntax == "set")
                    ):
                        _fail("Invalid RIP interface version")
                _check_offsets(link, syntax)
                if set(_AUTH) & link.keys():
                    if syntax != "classic" or link.get("authentication-mode", "md5") not in (
                        "md5",
                        "text",
                    ):
                        _fail("Unsupported RIP authentication")
                    if "authentication-key-chain" in link:
                        _name(link["authentication-key-chain"])
                if "passive" in link and (
                    not isinstance(link["passive"], bool)
                    or not link["passive"]
                    or syntax not in {"nxos", "xr"}
                ):
                    _fail("Unsupported RIP passive interface")
                for key in ("distribute-list-in", "distribute-list-out"):
                    if key in link and (
                        not isinstance(link[key], str)
                        or not _IDENT.fullmatch(link[key])
                        or family != "ipv4"
                        or not (vyos_v4 or (profile in CLASSIC and syntax == "classic"))
                    ):
                        _fail("Unsupported RIP interface distribute list")
        for key, low, high in (
            ("distance", 1, 255),
            ("maximum-paths", 1, 64),
            ("timeout", 5 if vyos_v4 else 1, 2147483647 if vyos_v4 else 65535),
            ("garbage-collection", 5 if vyos_v4 else 1, 2147483647 if vyos_v4 else 65535),
        ):
            if key in row and (
                not isinstance(row[key], int)
                or isinstance(row[key], bool)
                or not low <= row[key] <= high
            ):
                _fail("RIP numeric setting out of range")
        if "distance" in row or "maximum-paths" in row:
            if syntax != "nxos":
                _fail("Unsupported RIP address-family setting")
        for key in ("redistribute-static-map", "redistribute-direct-map"):
            allowed_static = syntax == "nxos" or (
                family == "ipv4"
                and (
                    (syntax == "eos" and profile == "eos")
                    or (syntax == "set" and profile == "vyos")
                )
            )
            allowed = allowed_static if key == "redistribute-static-map" else syntax == "nxos"
            if key in row and (
                not allowed or not isinstance(row[key], str) or not _IDENT.fullmatch(row[key])
            ):
                _fail("Unsupported RIP redistribution")
        if ("timeout" in row or "garbage-collection" in row) and syntax != "set":
            _fail("Unsupported RIP timers")
    return data


def render(platform, data):
    validate(data)
    if platform != data["profile"]:
        _fail("RIP translation is restricted to its source profile")
    lines = []
    if "ripng-vrf-mode" in data:
        lines.append(("" if data["ripng-vrf-mode"] else "no ") + "ipv6 rip vrf-mode enable")
    managed_header = False
    for row in data.get("rip-process", []):
        syntax, family = row["syntax"], row["family"]
        if syntax == "set":
            proto = "rip" if family == "ipv4" else "ripng"
            for net in row.get("rip-network", []):
                lines.append(f"set protocols {proto} network '{net['address']}'")
            for link in row.get("rip-interface", []):
                if link.get("enabled"):
                    lines.append(f"set protocols {proto} interface '{link['name']}'")
                for key in ("send-version", "receive-version"):
                    if key in link:
                        lines.append(
                            f"set protocols {proto} interface '{link['name']}' {key.split('-')[0]} version '{link[key]}'"
                        )
                if mode := link.get("split-horizon-mode"):
                    lines.append(
                        f"set protocols {proto} interface '{link['name']}' split-horizon {mode}"
                    )
                for direction in ("in", "out"):
                    if policy := link.get("distribute-list-" + direction):
                        lines.append(
                            f"set protocols rip distribute-list interface '{link['name']}' prefix-list {direction} '{policy}'"
                        )
            for direction in ("in", "out"):
                if policy := row.get("distribute-list-" + direction):
                    lines.append(
                        f"set protocols rip distribute-list prefix-list {direction} '{policy}'"
                    )
            for item in row.get("rip-passive-interface", []):
                lines.append(f"set protocols rip passive-interface '{item['name']}'")
            for key in ("update", "timeout", "garbage-collection"):
                if key in row:
                    lines.append(f"set protocols {proto} timers {key} '{row[key]}'")
            if "redistribute-static-map" in row:
                lines.append(
                    f"set protocols rip redistribute static route-map '{row['redistribute-static-map']}'"
                )
            continue
        if syntax == "classic":
            lines.append("router rip")
            body = []
            if "version" in row:
                body.append(f"version {row['version']}")
            for net in row.get("rip-network", []):
                body.append(f"network {net['address']}")
            if "auto-summary" in row:
                body.append("auto-summary" if row["auto-summary"] else "no auto-summary")
            for item in sorted(
                row.get("rip-passive-interface", []), key=lambda i: i["name"] != "default"
            ):
                body.append(
                    ("" if item["passive"] else "no ") + f"passive-interface {item['name']}"
                )
            if "basic-timers" in row:
                body.append(
                    "timers basic " + " ".join(str(row["basic-timers"][k]) for k in _TIMERS)
                )
            if "output-delay" in row:
                body.append(f"output-delay {row['output-delay']}")
            if origin := row.get("default-originate"):
                suffix = {
                    "unconditional": "",
                    "on-passive": " on-passive",
                    "route-map": " route-map " + origin.get("route-map", ""),
                }
                body.append("default-information originate" + suffix[origin["mode"]])
            body.extend(_render_offsets(row))
            for link in row.get("rip-interface", []):
                body.extend(_render_offsets(link, " " + link["name"]))
                for key, direction in (
                    ("distribute-list-in", "in"),
                    ("distribute-list-out", "out"),
                ):
                    if key in link:
                        body.append(
                            f"distribute-list prefix {link[key]} {direction} {link['name']}"
                        )
            for line in body:
                lines.append(" " + line)
            for link in row.get("rip-interface", []):
                if not ({"send-version", "receive-version", *_AUTH} & link.keys()):
                    continue
                lines.append(f"interface {link['name']}")
                for key in ("send-version", "receive-version"):
                    if key in link:
                        lines.append(f" ip rip {key.split('-')[0]} version {link[key]}")
                for key in _AUTH:
                    if key in link:
                        lines.append(
                            f" ip rip authentication {key.removeprefix('authentication-')} {link[key]}"
                        )
            continue
        if syntax == "ripng":
            lines.append(f"ipv6 router rip {row['id']}")
            for control in ("split-horizon", "poison-reverse"):
                if control in row:
                    lines.append((" " if row[control] else " no ") + control)
            for vpn in row.get("service-vpn", []):
                lines.extend((f" address-family ipv6 vrf {vpn}", " exit-address-family"))
            for link in row.get("rip-interface", []):
                lines.append(f"interface {link['name']}")
                lines.append(f" ipv6 rip {row['id']} enable")
                for key in ("metric-offset", "summary-address"):
                    if key in link:
                        lines.append(f" ipv6 rip {row['id']} {key} {link[key]}")
            continue
        if syntax == "managed":
            if managed_header:
                continue
            managed_header = True
            managed = [p for p in data["rip-process"] if p["syntax"] == "managed"]
            lines.append("router rip")
            for process in sorted(managed, key=lambda p: p["vrf"] != "default"):
                scoped = process["vrf"] != "default"
                pad = "  " if scoped else " "
                if scoped:
                    lines.append(f" address-family ipv4 vrf {process['vrf']}")
                if "version" in process:
                    lines.append(f"{pad}version {process['version']}")
                if "auto-summary" in process:
                    lines.append(pad + ("" if process["auto-summary"] else "no ") + "auto-summary")
                for net in process.get("rip-network", []):
                    lines.append(f"{pad}network {net['address']}")
                for item in sorted(
                    process.get("rip-passive-interface", []), key=lambda i: i["name"] != "default"
                ):
                    lines.append(
                        pad
                        + ("" if item["passive"] else "no ")
                        + f"passive-interface {item['name']}"
                    )
                if scoped:
                    lines.append(" exit-address-family")
            for process in managed:
                for link in process.get("rip-interface", []):
                    lines.append(f"interface {link['name']}")
                    for key in ("send-version", "receive-version"):
                        if key in link:
                            lines.append(f" ip rip {key.split('-')[0]} version {link[key]}")
            continue
        if syntax == "nxos":
            lines.append(f"router rip {row['id']}\n address-family {family} unicast")
            if "distance" in row:
                lines.append(f"  distance {row['distance']}")
            if "maximum-paths" in row:
                lines.append(f"  maximum-paths {row['maximum-paths']}")
            for protocol in ("static", "direct"):
                if policy := row.get(f"redistribute-{protocol}-map"):
                    lines.append(f"  redistribute {protocol} route-map {policy}")
            for link in row.get("rip-interface", []):
                lines.append(
                    f"interface {link['name']}\n {'ip' if family == 'ipv4' else 'ipv6'} router rip {row['id']}"
                )
                if link.get("passive"):
                    lines.append(" ip rip passive-interface")
                if "poison-reverse" in link:
                    prefix = " " if link["poison-reverse"] else " no "
                    protocol = "ip" if family == "ipv4" else "ipv6"
                    lines.append(f"{prefix}{protocol} rip poison-reverse")
                for key in _NX_FILTERS:
                    if key in link:
                        kind, target = next(iter(link[key].items()))
                        protocol = "ip" if family == "ipv4" else "ipv6"
                        lines.append(
                            f" {protocol} rip route-filter {kind} {target} {key.rsplit('-', 1)[1]}"
                        )
            continue
        if syntax == "xr":
            lines.append("router rip")
            lines.extend(_xr_policy_commands(row, " "))
            for link in row.get("rip-interface", []):
                lines.append(f" interface {link['name']}")
                for key in ("receive-version", "send-version"):
                    if key in link:
                        lines.append(f"  {key.replace('-', ' ')} {link[key]}")
                if link.get("passive"):
                    lines.append("  passive-interface")
                if "split-horizon" in link:
                    prefix = "  no " if link["split-horizon"] else "  "
                    lines.append(prefix + "split-horizon disable")
                if "poison-reverse" in link:
                    lines.append(("  " if link["poison-reverse"] else "  no ") + "poison-reverse")
                lines.extend(_xr_policy_commands(link, "  "))
            continue
        if syntax == "eos":
            lines.append(
                "router rip" if row["vrf"] == "default" else f"router rip vrf {row['vrf']}"
            )
            if "enabled" in row:
                lines.append("   no shutdown" if row["enabled"] else "   shutdown")
            if "redistribute-static-map" in row:
                lines.append(f"   redistribute static route-map {row['redistribute-static-map']}")
            for net in row.get("rip-network", []):
                lines.append(f"   network {net['address']}")
            if all(key in row for key in ("update-interval", "expiration-time", "deletion-time")):
                lines.append(
                    f"   timers {row['update-interval']} {row['expiration-time']} {row['deletion-time']}"
                )
            lines.extend(_eos_filter_commands(row))
            for link in row.get("rip-interface", []):
                lines.extend(_eos_filter_commands(link))
    return "\n".join(lines) + ("\n" if lines else "")
