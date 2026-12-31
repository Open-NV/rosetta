"""Typed, profile-bound DHCP relay parsing and rendering.

The profile distinguishes UDP broadcast helpers from DHCP-only relay agents.
Records are intentionally not portable between profiles unless their exact
native semantics and scope are preserved.
"""

from __future__ import annotations

import json
import re
from collections import OrderedDict
from ipaddress import ip_address

from . import relay_selection
from .model import ConfigError
from .native import inspect
from .sdwan import is_service_vpn

PROFILES = {"ios", "iosxe", "iosxe_sdwan", "iosxr", "nxos", "eos", "vyos", "sonic"}
HELPER = {"ios", "iosxe", "iosxe_sdwan"}
KIND = {
    "ios": "udp-broadcast-helper",
    "iosxe": "udp-broadcast-helper",
    "iosxe_sdwan": "udp-broadcast-helper",
    "iosxr": "dhcpv4-relay",
    "eos": "dhcpv4-relay",
    "nxos": "dhcpv4-relay",
    "vyos": "dhcp-relay-service",
    "sonic": "dhcpv4-relay",
}
TOP = "opennv-rosetta:dhcp-relay"


def _address(value, family=4):
    try:
        parsed = ip_address(value)
    except (ValueError, TypeError):
        raise ConfigError("Invalid DHCP relay server address") from None
    if parsed.version != family or str(parsed) != value:
        raise ConfigError("DHCP relay address family or spelling mismatch")
    return str(parsed)


def _name(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_.:/-]{1,64}", value):
        raise ConfigError("Invalid relay interface or VRF identifier")
    return value


def _interface_ref(value):
    """Accept compact or IOS-style spaced interface type and number."""
    if not isinstance(value, str):
        raise ConfigError("Invalid relay source interface")
    if re.fullmatch(r"[A-Za-z][A-Za-z0-9_.:/-]{0,47} [0-9]+(?:/[0-9]+)*(?:\.[0-9]+)?", value):
        return value
    return _name(value)


def _number(value, maximum):
    if (
        not isinstance(value, str)
        or len(value) > len(str(maximum))
        or not re.fullmatch(r"[0-9]+", value)
    ):
        raise ConfigError("Expected a decimal relay option")
    result = int(value)
    if not 1 <= result <= maximum or str(result) != value:
        raise ConfigError("Relay option is outside the documented range")
    return result


def _unique_append(values, item):
    if item in values:
        raise ConfigError("Duplicate DHCP relay value")
    values.append(item)


def _record(profile, interface, family=4):
    return {
        "profile": profile,
        "kind": KIND[profile],
        "interface": interface,
        "family": family,
        "servers": [],
    }


def _server(record, value):
    server = _address(value, record["family"])
    _unique_append(record["servers"], server)


def _insert(rows, record):
    key = (record.get("interface"), record.get("family"))
    if key in rows:
        current = rows[key]
        if "local-guest" in current or "local-guest" in record:
            raise ConfigError("Duplicate or mixed local DHCP relay targets")
        # Server-specific options belong to the helper command, so identical
        # interface scope with different options remains an explicit conflict.
        if {k: v for k, v in current.items() if k != "servers"} != {
            k: v for k, v in record.items() if k != "servers"
        }:
            raise ConfigError("Conflicting relay scope on one interface")
        for server in record["servers"]:
            _unique_append(current["servers"], server)
    else:
        rows[key] = record


