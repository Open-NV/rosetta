"""Profile-bound DHCPv6 relay and server settings.

The supported projection covers interface-scoped destinations, XR profiles,
VyOS's separate listen/upstream service, and SONiC CONFIG_DB DHCP_RELAY rows.
Server options are explicit. The model does not infer client or lease behavior.
"""

from __future__ import annotations

import json
import re
from bisect import bisect_right
from ipaddress import IPv6Network, ip_address

from .dhcp_intervals import interval_index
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


def _managed_ethernet_interface(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"(?:Ethernet|GigabitEthernet|TenGigabitEthernet|FiveGigabitEthernet|TwoGigabitEthernet|TwentyFiveGigE|FortyGigabitEthernet|HundredGigabitEthernet)[0-9]+(?:/[0-9]+){0,3}(?:\.[0-9]+)?",
        value,
    ):
        raise ConfigError("Managed DHCPv6 server requires a supported Ethernet interface")
    return value


def _nxos_source(value):
    """Keep the source distinct from the next hop or outgoing interface."""
    if not isinstance(value, str):
        raise ConfigError("Invalid NX-OS DHCPv6 source interface")
    match = re.fullmatch(
        r"(loopback|ethernet|port-channel|vlan) ?(0|[1-9][0-9]{0,3}(?:/[1-9][0-9]{0,2}){0,2})",
        value,
        re.IGNORECASE | re.ASCII,
    )
    if match:
        kind, number = match[1].lower(), match[2]
        if kind == "ethernet" and "/" in number:
            return "Ethernet" + number
        if "/" not in number:
            if kind == "loopback" and int(number) <= 1023:
                return "Loopback" + number
            if kind == "vlan" and 1 <= int(number) <= 4094:
                return "Vlan" + number
            if kind == "port-channel" and 1 <= int(number) <= 4096:
                return "port-channel" + number
    raise ConfigError("Unsupported NX-OS DHCPv6 source interface")


def _source_line(value):
    return "ipv6 dhcp relay source-interface " + re.sub(r"^([A-Za-z-]+)", r"\1 ", value).lower()


