"""Typed, profile-bound DHCPv6 relay subset.

The supported projection covers interface-scoped destinations, XR profiles,
VyOS's separate listen/upstream service, and SONiC CONFIG_DB DHCP_RELAY rows.
It deliberately does not infer address-client or DHCP server behavior.
"""

from __future__ import annotations

import json
import re
from ipaddress import ip_address

from .model import ConfigError
from .sdwan import is_service_vpn

CLI_PROFILES = {"ios", "iosxe", "nxos", "eos"}
PROFILES = CLI_PROFILES | {"iosxe_sdwan", "iosxr", "vyos", "sonic"}


def _address(value):
    if not isinstance(value, str) or "%" in value:
        raise ConfigError("Expected unscoped DHCPv6 address")
    try:
        parsed = ip_address(value)
    except (ValueError, TypeError):
        raise ConfigError("Invalid DHCPv6 address") from None
    if (
        parsed.version != 6
        or str(parsed) != value
        or parsed.is_unspecified
        or parsed.is_multicast
        or parsed.is_loopback
        or parsed.ipv4_mapped
    ):
        raise ConfigError("Expected canonical unicast IPv6 address")
    return str(parsed)


def _interface(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.:/-]{0,63}", value):
        raise ConfigError("Invalid DHCPv6 interface identifier")
    return value