def validate(model):
    if not isinstance(model, dict) or set(model) - {"relay", "global", "address-selection"}:
        raise ConfigError("Expected DHCP relay model")
    rows = model.get("relay", [])
    if not isinstance(rows, list):
        raise ConfigError("Relay list must be an array")
    seen = set()
    guest_vrfs = set()
    xr_profiles = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ConfigError("Relay record must be an object")
        profile = row.get("profile")
        if (
            not isinstance(profile, str)
            or profile not in PROFILES
            or row.get("kind") != KIND[profile]
        ):
            raise ConfigError("Relay kind does not match its native profile")
        family = row.get("family")
        if family not in {4, 6}:
            raise ConfigError("Relay family must be IPv4 or IPv6")
        if profile == "iosxr":
            allowed = {"profile", "kind", "interface", "family", "relay-profile", "helpers"}
            if set(row) != allowed or family != 4:
                raise ConfigError("Unsupported IOS XR DHCPv4 relay shape")
            if not re.fullmatch(
                r"(?:GigabitEthernet|TenGigE|HundredGigE)[0-9]+(?:/[0-9]+){3}(?:\.[0-9]+)?",
                row["interface"],
            ):
                raise ConfigError(
                    "IOS XR DHCP relay binding requires a supported Ethernet interface"
                )
            _name(row["relay-profile"])
            helpers = row["helpers"]
            if not isinstance(helpers, list) or not 1 <= len(helpers) <= 16:
                raise ConfigError("IOS XR relay profile requires 1 through 16 helpers")
            helper_keys = set()
            for helper in helpers:
                if not isinstance(helper, dict) or set(helper) - {
                    "server-vrf",
                    "address",
                    "giaddr",
                }:
                    raise ConfigError("Unsupported IOS XR DHCP helper attributes")
                _name(helper.get("server-vrf"))
                if _address(helper.get("address"), 4) != helper["address"]:
                    raise ConfigError("Use canonical IOS XR helper addresses")
                address = ip_address(helper["address"])
                if (
                    address.is_multicast
                    or address.is_unspecified
                    or address.is_loopback
                    or str(address) == "255.255.255.255"
                ):
                    raise ConfigError("IOS XR DHCP helper address must be unicast")
                if "giaddr" in helper:
                    gateway = ip_address(_address(helper["giaddr"], 4))
                    if (
                        gateway.is_multicast
                        or gateway.is_unspecified
                        or gateway.is_loopback
                        or str(gateway) == "255.255.255.255"
                    ):
                        raise ConfigError("IOS XR giaddr must be unicast")
                key = (helper["server-vrf"], helper["address"], helper.get("giaddr"))
                if key in helper_keys:
                    raise ConfigError("Duplicate IOS XR DHCP helper")
                helper_keys.add(key)
            normalized = tuple(
                (item["server-vrf"], item["address"], item.get("giaddr")) for item in helpers
            )
            if (
                row["relay-profile"] in xr_profiles
                and xr_profiles[row["relay-profile"]] != normalized
            ):
                raise ConfigError("Inconsistent helpers for one IOS XR relay profile")
            xr_profiles[row["relay-profile"]] = normalized
        elif profile in HELPER | {"eos", "nxos", "sonic"}:
            allowed = {
                "profile",
                "kind",
                "interface",
                "family",
                "servers",
                "interface-vrf",
                "server-vrf",
                "source-interface",
                "source-address",
            }
            if profile in {"ios", "iosxe", "iosxe_sdwan"}:
                allowed -= {"source-interface", "source-address"}
            if profile == "ios":
                allowed -= {"interface-vrf", "server-vrf"}
            if profile == "iosxe_sdwan":
                allowed -= {"server-vrf"}
            if profile == "nxos":
                allowed -= {"source-address", "interface-vrf"}
                allowed.add("local-guest")
            if profile == "sonic":
                allowed |= {
                    "link-selection",
                    "vrf-selection",
                    "server-id-override",
                    "max-hop-count",
                    "agent-relay-mode",
                }
            if set(row) - allowed:
                raise ConfigError("Unsupported relay attribute for profile")
            _name(row.get("interface"))
            expected_family = 4
            if family != expected_family:
                raise ConfigError("This native relay profile only represents DHCPv4")
            servers = row.get("servers")
            if "local-guest" in row:
                if row["local-guest"] is not True or "servers" in row:
                    raise ConfigError("A local guest is an exclusive DHCP relay target")
                if not re.fullmatch(
                    r"(?:Ethernet[1-9]\d*/[1-9]\d*(?:/[1-9]\d*)?|Vlan[1-9]\d{0,3})",
                    row["interface"],
                ):
                    raise ConfigError("Expected a physical NX-OS interface or SVI for local relay")
                if row["interface"].startswith("Vlan") and int(row["interface"][4:]) > 4094:
                    raise ConfigError("Invalid local relay SVI")
                if "server-vrf" in row:
                    guest_vrfs.add(_name(row["server-vrf"]))
                    if len(guest_vrfs) > 1:
                        raise ConfigError("Only one local DHCP server VRF is supported")
            else:
                if not isinstance(servers, list) or not servers:
                    raise ConfigError("At least one DHCP server is required")
                for address in servers:
                    if _address(address, family) != address:
                        raise ConfigError("Use canonical relay server addresses")
                    if profile == "nxos" and address == "127.0.0.1":
                        raise ConfigError("Review the NX-OS localhost migration before use")
                if len(set(servers)) != len(servers):
                    raise ConfigError("Duplicate DHCP server address")
            for key in ("interface-vrf", "server-vrf", "source-interface"):
                if key in row:
                    _interface_ref(row[key]) if key == "source-interface" else _name(row[key])
            if (
                "source-address" in row
                and _address(row["source-address"], 4) != row["source-address"]
            ):
                raise ConfigError("Use canonical relay source address")
            if profile == "sonic":
                for key in ("link-selection", "vrf-selection", "server-id-override"):
                    if key in row and row[key] not in {"enable", "disable"}:
                        raise ConfigError("Invalid SONiC DHCP relay mode")
                if row.get("server-vrf") and (
                    row.get("vrf-selection") != "enable"
                    or row.get("link-selection") != "enable"
                    or row.get("server-id-override") != "enable"
                ):
                    raise ConfigError(
                        "SONiC server VRF requires selection, link selection and server-ID override"
                    )
                if row.get("link-selection") == "enable" and not row.get("source-interface"):
                    raise ConfigError("SONiC link selection requires a source interface")
                if "max-hop-count" in row and not 1 <= row["max-hop-count"] <= 16:
                    raise ConfigError("SONiC max hop count must be 1 through 16")
                if row.get("agent-relay-mode", "discard") not in {
                    "forward",
                    "discard",
                    "append",
                    "replace",
                }:
                    raise ConfigError("Invalid SONiC relay-agent mode")
            if profile == "iosxe_sdwan":
                service_vrf = row.get("interface-vrf")
                if not is_service_vpn(service_vrf):
                    raise ConfigError("cEdge DHCP helper requires service VPN 1–511 or 513–65530")
        elif profile == "vyos":
            allowed = {
                "profile",
                "kind",
                "interface",
                "family",
                "listen-interface",
                "upstream-interface",
                "servers",
                "hop-count",
                "max-size",
                "disabled",
                "relay-agents-packets",
            }
            if set(row) - allowed or family != 4:
                raise ConfigError("Unsupported VyOS DHCPv4 relay shape")
            if row.get("interface") != "service":
                raise ConfigError("VyOS relay requires its distinct service scope")
            for key in ("listen-interface", "upstream-interface"):
                values = row.get(key)
                if not isinstance(values, list) or not values:
                    raise ConfigError("VyOS relay needs listener and upstream interfaces")
                for value in values:
                    _name(value)
                if len(set(values)) != len(values):
                    raise ConfigError("Duplicate VyOS relay interface")
            if not isinstance(row.get("servers"), list) or not row["servers"]:
                raise ConfigError("VyOS relay needs at least one server")
            for address in row["servers"]:
                _address(address, 4)
            if len(set(row["servers"])) != len(row["servers"]):
                raise ConfigError("Duplicate VyOS relay server")
            if "disabled" in row and row["disabled"] is not True:
                raise ConfigError("VyOS disable is a presence command")
            for key, low, high in (("hop-count", 1, 255), ("max-size", 64, 1400)):
                if key in row and (type(row[key]) is not int or not low <= row[key] <= high):
                    raise ConfigError(f"VyOS {key} must be {low} through {high}")
            if row.get("relay-agents-packets", "forward") not in {
                "append",
                "discard",
                "forward",
                "replace",
            }:
                raise ConfigError("Invalid VyOS existing relay-agent policy")
        identity = (profile, row.get("interface"), family, tuple(row.get("listen-interface", [])))
        if identity in seen:
            raise ConfigError("Duplicate relay scope")
        seen.add(identity)
    global_cfg = model.get("global", {})
    if not isinstance(global_cfg, dict) or set(global_cfg) - {
        "profile",
        "source-interface",
        "smart-relay",
        "ipv6-smart-relay",
    }:
        raise ConfigError("Unsupported relay global configuration")
    if "global" in model:
        if not ({"source-interface", "smart-relay", "ipv6-smart-relay"} & global_cfg.keys()):
            raise ConfigError("Missing DHCP relay global setting")
        if "source-interface" in global_cfg:
            if global_cfg.get("profile") not in ("iosxe", "nxos"):
                raise ConfigError("Global relay source interface is unsupported on this profile")
            _interface_ref(global_cfg["source-interface"])
    relay_selection.validate(model)
    return model