class Projection:
    def __init__(self, platform):
        self.platform = platform
        self.rows = {}
        self.options = {}
        self.profiles = {}
        self.bindings = {}
        self.xr_active = False
        self.server_pools = {}
        self.server_bindings = {}
        self.managed_interface_vrfs = {}
        self.local_pools = []
        self.global_dns = []
        self.nxos_source = None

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
        if (
            self.platform == "iosxe_sdwan"
            and len(parents) == 1
            and parents[0].startswith("interface ")
        ):
            if m := re.fullmatch(r"vrf forwarding (\S+)", line):
                interface = _interface(parents[0][10:])
                if interface in self.managed_interface_vrfs:
                    raise ConfigError("Duplicate managed DHCPv6 interface VPN")
                self.managed_interface_vrfs[interface] = m[1]
                return False
        if self.platform in {"ios", "iosxe", "iosxe_sdwan"}:
            if (
                self.platform in {"ios", "iosxe"}
                and not parents
                and (m := re.fullmatch(r"ipv6 local pool (\S+) (\S+) ([0-9]{1,3})", line))
            ):
                self.local_pools.append(
                    {
                        "name": _pool_name(m[1]),
                        "prefix": _prefix(m[2].lower()),
                        "delegated-length": int(m[3]),
                    }
                )
                return True
            if not parents and (m := re.fullmatch(r"ipv6 dhcp pool (\S+)", line)):
                name = _interface(m[1])
                if name in self.server_pools:
                    raise ConfigError("Duplicate DHCPv6 server pool")
                self.server_pools[name] = {"profile": self.platform, "name": name, "dns-server": []}
                return True
            if parents and len(parents) == 1 and parents[0].startswith("ipv6 dhcp pool "):
                name = parents[0][15:]
                if name not in self.server_pools:
                    return False
                pool = self.server_pools[name]
                if self.platform in {"ios", "iosxe"} and line.startswith("prefix-delegation "):
                    _parse_delegation(pool, line)
                    return True
                if m := re.fullmatch(r"dns-server (\S+)", line):
                    value = _address(m[1])
                    if value in pool["dns-server"]:
                        raise ConfigError("Duplicate DHCPv6 DNS server")
                    pool["dns-server"].append(value)
                    return True
                if m := re.fullmatch(r"domain-name (\S+)", line):
                    if "domain-name" in pool or not re.fullmatch(r"[A-Za-z0-9.-]{1,253}", m[1]):
                        raise ConfigError("Invalid or duplicate DHCPv6 domain name")
                    pool["domain-name"] = m[1]
                    return True
                if m := re.fullmatch(
                    r"address prefix (\S+)(?: lifetime (infinite|[0-9]{1,10} [0-9]{1,10}))?", line
                ):
                    prefix = {"prefix": _prefix(m[1])}
                    if m[2] == "infinite":
                        prefix["infinite"] = True
                    elif m[2]:
                        prefix["valid-lifetime"], prefix["preferred-lifetime"] = map(
                            int, m[2].split()
                        )
                    pool.setdefault("address-prefix", []).append(prefix)
                    pool["mode"] = "stateful"
                    return True
                return False
            if len(parents) == 1 and parents[0].startswith("interface "):
                if m := re.fullmatch(r"ipv6 dhcp server (\S+)", line):
                    name = _interface(m[1])
                    interface = _interface(parents[0][10:])
                    if interface in self.server_bindings:
                        raise ConfigError("Duplicate DHCPv6 server interface binding")
                    self.server_bindings[interface] = name
                    return True
        if self.platform == "eos":
            if parents == ("dhcp server",):
                if m := re.fullmatch(r"dns server ipv6 (\S+(?: \S+)?)", line):
                    if self.global_dns:
                        raise ConfigError("Duplicate global IPv6 DNS option")
                    self.global_dns = [_address(value) for value in m[1].split()]
                    return True
                if line.startswith("subnet ") and ":" in line:
                    prefix = _prefix(line[7:])
                    if prefix in self.server_pools:
                        raise ConfigError("Duplicate EOS DHCPv6 subnet")
                    self.server_pools[prefix] = {
                        "profile": "eos",
                        "name": prefix,
                        "mode": "subnet",
                        "dns-server": [],
                    }
                    return True
            if (
                len(parents) == 2
                and parents[0] == "dhcp server"
                and parents[1].startswith("subnet ")
            ):
                pool = self.server_pools.get(parents[1][7:])
                if pool is not None and (m := re.fullmatch(r"dns server (\S+(?: \S+)?)", line)):
                    if pool["dns-server"]:
                        raise ConfigError("Duplicate subnet IPv6 DNS option")
                    pool["dns-server"] = [_address(value) for value in m[1].split()]
                    return True
        if self.platform == "nxos" and (
            m := re.fullmatch(r"ipv6 dhcp relay source-interface (.+)", line)
        ):
            source = _nxos_source(m[1])
            if not parents:
                if self.nxos_source is not None:
                    raise ConfigError("Duplicate NX-OS global DHCPv6 source")
                self.nxos_source = source
                return True
            if len(parents) == 1 and parents[0].startswith("interface "):
                row = self._row(parents[0][10:])
                if "source-interface" in row:
                    raise ConfigError("Duplicate interface DHCPv6 relay source")
                row["source-interface"] = source
                return True
            return False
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
            interface = _interface(tail[1])
            value = _address(tail[3])
            # VyOS accepts the address leaf below listen-interface as a
            # complete listener declaration. Preserve the interface in the
            # projected listener set even when the bare parent is omitted.
            listeners = row.setdefault("listen-interface", [])
            if interface not in listeners:
                listeners.append(interface)
            addresses = row.setdefault("listen-address", [])
            if any(item["interface"] == interface for item in addresses):
                raise ConfigError("Duplicate DHCPv6 listen-interface address")
            addresses.append({"interface": interface, "address": value})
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
        if (
            not self.rows
            and not self.server_pools
            and not self.server_bindings
            and not self.local_pools
            and not self.global_dns
            and self.nxos_source is None
        ):
            return None
        model = {}
        if self.nxos_source is not None:
            model["nxos-source-interface"] = self.nxos_source
        if self.rows:
            model["relay"] = list(self.rows.values())
        pools = [dict(row) for row in self.server_pools.values()]
        by_name = {p["name"]: p for p in pools}
        for interface, name in self.server_bindings.items():
            if name not in by_name:
                raise ConfigError("DHCPv6 interface binding references an unknown pool")
            if (self.platform, interface) in self.rows:
                raise ConfigError("DHCPv6 relay and server cannot share a client interface")
            pool = by_name[name]
            pool.setdefault("interfaces", []).append(interface)
            if self.platform == "iosxe_sdwan":
                _managed_ethernet_interface(interface)
                vrf = self.managed_interface_vrfs.get(interface)
                if not is_service_vpn(vrf):
                    raise ConfigError("Managed DHCPv6 server binding requires a service VPN")
                if "service-vpn" in pool and pool["service-vpn"] != vrf:
                    raise ConfigError("A managed DHCPv6 pool cannot span service VPNs")
                pool["service-vpn"] = vrf
        if pools:
            model["server-pool"] = pools
        if self.local_pools:
            model["local-pool"] = self.local_pools
        if self.global_dns:
            model["eos-global-dns-server"] = self.global_dns
        validate(model)
        return model