class Projection:
    def __init__(self, platform):
        self.platform = platform
        self.rows = {}
        self.options = {}
        self.profiles = {}
        self.bindings = {}
        self.xr_active = False

    def _row(self, interface):
        interface = _interface(interface)
        key = (self.platform, interface)
        return self.rows.setdefault(
            key,
            {"profile": self.platform, "interface": interface, "servers": []},
        )

    def _xr(self, parents, line):
        if not parents and line == "dhcp ipv6":
            if self.xr_active:
                raise ConfigError("Duplicate XR DHCPv6 configuration")
            self.xr_active = True
            return True
        if parents == ("dhcp ipv6",):
            if m := re.fullmatch(r"profile (\S+) relay", line):
                profile = _interface(m[1])
                if profile in self.profiles:
                    raise ConfigError("Duplicate XR DHCPv6 profile")
                self.profiles[profile] = []
                return True
            if m := re.fullmatch(r"interface (\S+) relay profile (\S+)", line):
                if m[1] in self.bindings:
                    raise ConfigError("Duplicate XR DHCPv6 binding")
                self.bindings[_interface(m[1])] = _interface(m[2])
                return True
        if (
            len(parents) == 2
            and parents[0] == "dhcp ipv6"
            and (p := re.fullmatch(r"profile (\S+) relay", parents[1]))
        ):
            if m := re.fullmatch(r"helper-address vrf default (\S+)", line):
                self.profiles[p[1]].append(_address(m[1]))
                return True
        return False

    def cli(self, statement):
        parents = statement.parents
        line = statement.command
        if self.platform == "iosxr":
            return self._xr(parents, line)
        if self.platform not in CLI_PROFILES | {"iosxe_sdwan"}:
            return False
        if len(parents) != 1 or not parents[0].startswith("interface "):
            return False
        interface = parents[0][10:]
        if self.platform == "iosxe_sdwan":
            m = re.fullmatch(r"ipv6 dhcp relay destination vrf (\S+) (\S+) (\S+)", line)
            if not m:
                return False
            row = self._row(interface)
            if row["servers"]:
                raise ConfigError("Only one controller relay destination per client interface")
            row.update(
                {
                    "server-vrf": m[1],
                    "servers": [_address(m[2])],
                    "outgoing-interface": _interface(m[3]),
                }
            )
            return True
        if self.platform == "nxos":
            m = re.fullmatch(
                r"ipv6 dhcp relay address (\S+)(?: use-vrf (\S+))?(?: interface ([A-Za-z][A-Za-z0-9_-]* [0-9]+(?:/[0-9]+)*(?:\.[0-9]+)?))?",
                line,
            )
        else:
            m = re.fullmatch(
                r"ipv6 dhcp relay destination (\S+)(?: ([A-Za-z][A-Za-z0-9_-]* [0-9]+(?:/[0-9]+)*(?:\.[0-9]+)?))?(?: source-address (\S+))?",
                line,
            )
        if not m:
            return False
        row = self._row(interface)
        server = _address(m[1])
        if server in row["servers"]:
            raise ConfigError("Duplicate DHCPv6 relay destination")
        if self.platform == "nxos":
            outgoing = None
            if m[3]:
                kind, number = m[3].split(" ", 1)
                outgoing = _interface(kind + number)
            options = (m[2], outgoing)
        else:
            outgoing = None
            if m[2]:
                kind, number = m[2].split(" ", 1)
                outgoing = _interface(kind + number)
            options = (outgoing, m[3])
        key = (self.platform, interface)
        if key in self.options and self.options[key] != options:
            raise ConfigError(
                "DHCPv6 relay options must match across destinations on one interface"
            )
        self.options[key] = options
        row["servers"].append(server)
        if self.platform == "nxos":
            if m[2]:
                vrf = _interface(m[2])
                if row.get("server-vrf", vrf) != vrf:
                    raise ConfigError("Conflicting DHCPv6 server VRF")
                row["server-vrf"] = vrf
            if m[3]:
                if row.get("outgoing-interface", outgoing) != outgoing:
                    raise ConfigError("Conflicting DHCPv6 outgoing interface")
                row["outgoing-interface"] = outgoing
        elif m[2]:
            if row.get("outgoing-interface", outgoing) != outgoing:
                raise ConfigError("Conflicting DHCPv6 outgoing interface")
            row["outgoing-interface"] = outgoing
        if self.platform != "nxos" and m[3]:
            source = _address(m[3])
            if row.get("source-address", source) != source:
                raise ConfigError("Conflicting DHCPv6 source address")
            row["source-address"] = source
        return True

    def vyos(self, fields):
        if (
            self.platform != "vyos"
            or len(fields) < 4
            or fields[:3]
            != (
                "set",
                "service",
                "dhcpv6-relay",
            )
        ):
            return False
        row = self._row("service")
        tail = fields[3:]
        if len(tail) == 2 and tail[0] == "listen-interface":
            value = _interface(tail[1])
            values = row.setdefault("listen-interface", [])
            if value in values:
                raise ConfigError("Duplicate DHCPv6 listen interface")
            values.append(value)
            return True
        if len(tail) == 4 and tail[0] == "listen-interface" and tail[2] == "address":
            value = _address(tail[3])
            addresses = row.setdefault("listen-address", [])
            if any(item["interface"] == tail[1] for item in addresses):
                raise ConfigError("Duplicate DHCPv6 listen-interface address")
            addresses.append({"interface": _interface(tail[1]), "address": value})
            return True
        if len(tail) == 4 and tail[0] == "upstream-interface" and tail[2] == "address":
            upstream = {"interface": _interface(tail[1]), "address": _address(tail[3])}
            values = row.setdefault("upstream", [])
            if upstream in values:
                raise ConfigError("Duplicate DHCPv6 upstream destination")
            values.append(upstream)
            if upstream["address"] not in row["servers"]:
                row["servers"].append(upstream["address"])
            return True
        if len(tail) == 2 and tail[0] == "max-hop-count":
            if "max-hop-count" in row:
                raise ConfigError("Duplicate DHCPv6 hop limit")
            if not re.fullmatch(r"[1-9][0-9]{0,2}", tail[1]) or not 1 <= int(tail[1]) <= 255:
                raise ConfigError("DHCPv6 hop limit must be 1 through 255")
            row["max-hop-count"] = int(tail[1])
            return True
        if tail == ("use-interface-id-option",):
            if row.get("interface-id-option") is True:
                raise ConfigError("Duplicate DHCPv6 interface-ID option")
            row["interface-id-option"] = True
            return True
        return False

    def sonic(self, table, key, fields):
        if self.platform != "sonic" or table != "DHCP_RELAY":
            return False
        if "dhcpv6_servers" not in fields:
            return False
        allowed = {"dhcpv6_servers", "interface_id", "rfc6939_support"}
        if set(fields) - allowed:
            raise ConfigError("Unsupported SONiC DHCPv6 relay field")
        servers = fields["dhcpv6_servers"]
        if not isinstance(servers, list) or not servers:
            raise ConfigError("SONiC DHCPv6 relay servers must be a nonempty list")
        row = self._row(key)
        for server in servers:
            parsed = _address(server)
            if parsed in row["servers"]:
                raise ConfigError("Duplicate DHCPv6 relay destination")
            row["servers"].append(parsed)
        for native_name, model_name in (
            ("interface_id", "interface-id"),
            ("rfc6939_support", "rfc6939-support"),
        ):
            if native_name in fields:
                if not isinstance(fields[native_name], str) or fields[native_name] not in {
                    "true",
                    "false",
                }:
                    raise ConfigError("Invalid SONiC DHCPv6 boolean field")
                row["interface-id-option" if model_name == "interface-id" else model_name] = (
                    fields[native_name] == "true"
                )
        return True

    def data(self):
        if self.xr_active:
            if not self.profiles or set(self.profiles) != set(self.bindings.values()):
                raise ConfigError("XR relay profile and interface bindings must resolve together")
            for interface, profile in self.bindings.items():
                self._row(interface).update(
                    {"relay-profile": profile, "servers": list(self.profiles[profile])}
                )
        if not self.rows:
            return None
        model = {"relay": list(self.rows.values())}
        validate(model)
        return model