class RelayParser:
    def __init__(self, platform):
        if platform not in PROFILES:
            raise ConfigError("Unsupported DHCP relay profile")
        self.platform = platform
        self.rows = OrderedDict()
        self.active_interface = None
        self.interface_vrf = None
        self.global_source = None
        self.smart_relay = {}
        self.selections = []
        self.interface_sources = {}
        self.feature_dhcp = False
        self.vyos = {"listen-interface": [], "upstream-interface": [], "servers": []}
        self.sonic_rows = OrderedDict()
        self.xr_profiles = OrderedDict()
        self.xr_bindings = OrderedDict()

    def cli(self, statement):
        line, parents = statement.command, statement.parents
        platform = self.platform
        if platform == "iosxr":
            return self._iosxr(statement)
        if platform == "vyos":
            return self._vyos(statement.fields)
        if platform == "sonic":
            return self._sonic(statement)
        if not parents and (m := re.fullmatch(r"interface (\S+)", line)):
            self.active_interface = _name(m[1])
            self.interface_vrf = None
            return False
        if not parents:
            self.active_interface = None
            self.interface_vrf = None
        elif not self.active_interface or parents != (f"interface {self.active_interface}",):
            self.active_interface = None
            self.interface_vrf = None
        if platform == "nxos" and not parents and line == "feature dhcp":
            self.feature_dhcp = True
            return False
        if self.active_interface and parents == (f"interface {self.active_interface}",):
            if m := re.fullmatch(r"vrf forwarding (\S+)", line):
                self.interface_vrf = _name(m[1])
                return False
            if platform == "nxos" and (
                m := re.fullmatch(r"ip dhcp relay source-interface (\S+)", line)
            ):
                self.interface_sources[self.active_interface] = _name(m[1])
                return True
        if (
            not parents
            and platform == "iosxe"
            and (m := re.fullmatch(r"ip dhcp-relay source-interface (.+)", line))
        ):
            if self.global_source:
                raise ConfigError("Conflicting global DHCP relay source interface")
            self.global_source = _interface_ref(m[1])
            return True
        if not parents and (setting := relay_selection.global_command(platform, line)):
            key, enabled = setting
            if key in self.smart_relay:
                raise ConfigError("Duplicate or conflicting DHCP smart-relay command")
            self.smart_relay[key] = enabled
            return True
        if self.active_interface and (
            binding := relay_selection.port_command(platform, self.active_interface, line)
        ):
            self.selections.append(binding)
            return True
        if (
            not parents
            and platform == "nxos"
            and (m := re.fullmatch(r"ip dhcp relay source-interface (\S+)", line))
        ):
            if self.global_source:
                raise ConfigError("Conflicting global DHCP relay source interface")
            self.global_source = _name(m[1])
            return True
        if platform in HELPER and line.startswith("ip forward-protocol "):
            raise ConfigError("Explicit UDP helper protocol policy is outside this profile")
        if self.active_interface is None:
            return False
        if platform in HELPER:
            match = re.fullmatch(r"ip helper-address (?:(?:vrf (\S+) )?)(\d+\.\d+\.\d+\.\d+)", line)
            if not match:
                return False
            if platform == "ios" and match[1]:
                raise ConfigError("VRF-qualified helper is outside classic IOS profile")
            if platform == "iosxe_sdwan" and match[1]:
                raise ConfigError("Explicit helper server VRF is outside cEdge profile")
            row = _record(platform, self.active_interface)
            if self.interface_vrf:
                row["interface-vrf"] = self.interface_vrf
            if match[1]:
                row["server-vrf"] = _name(match[1])
            _server(row, match[2])
            _insert(self.rows, row)
            return True
        if platform == "nxos":
            match = re.fullmatch(
                r"ip dhcp relay address (localhost|\d+\.\d+\.\d+\.\d+)(?: use-vrf (\S+))?", line
            )
            if not match:
                return False
            row = _record(platform, self.active_interface)
            if self.interface_vrf:
                row["interface-vrf"] = self.interface_vrf
            if match[2]:
                row["server-vrf"] = _name(match[2])
            if match[1] == "localhost":
                del row["servers"]
                row["local-guest"] = True
            else:
                _server(row, match[1])
            _insert(self.rows, row)
            return True
        if platform == "eos":
            match = re.fullmatch(
                r"ip helper-address (\d+\.\d+\.\d+\.\d+)(?: vrf (\S+))?(?: source-address (\d+\.\d+\.\d+\.\d+)| source-interface (\S+))?",
                line,
            )
            if not match:
                return False
            row = _record(platform, self.active_interface)
            if self.interface_vrf:
                row["interface-vrf"] = self.interface_vrf
            if match[2]:
                row["server-vrf"] = _name(match[2])
            if match[3]:
                row["source-address"] = _address(match[3])
            if match[4]:
                row["source-interface"] = _name(match[4])
            _server(row, match[1])
            _insert(self.rows, row)
            return True
        return False

    def _iosxr(self, statement):
        """Consume the IOS XR DHCPv4 profile and Ethernet attachment hierarchy."""
        line, parents = statement.command, statement.parents
        if not parents and line == "dhcp ipv4":
            return True
        if parents == ("dhcp ipv4",) and (
            m := re.fullmatch(r"profile ([A-Za-z0-9_.-]{1,64}) relay", line)
        ):
            if m[1] in self.xr_profiles:
                raise ConfigError("Duplicate IOS XR relay profile")
            self.xr_profiles[m[1]] = []
            return True
        if (
            len(parents) == 2
            and parents[0] == "dhcp ipv4"
            and (m := re.fullmatch(r"profile ([A-Za-z0-9_.-]{1,64}) relay", parents[1]))
        ):
            name = m[1]
            if name not in self.xr_profiles:
                return False
            helper = re.fullmatch(
                r"helper-address vrf ([A-Za-z0-9_.-]{1,64}) (\S+)(?: giaddr (\S+))?", line
            )
            if not helper:
                return False
            server = _address(helper[2], 4)
            giaddr = _address(helper[3], 4) if helper[3] else None
            parsed_server = ip_address(server)
            if (
                parsed_server.is_multicast
                or parsed_server.is_unspecified
                or parsed_server.is_loopback
                or server == "255.255.255.255"
            ):
                raise ConfigError("XR DHCP helper address must be unicast")
            item = {"server-vrf": _name(helper[1]), "address": server}
            if giaddr:
                item["giaddr"] = giaddr
            if item in self.xr_profiles[name] or len(self.xr_profiles[name]) >= 16:
                raise ConfigError("Duplicate or excessive XR DHCP helper address")
            self.xr_profiles[name].append(item)
            return True
        if parents == ("dhcp ipv4",) and (
            m := re.fullmatch(
                r"interface ((?:GigabitEthernet|TenGigE|HundredGigE) ?[0-9]+(?:/[0-9]+){3}(?:\.[0-9]+)?) relay profile ([A-Za-z0-9_.-]{1,64})",
                line,
            )
        ):
            interface, name = m.groups()
            interface = _name(interface.replace(" ", ""))
            if interface in self.xr_bindings:
                raise ConfigError("Duplicate XR DHCP relay interface binding")
            self.xr_bindings[interface] = name
            return True
        return False

    def _vyos(self, fields):
        if not fields or fields[0] != "set":
            return False
        if fields[:3] != ("set", "service", "dhcp-relay"):
            return False
        rest = fields[3:]
        if len(rest) == 2 and rest[0] in {"listen-interface", "upstream-interface", "server"}:
            key = {"server": "servers"}.get(rest[0], rest[0])
            value = _address(rest[1], 4) if key == "servers" else _name(rest[1])
            _unique_append(self.vyos[key], value)
            return True
        if rest == ("disable",):
            if "disabled" in self.vyos:
                raise ConfigError("Repeated VyOS DHCP relay disable")
            self.vyos["disabled"] = True
            return True
        if len(rest) == 3 and rest[0] == "relay-options" and rest[1] in self.vyos:
            raise ConfigError("Repeated VyOS DHCP relay option")
        if len(rest) == 3 and rest[0] == "relay-options" and rest[1] in {"hop-count", "max-size"}:
            self.vyos[rest[1]] = _number(rest[2], 255 if rest[1] == "hop-count" else 1400)
            return True
        if rest[:2] == ("relay-options", "relay-agents-packets") and len(rest) == 3:
            if rest[2] not in {"append", "discard", "forward", "replace"}:
                raise ConfigError("Invalid VyOS relay-agent packet policy")
            self.vyos["relay-agents-packets"] = rest[2]
            return True
        return False

    def _sonic(self, statement):
        if statement.parents != ("DHCPV4_RELAY",):
            return False
        name, fields = statement.command, statement.fields
        match = re.fullmatch(r"Vlan([1-9][0-9]{0,3})", name)
        if not match or not 1 <= int(match[1]) <= 4094:
            raise ConfigError("SONiC DHCPv4 relay must be keyed by an existing VLAN")
        allowed = {
            "dhcpv4_servers",
            "server_vrf",
            "source_interface",
            "link_selection",
            "vrf_selection",
            "server_id_override",
            "agent_relay_mode",
            "max_hop_count",
        }
        if set(fields) - allowed:
            raise ConfigError("Unsupported SONiC DHCPV4_RELAY field")
        row = _record("sonic", name)
        raw_servers = fields.get("dhcpv4_servers")
        if isinstance(raw_servers, str):
            servers = raw_servers.split(",")
        elif isinstance(raw_servers, list):
            servers = raw_servers
        else:
            raise ConfigError("SONiC relay servers must be a CONFIG_DB server list")
        for server in servers:
            _server(row, server)
        for source, target in (
            ("server_vrf", "server-vrf"),
            ("source_interface", "source-interface"),
            ("link_selection", "link-selection"),
            ("vrf_selection", "vrf-selection"),
            ("server_id_override", "server-id-override"),
            ("agent_relay_mode", "agent-relay-mode"),
        ):
            if source in fields:
                row[target] = fields[source]
        if "max_hop_count" in fields:
            value = fields["max_hop_count"]
            if (
                isinstance(value, bool)
                or not isinstance(value, (str, int))
                or not str(value).isdigit()
            ):
                raise ConfigError("Invalid SONiC max-hop-count type")
            if str(int(value)) != str(value):
                raise ConfigError("SONiC max-hop-count must be canonical decimal")
            row["max-hop-count"] = int(value)
        _insert(self.sonic_rows, row)
        return True

    def sonic_row(self, table, key, fields):
        """Consume one parsed CONFIG_DB row from the common projection dispatcher."""
        if self.platform != "sonic" or table != "DHCPV4_RELAY":
            return False
        from .native import Statement

        return self._sonic(Statement(1, (table,), key, fields))

    def data(self):
        if self.platform == "iosxr":
            rows = []
            for interface, name in self.xr_bindings.items():
                helpers = self.xr_profiles.get(name)
                if not helpers:
                    raise ConfigError("XR DHCP binding references a missing or empty relay profile")
                rows.append(
                    {
                        "profile": "iosxr",
                        "kind": KIND["iosxr"],
                        "interface": interface,
                        "family": 4,
                        "relay-profile": name,
                        "helpers": list(helpers),
                    }
                )
            if set(self.xr_profiles) - set(self.xr_bindings.values()):
                raise ConfigError("Unbound XR DHCP relay profile is outside this projection")
            return {"relay": rows}
        if self.platform == "vyos":
            if (
                not self.vyos["listen-interface"]
                and not self.vyos["upstream-interface"]
                and not self.vyos["servers"]
                and len(self.vyos) == 3
            ):
                return {"relay": []}
            if (
                not self.vyos["listen-interface"]
                or not self.vyos["upstream-interface"]
                or not self.vyos["servers"]
            ):
                raise ConfigError("VyOS DHCP relay requires listeners, upstreams and server")
            row = {
                "profile": "vyos",
                "kind": KIND["vyos"],
                "interface": "service",
                "family": 4,
                **self.vyos,
            }
            rows = [row]
        elif self.platform == "sonic":
            rows = list(self.sonic_rows.values())
        else:
            rows = list(self.rows.values())
        if self.platform == "nxos" and set(self.interface_sources) - {
            row["interface"] for row in rows
        }:
            raise ConfigError(
                "NX-OS interface relay source requires a relay server on that interface"
            )
        if (
            self.platform == "nxos"
            and (rows or self.smart_relay or self.selections)
            and not self.feature_dhcp
        ):
            raise ConfigError("NX-OS DHCP relay requires feature dhcp")
        if self.platform == "nxos":
            for row in rows:
                if row["interface"] in self.interface_sources:
                    row["source-interface"] = self.interface_sources[row["interface"]]
        result = {"relay": rows}
        if self.selections:
            result["address-selection"] = self.selections
        if self.global_source or self.smart_relay:
            result["global"] = {"profile": self.platform}
            if self.global_source:
                result["global"]["source-interface"] = self.global_source
            result["global"].update(self.smart_relay)
        return validate(result)