def _prefix(value):
    try:
        if not isinstance(value, str) or "%" in value or "/" not in value:
            raise ValueError
        network = IPv6Network(value, strict=True)
        if (
            str(network) != value
            or network.network_address.is_multicast
            or network.network_address.is_link_local
            or network.network_address.is_unspecified
        ):
            raise ValueError
        return value
    except ValueError:
        raise ConfigError("Expected canonical unicast DHCPv6 prefix") from None


def _pool_name(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,63}", value):
        raise ConfigError("Invalid DHCPv6 pool name")
    return value


def _pd_network(value):
    network = IPv6Network(_prefix(value))
    if network.network_address.is_loopback or network.network_address.ipv4_mapped is not None:
        raise ConfigError("Invalid DHCPv6 delegated prefix")
    return network


def _parse_delegation(pool, line):
    named = re.fullmatch(r"prefix-delegation pool (\S+)(?: lifetime (\S+) (\S+))?", line)
    if named:
        if "prefix-delegation" in pool:
            raise ConfigError("Duplicate delegation in DHCPv6 pool")
        entry = pool["prefix-delegation"] = {"local-pool": _pool_name(named[1])}
        valid, preferred = named[2], named[3]
    else:
        manual = re.fullmatch(
            r"prefix-delegation (\S+) ([0-9A-Fa-f]+)(?: iaid ([0-9A-Fa-f]{1,8}))?"
            r"(?: lifetime (\S+) (\S+))?",
            line,
        )
        if not manual:
            raise ConfigError("Unsupported DHCPv6 prefix delegation")
        entry = {"prefix": _prefix(manual[1].lower()), "client-duid": manual[2].lower()}
        if manual[3] is not None:
            # The CLI field is hexadecimal even when it contains only digits.
            entry["iaid"] = int(manual[3], 16)
        pool.setdefault("static-delegation", []).append(entry)
        valid, preferred = manual[4], manual[5]
    if valid is not None:
        for name, value in (("valid-lifetime", valid), ("preferred-lifetime", preferred)):
            if value == "infinite":
                entry[name] = value
            elif re.fullmatch(r"[0-9]{1,10}", value):
                entry[name] = int(value)
            else:
                raise ConfigError("Invalid DHCPv6 delegation lifetime")
    pool["mode"] = "stateful"


def _check_lifetimes(entry, required):
    if set(entry) == required:
        return
    if set(entry) != required | {"valid-lifetime", "preferred-lifetime"}:
        raise ConfigError("Invalid DHCPv6 delegation fields or missing lifetime")
    valid, preferred = entry["valid-lifetime"], entry["preferred-lifetime"]
    for seconds in (valid, preferred):
        if seconds != "infinite" and (type(seconds) is not int or not 60 <= seconds <= 0xFFFFFFFF):
            raise ConfigError("Invalid DHCPv6 delegation lifetime")
    if valid != "infinite" and (preferred == "infinite" or preferred > valid):
        raise ConfigError("Preferred DHCPv6 lifetime exceeds valid lifetime")