def validate(model):
    if (
        not isinstance(model, dict)
        or set(model) != {"relay"}
        or not isinstance(model["relay"], list)
        or not model["relay"]
    ):
        raise ConfigError("Expected DHCPv6 relay model")
    if len({row.get("profile") for row in model["relay"] if isinstance(row, dict)}) != 1:
        raise ConfigError("DHCPv6 relay profiles cannot be mixed")
    seen = set()
    profiles = {}
    for row in model["relay"]:
        if not isinstance(row, dict):
            raise ConfigError("DHCPv6 relay row must be an object")
        profile = row.get("profile")
        if profile not in PROFILES:
            raise ConfigError("Unsupported DHCPv6 relay profile")
        key = (profile, row.get("interface"))
        if key in seen:
            raise ConfigError("Duplicate DHCPv6 relay scope")
        seen.add(key)
        servers = row.get("servers")
        if not isinstance(servers, list) or not servers or len(servers) != len(set(servers)):
            raise ConfigError("DHCPv6 relay needs unique server addresses")
        for server in servers:
            _address(server)
        if profile == "iosxr":
            if set(row) != {"profile", "interface", "relay-profile", "servers"}:
                raise ConfigError("Unexpected XR DHCPv6 relay attributes")
            _interface(row["interface"])
            name = _interface(row["relay-profile"])
            if (
                len(servers) != 1
                or ip_address(servers[0]).is_link_local
                or profiles.setdefault(name, servers) != servers
            ):
                raise ConfigError("XR relay needs one consistent default VRF helper per profile")
        elif profile == "iosxe_sdwan":
            if (
                set(row) != {"profile", "interface", "servers", "server-vrf", "outgoing-interface"}
                or len(servers) != 1
                or not is_service_vpn(row.get("server-vrf"))
                or not re.fullmatch(
                    r"(?:GigabitEthernet|TenGigabitEthernet)[0-9]+(?:/[0-9]+){0,3}(?:\.[0-9]+)?",
                    row["outgoing-interface"],
                )
                or row["interface"] == row["outgoing-interface"]
            ):
                raise ConfigError("Expected an explicit managed service VPN and egress interface")
            _interface(row["interface"])
        elif profile in CLI_PROFILES:
            allowed = {
                "profile",
                "interface",
                "servers",
                "outgoing-interface",
                "source-address",
                "server-vrf",
            }
            if set(row) - allowed:
                raise ConfigError("Unsupported CLI DHCPv6 relay attribute")
            _interface(row["interface"])
            if "outgoing-interface" in row:
                if not re.fullmatch(
                    r"(?:[A-Za-z]+(?:-[A-Za-z]+)*)[0-9]+(?:/[0-9]+){0,3}(?:\.[0-9]+)?",
                    row["outgoing-interface"],
                ):
                    raise ConfigError("Invalid outgoing DHCPv6 interface spelling")
            if "server-vrf" in row:
                _interface(row["server-vrf"])
            if "source-address" in row:
                _address(row["source-address"])
            if "outgoing-interface" in row and profile not in {"ios", "iosxe", "nxos"}:
                raise ConfigError("EOS relay does not support this outgoing-interface form")
            if "source-address" in row and profile != "eos":
                raise ConfigError("Only the EOS profile supports explicit relay source address")
            if "server-vrf" in row and profile != "nxos":
                raise ConfigError("Only NX-OS supports explicit DHCPv6 server VRF here")
            if any(ip_address(server).is_link_local for server in servers) and not row.get(
                "outgoing-interface"
            ):
                raise ConfigError("Link-local DHCPv6 destinations require an outgoing interface")
        elif profile == "vyos":
            allowed = {
                "profile",
                "interface",
                "servers",
                "listen-interface",
                "listen-address",
                "upstream",
                "max-hop-count",
                "interface-id-option",
            }
            if set(row) - allowed or row["interface"] != "service":
                raise ConfigError("Unsupported VyOS DHCPv6 relay shape")
            listeners = row.get("listen-interface")
            upstream = row.get("upstream")
            if (
                not isinstance(listeners, list)
                or not listeners
                or len(listeners) != len(set(listeners))
            ):
                raise ConfigError("VyOS DHCPv6 relay needs unique listeners")
            for interface in listeners:
                _interface(interface)
            addresses = row.get("listen-address", [])
            if not isinstance(addresses, list):
                raise ConfigError("VyOS listen addresses must refer to listener interfaces")
            seen_addresses = set()
            for item in addresses:
                if not isinstance(item, dict) or set(item) != {"interface", "address"}:
                    raise ConfigError("Invalid VyOS listen-interface address")
                interface = _interface(item["interface"])
                _address(item["address"])
                if interface not in listeners or interface in seen_addresses:
                    raise ConfigError("VyOS listen address has an invalid interface scope")
                seen_addresses.add(interface)
            if not isinstance(upstream, list) or not upstream:
                raise ConfigError("VyOS DHCPv6 relay needs an upstream server")
            for item in upstream:
                if not isinstance(item, dict) or set(item) != {"interface", "address"}:
                    raise ConfigError("Invalid VyOS DHCPv6 upstream")
                _interface(item["interface"])
                _address(item["address"])
            if list(dict.fromkeys(item["address"] for item in upstream)) != servers:
                raise ConfigError("Inconsistent VyOS upstream server list")
            if "max-hop-count" in row and (
                type(row["max-hop-count"]) is not int or not 1 <= row["max-hop-count"] <= 255
            ):
                raise ConfigError("Invalid DHCPv6 maximum hop count")
            if "interface-id-option" in row and row["interface-id-option"] is not True:
                raise ConfigError("DHCPv6 interface-ID option must be enabled or absent")
        else:
            if set(row) - {
                "profile",
                "interface",
                "servers",
                "interface-id-option",
                "rfc6939-support",
            }:
                raise ConfigError("Unsupported SONiC DHCPv6 relay shape")
            _interface(row["interface"])
            if any(ip_address(value).is_link_local for value in servers):
                raise ConfigError("No SONiC link-local server path modeled")
            for name in ("interface-id-option", "rfc6939-support"):
                if name in row and type(row[name]) is not bool:
                    raise ConfigError("SONiC DHCPv6 relay flags must be booleans")
    return model