def parse(platform, text):
    parser = RelayParser(platform)
    snapshot = inspect(platform, text)
    for statement in snapshot.statements:
        if not parser.cli(statement):
            if not statement.parents and re.fullmatch(r"interface \S+", statement.command):
                continue
            if statement.parents and re.fullmatch(r"vrf forwarding \S+", statement.command):
                continue
            if platform == "nxos" and not statement.parents and statement.command == "feature dhcp":
                continue
            # Standalone relay parsing accepts only relay declarations and the
            # minimal interface context needed to preserve their scope.
            raise ConfigError(f"{platform} DHCP relay statement is outside the profile")
    return parser.data()


def render(platform, model):
    validate(model)
    rows = model.get("relay", [])
    bindings = model.get("address-selection", [])
    if any(row["profile"] != platform for row in [*rows, *bindings]):
        raise ConfigError("Cross-profile relay translation needs an explicit semantic mapping")
    if model.get("global") and model["global"]["profile"] != platform:
        raise ConfigError("Relay source-interface scope cannot move between profiles")
    lines = []
    if platform == "iosxr":
        profiles = OrderedDict()
        for row in rows:
            name = row["relay-profile"]
            helpers = row["helpers"]
            prior = profiles.setdefault(name, helpers)
            if prior != helpers:
                raise ConfigError("Inconsistent helpers for one IOS XR relay profile")
        lines.append("dhcp ipv4")
        for name, helpers in profiles.items():
            lines.append(f" profile {name} relay")
            for helper in helpers:
                line = f"  helper-address vrf {helper['server-vrf']} {helper['address']}"
                if "giaddr" in helper:
                    line += f" giaddr {helper['giaddr']}"
                lines.append(line)
            lines.append(" !")
        for row in rows:
            lines.append(f" interface {row['interface']} relay profile {row['relay-profile']}")
        lines.append("!")
        return "\n".join(lines) + "\n" if rows else ""
    if platform == "vyos":
        for row in rows:
            for interface in row["listen-interface"]:
                lines.append(f"set service dhcp-relay listen-interface {interface}")
            for interface in row["upstream-interface"]:
                lines.append(f"set service dhcp-relay upstream-interface {interface}")
            for server in row["servers"]:
                lines.append(f"set service dhcp-relay server {server}")
            if row.get("disabled"):
                lines.append("set service dhcp-relay disable")
            for key in ("hop-count", "max-size"):
                if key in row:
                    lines.append(f"set service dhcp-relay relay-options {key} {row[key]}")
            if "relay-agents-packets" in row:
                lines.append(
                    f"set service dhcp-relay relay-options relay-agents-packets {row['relay-agents-packets']}"
                )
        return "\n".join(lines) + ("\n" if lines else "")
    if platform == "sonic":
        db = {"DHCPV4_RELAY": {}}
        for row in rows:
            fields = {"dhcpv4_servers": ",".join(row["servers"])}
            names = {
                "server-vrf": "server_vrf",
                "source-interface": "source_interface",
                "link-selection": "link_selection",
                "vrf-selection": "vrf_selection",
                "server-id-override": "server_id_override",
                "agent-relay-mode": "agent_relay_mode",
                "max-hop-count": "max_hop_count",
            }
            for model_name, db_name in names.items():
                if model_name in row:
                    fields[db_name] = (
                        str(row[model_name]) if model_name == "max-hop-count" else row[model_name]
                    )
            db["DHCPV4_RELAY"][row["interface"]] = fields
        return json.dumps(db, indent=2) + "\n"
    if model.get("global"):
        global_cfg = model["global"]
        source = global_cfg.get("source-interface")
        if platform == "nxos":
            if source:
                lines.append(f"ip dhcp relay source-interface {source}")
        elif platform == "iosxe":
            if source:
                lines.append(f"ip dhcp-relay source-interface {source}")
        lines.extend(relay_selection.global_lines(platform, global_cfg))
    selection = {}
    for binding in bindings:
        selection.setdefault(binding["interface"], []).append(
            " " + relay_selection.port_line(binding)
        )
    for row in rows:
        lines.append("interface " + row["interface"])
        if "interface-vrf" in row:
            lines.append(" vrf forwarding " + row["interface-vrf"])
        if platform == "nxos" and "source-interface" in row:
            lines.append(" ip dhcp relay source-interface " + row["source-interface"])
        targets = ("localhost",) if row.get("local-guest") else row["servers"]
        for server in targets:
            if platform in HELPER:
                suffix = ""
                if "server-vrf" in row:
                    suffix = f"vrf {row['server-vrf']} "
                lines.append(f" ip helper-address {suffix}{server}")
            elif platform == "nxos":
                suffix = f" use-vrf {row['server-vrf']}" if "server-vrf" in row else ""
                lines.append(f" ip dhcp relay address {server}{suffix}")
            elif platform == "eos":
                suffix = f" vrf {row['server-vrf']}" if "server-vrf" in row else ""
                if "source-address" in row:
                    suffix += f" source-address {row['source-address']}"
                elif "source-interface" in row:
                    suffix += f" source-interface {row['source-interface']}"
                lines.append(f" ip helper-address {server}{suffix}")
        lines.extend(selection.pop(row["interface"], ()))
        lines.append("!")
    for port, commands in selection.items():
        lines.extend(["interface " + port, *commands, "!"])
    if platform == "nxos" and (
        rows or bindings or set(relay_selection.FAMILIES.values()) & model.get("global", {}).keys()
    ):
        lines.insert(0, "feature dhcp")
    return "\n".join(lines) + ("\n" if lines else "")