def _check_static(entries, networks):
    if not isinstance(entries, list) or not entries:
        raise ConfigError("Expected static DHCPv6 delegations")
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("client-duid"), str):
            raise ConfigError("Expected a DHCPv6 client identifier")
        # The DUID is opaque. Retain leading zeros and do not interpret it as a MAC.
        if not re.fullmatch(r"(?:[0-9a-f]{2}){3,130}", entry["client-duid"]):
            raise ConfigError("Invalid DHCPv6 client identifier")
        fields = {"prefix", "client-duid"}
        if "iaid" in entry:
            if type(entry["iaid"]) is not int or not 0 <= entry["iaid"] <= 0xFFFFFFFF:
                raise ConfigError("Invalid DHCPv6 identity association")
            fields.add("iaid")
        _check_lifetimes(entry, fields)
        networks.append(_pd_network(entry["prefix"]))


def _pd_lifetime(entry):
    if "valid-lifetime" not in entry:
        return ""
    return f" lifetime {entry['valid-lifetime']} {entry['preferred-lifetime']}"


def _dns(values):
    if not isinstance(values, list) or len(values) > 2:
        raise ConfigError("Expected at most two DHCPv6 DNS addresses")
    if len({_address(value) for value in values}) != len(values):
        raise ConfigError("Duplicate DHCPv6 DNS addresses")