def render(platform, model):
    validate(model)
    rows = model["relay"]
    if any(row["profile"] != platform for row in rows):
        raise ConfigError("DHCPv6 relay profile cannot be translated across platforms")
    if platform == "sonic":
        result = {"DHCP_RELAY": {}}
        for row in rows:
            fields = {"dhcpv6_servers": row["servers"]}
            for model_name, native_name in (
                ("interface-id-option", "interface_id"),
                ("rfc6939-support", "rfc6939_support"),
            ):
                if model_name in row:
                    fields[native_name] = "true" if row[model_name] else "false"
            result["DHCP_RELAY"][row["interface"]] = fields
        return json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    lines = []
    if platform == "iosxr":
        lines = ["dhcp ipv6"]
        for name, server in {r["relay-profile"]: r["servers"][0] for r in rows}.items():
            lines.extend([f" profile {name} relay", f"  helper-address vrf default {server}", " !"])
        for row in rows:
            lines.append(f" interface {row['interface']} relay profile {row['relay-profile']}")
        lines.append("!")
        return "\n".join(lines) + "\n"
    if platform == "vyos":
        for row in rows:
            for interface in row["listen-interface"]:
                lines.append(f"set service dhcpv6-relay listen-interface {interface}")
            for item in row.get("listen-address", []):
                lines.append(
                    f"set service dhcpv6-relay listen-interface {item['interface']} address {item['address']}"
                )
            for item in row["upstream"]:
                lines.append(
                    f"set service dhcpv6-relay upstream-interface {item['interface']} address {item['address']}"
                )
            if "max-hop-count" in row:
                lines.append(f"set service dhcpv6-relay max-hop-count {row['max-hop-count']}")
            if row.get("interface-id-option"):
                lines.append("set service dhcpv6-relay use-interface-id-option")
        return "".join(line + "\n" for line in lines)
    for row in rows:
        lines.append("interface " + row["interface"])
        for server in row["servers"]:
            if platform == "iosxe_sdwan":
                lines.append(
                    f" ipv6 dhcp relay destination vrf {row['server-vrf']} {server} {row['outgoing-interface']}"
                )
                continue
            if platform == "nxos":
                command = f" ipv6 dhcp relay address {server}"
                if "server-vrf" in row:
                    command += " use-vrf " + row["server-vrf"]
                if "outgoing-interface" in row:
                    match = re.fullmatch(
                        r"([A-Za-z][A-Za-z_-]*)([0-9].*)", row["outgoing-interface"]
                    )
                    if not match:
                        raise ConfigError("Unsupported outgoing DHCPv6 interface spelling")
                    command += f" interface {match[1]} {match[2]}"
                lines.append(command)
                continue
            command = f" ipv6 dhcp relay destination {server}"
            if "outgoing-interface" in row:
                match = re.fullmatch(r"([A-Za-z][A-Za-z_-]*)([0-9].*)", row["outgoing-interface"])
                if not match:
                    raise ConfigError("Unsupported outgoing DHCPv6 interface spelling")
                command += f" {match[1]} {match[2]}"
            if "source-address" in row:
                command += " source-address " + row["source-address"]
            lines.append(command)
    return "".join(line + "\n" for line in lines)