def validate(model):
    if (
        not isinstance(model, dict)
        or set(model)
        - {"relay", "server-pool", "eos-global-dns-server", "local-pool", "nxos-source-interface"}
        or not model
    ):
        raise ConfigError("Expected DHCPv6 model")
    profiles_in_use = set()
    if "nxos-source-interface" in model:
        source = model["nxos-source-interface"]
        if _nxos_source(source) != source:
            raise ConfigError("Expected canonical NX-OS global DHCPv6 relay source")
        profiles_in_use.add("nxos")
    assigned = set()
    local_names = set()
    networks = []
    addresses = []
    if "local-pool" in model:
        local = model["local-pool"]
        if not isinstance(local, list) or not local:
            raise ConfigError("Expected local prefix pools")
        for item in local:
            if not isinstance(item, dict) or set(item) != {"name", "prefix", "delegated-length"}:
                raise ConfigError("Invalid local IPv6 pool")
            name = _pool_name(item["name"])
            network = _pd_network(item["prefix"])
            length = item["delegated-length"]
            if (
                name in local_names
                or type(length) is not int
                or not network.prefixlen < length <= 128
            ):
                raise ConfigError("Duplicate pool or invalid delegated prefix length")
            local_names.add(name)
            networks.append(network)
    delegated = set()
    if "eos-global-dns-server" in model:
        _dns(model["eos-global-dns-server"])
        if not model["eos-global-dns-server"]:
            raise ConfigError("Expected a global DNS address")
        profiles_in_use.add("eos")
    if "server-pool" in model:
        pools = model["server-pool"]
        if not isinstance(pools, list) or not pools:
            raise ConfigError("DHCPv6 server-pool must be a nonempty list")
        seen_pools = set()
        for row in pools:
            required = {"profile", "name", "dns-server"}
            if (
                not isinstance(row, dict)
                or not required <= row.keys()
                or row["profile"] not in ("ios", "iosxe", "iosxe_sdwan", "eos")
            ):
                raise ConfigError("Invalid DHCPv6 server pool")
            profiles_in_use.add(row["profile"])
            dns = row["dns-server"]
            _dns(dns)
            name = row["name"]
            if row["profile"] == "eos":
                _prefix(name)
                if set(row) != required | {"mode"} or row["mode"] != "subnet" or not dns:
                    raise ConfigError("Expected EOS subnet DNS addresses")
            else:
                _interface(name)
                if (
                    set(row)
                    - required
                    - {
                        "mode",
                        "domain-name",
                        "address-prefix",
                        "interfaces",
                        "prefix-delegation",
                        "static-delegation",
                        "service-vpn",
                    }
                ):
                    raise ConfigError("Unsupported DHCPv6 server-pool attribute")
                if "domain-name" in row:
                    domain = row["domain-name"]
                    if (
                        not isinstance(domain, str)
                        or len(domain) > 253
                        or any(
                            not re.fullmatch(
                                r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", label
                            )
                            for label in domain.split(".")
                        )
                    ):
                        raise ConfigError("Invalid DHCPv6 domain name")
                if row["profile"] == "iosxe_sdwan":
                    if row.keys() & {"prefix-delegation", "static-delegation"}:
                        raise ConfigError(
                            "Managed DHCPv6 prefix delegation is outside this projection"
                        )
                    if "service-vpn" not in row or not is_service_vpn(row["service-vpn"]):
                        raise ConfigError("Managed DHCPv6 pool requires a service VPN association")
                    if "interfaces" not in row:
                        raise ConfigError("Managed DHCPv6 pool requires an interface binding")
                    for interface in row["interfaces"]:
                        _managed_ethernet_interface(interface)
                elif "service-vpn" in row:
                    raise ConfigError("Service VPN association is managed-profile-only")
                has_pd = bool(row.keys() & {"prefix-delegation", "static-delegation"})
                if has_pd and row.get("mode") != "stateful":
                    raise ConfigError("Prefix delegation requires a stateful DHCPv6 server")
                if "prefix-delegation" in row:
                    pd = row["prefix-delegation"]
                    if not isinstance(pd, dict):
                        raise ConfigError("Invalid DHCPv6 prefix delegation")
                    _check_lifetimes(pd, {"local-pool"})
                    pool = _pool_name(pd["local-pool"])
                    if pool not in local_names:
                        raise ConfigError("Unresolved local prefix pool")
                    delegated.add(pool)
                if "static-delegation" in row:
                    _check_static(row["static-delegation"], networks)
                if "address-prefix" in row:
                    prefixes = row["address-prefix"]
                    if (
                        row.get("mode") != "stateful"
                        or not isinstance(prefixes, list)
                        or not prefixes
                    ):
                        raise ConfigError("Invalid DHCPv6 address prefix list")
                    seen = set()
                    for entry in prefixes:
                        if not isinstance(entry, dict) or "prefix" not in entry:
                            raise ConfigError("Invalid DHCPv6 address prefix")
                        network = _prefix(entry["prefix"])
                        if network in seen:
                            raise ConfigError("Duplicate DHCPv6 address prefix")
                        seen.add(network)
                        addresses.append(IPv6Network(network))
                        if set(entry) == {"prefix"}:
                            continue
                        if set(entry) == {"prefix", "infinite"} and entry["infinite"] is True:
                            continue
                        if set(entry) != {"prefix", "valid-lifetime", "preferred-lifetime"}:
                            raise ConfigError("Invalid DHCPv6 prefix lifetime shape")
                        valid, preferred = entry["valid-lifetime"], entry["preferred-lifetime"]
                        if (
                            type(valid) is not int
                            or type(preferred) is not int
                            or not 0 < preferred <= valid <= 0xFFFFFFFF
                        ):
                            raise ConfigError("Invalid DHCPv6 prefix lifetimes")
                elif not has_pd and ("mode" in row or (not dns and "domain-name" not in row)):
                    raise ConfigError("Expected DHCPv6 information options")
                if "interfaces" in row:
                    if not isinstance(row["interfaces"], list) or not row["interfaces"]:
                        raise ConfigError("Expected pool bindings")
                    for interface in row["interfaces"]:
                        if _interface(interface) in assigned:
                            raise ConfigError("Duplicate DHCPv6 pool binding")
                        assigned.add(interface)
            if name in seen_pools:
                raise ConfigError("Duplicate DHCPv6 server pool")
            seen_pools.add(name)
    if networks:
        networks.sort()
        if any(a.overlaps(b) for a, b in zip(networks, networks[1:])):
            raise ConfigError("Overlapping DHCPv6 prefix delegations")
        if addresses:
            # Disjoint ranges have increasing ends. Only the last delegation
            # starting before the address range ends needs an overlap check.
            starts, ends = interval_index(
                (int(n.network_address), int(n.broadcast_address)) for n in networks
            )
            for address in addresses:
                pos = bisect_right(starts, int(address.broadcast_address)) - 1
                if pos >= 0 and ends[pos] >= int(address.network_address):
                    raise ConfigError("DHCPv6 delegation overlaps an address prefix")
    if local_names != delegated:
        raise ConfigError("The DHCPv6 projection requires a delegation for every local pool")
    if len(profiles_in_use) > 1:
        raise ConfigError("Mixed DHCPv6 server profiles")
    if "relay" not in model:
        return model
    if not isinstance(model["relay"], list) or not model["relay"]:
        raise ConfigError("Expected nonempty DHCPv6 relay model")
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
        if profiles_in_use and (
            profile not in profiles_in_use or _interface(row.get("interface")) in assigned
        ):
            raise ConfigError("Incompatible DHCPv6 relay and server configuration")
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
            if profile == "nxos" and "source-interface" in row:
                allowed.add("source-interface")
                if _nxos_source(row["source-interface"]) != row["source-interface"]:
                    raise ConfigError("Expected canonical NX-OS DHCPv6 relay source")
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
    rows = model.get("relay", [])
    pools = model.get("server-pool", [])
    if pools or "eos-global-dns-server" in model:
        if ("eos-global-dns-server" in model and platform != "eos") or any(
            row["profile"] != platform for row in pools
        ):
            raise ConfigError("DHCPv6 server-pool profile cannot be translated across platforms")
        lines = []
        if platform == "eos":
            lines.append("dhcp server")
            if "eos-global-dns-server" in model:
                lines.append("   dns server ipv6 " + " ".join(model["eos-global-dns-server"]))
            for row in pools:
                lines.append(f"   subnet {row['name']}")
                lines.append("      dns server " + " ".join(row["dns-server"]))
        else:
            for local in model.get("local-pool", []):
                lines.append(
                    f"ipv6 local pool {local['name']} {local['prefix']} {local['delegated-length']}"
                )
            for row in pools:
                lines.append(f"ipv6 dhcp pool {row['name']}")
                if "prefix-delegation" in row:
                    pd = row["prefix-delegation"]
                    lines.append(f" prefix-delegation pool {pd['local-pool']}" + _pd_lifetime(pd))
                for entry in row.get("static-delegation", []):
                    line = f" prefix-delegation {entry['prefix']} {entry['client-duid']}"
                    if "iaid" in entry:
                        line += f" iaid {entry['iaid']:08X}"
                    lines.append(line + _pd_lifetime(entry))
                for entry in row.get("address-prefix", []):
                    line = " address prefix " + entry["prefix"]
                    if entry.get("infinite"):
                        line += " lifetime infinite"
                    elif "valid-lifetime" in entry:
                        line += f" lifetime {entry['valid-lifetime']} {entry['preferred-lifetime']}"
                    lines.append(line)
                for value in row["dns-server"]:
                    lines.append(" dns-server " + value)
                if "domain-name" in row:
                    lines.append(" domain-name " + row["domain-name"])
            for row in pools:
                for interface in row.get("interfaces", []):
                    lines.extend([f"interface {interface}", f" ipv6 dhcp server {row['name']}"])
        pool_native = "".join(line + "\n" for line in lines)
    else:
        pool_native = ""
    if "nxos-source-interface" in model:
        if platform != "nxos":
            raise ConfigError("Global DHCPv6 relay source requires NX-OS")
        pool_native = _source_line(model["nxos-source-interface"]) + "\n"
    if not rows:
        return pool_native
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
        if "source-interface" in row:
            lines.append(" " + _source_line(row["source-interface"]))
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
    return pool_native + "".join(line + "\n" for line in lines)
