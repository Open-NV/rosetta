"""Validated YANG candidate, independent of a source device or a live connection."""

from __future__ import annotations

import re
from copy import deepcopy
from decimal import DecimalException
from functools import lru_cache
from ipaddress import ip_address, ip_interface, ip_network
from pathlib import Path

from yangson.datamodel import DataModel
from yangson.enumerations import ContentType
from yangson.exceptions import YangsonException
from yangson.schemanode import ListNode

ROOT = "opennv-rosetta:device"
PLATFORMS = ("ios", "iosxe", "iosxe_sdwan", "nxos", "iosxr", "eos", "sonic", "vyos")


class ConfigError(ValueError):
    """Invalid, ambiguous or unsupported data. Diagnostics omit raw configuration."""


def validate_ntp_ptp(system):
    """Check the constrained NTP-over-PTP options shared by VyOS validation."""
    if "ntp-ptp" in system and system["ntp-ptp"] is not True:
        raise ConfigError("NTP over PTP enablement must be explicitly true")
    if "ntp-ptp-port" in system and (
        type(system["ntp-ptp-port"]) is not int or not 1 <= system["ntp-ptp-port"] <= 65535
    ):
        raise ConfigError("NTP over PTP port is outside the valid range")
    if "ntp-ptp-port" in system and "ntp-ptp" not in system:
        raise ConfigError("NTP over PTP port requires NTP over PTP enablement")
    for options in system.get("ntp-options", []):
        config = options.get("config", {})
        if "ptp" in config and (config["ptp"] is not True or "ntp-ptp" not in system):
            raise ConfigError("An NTP server PTP option requires NTP over PTP enablement")


_NON_ETHERNET_INTERFACE = re.compile(
    r"(?i)(?:serial|async|bri|isdn|atm|pos|sonet|hssi|dialer|"
    r"multilink|cellular|wireless|wlan|wifi|wwan|dot11radio|"
    r"adsl|vdsl|dsl|pppoe|ppp|t1|e1|hdlc|frame[-_ ]?relay|synchronous)"
    r"(?:[0-9./:-].*|$)"
)
_NON_ETHERNET_ABBREVIATION = re.compile(
    r"(?i)(?:s|se|ser|seri|seria|d|di|dia|dial|diale|at|as|asy|asyn)[0-9](?:[0-9./:-].*|$)"
)
_ETHERNET_SHORT_NAME = re.compile(r"(?i)e1(?:/[0-9]+)*(?:\.[0-9]+)?")


def validate_data_interface_name(name):
    """Reject known legacy non-Ethernet data interfaces in modeled references.

    Virtual interfaces, management interfaces, and console port identifiers are
    intentionally outside this physical-media denylist.
    """
    if not isinstance(name, str):
        raise ConfigError("Unsupported non-Ethernet data interface")
    if not _ETHERNET_SHORT_NAME.fullmatch(name) and (
        _NON_ETHERNET_INTERFACE.fullmatch(name) or _NON_ETHERNET_ABBREVIATION.fullmatch(name)
    ):
        raise ConfigError("Unsupported non-Ethernet data interface")
    return name


def validate_interface_references(value):
    """Check data-interface references, including named list keys and leaf-lists."""
    if isinstance(value, dict):
        if value.get("target-kind") == "interface" and isinstance(value.get("target"), str):
            # QoS bindings encode their interface in a generic `target` leaf.
            validate_data_interface_name(value["target"])
        for key, child in value.items():
            if (
                key
                in {
                    "interface",
                    "ospfv3-link",
                    "transport",
                    "tloc-extension",
                    "bind",
                    "eigrp-passive",
                    "connect-source",
                    "bind-source",
                    "mdt-source",
                    "update-source",
                    "source-port",
                    "destination-port",
                }
                or key.endswith(("-interface", "-interfaces"))
                or (key == "next-hop" and value.get("via") == "interface")
            ):
                if isinstance(child, str):
                    validate_data_interface_name(child)
                elif isinstance(child, list):
                    for entry in child:
                        if isinstance(entry, str):
                            validate_data_interface_name(entry)
                        elif isinstance(entry, dict) and "name" in entry:
                            validate_data_interface_name(entry["name"])
            if isinstance(child, (list, dict)):
                validate_interface_references(child)
    elif isinstance(value, list):
        for child in value:
            validate_interface_references(child)


@lru_cache(maxsize=1)
def datamodel():
    folder = Path(__file__).with_name("yang")
    return DataModel.from_file(str(folder / "library.json"), [str(folder)])


def ip(value, kind="host", family=None):
    try:
        if not isinstance(value, str) or "%" in value:
            raise ValueError
        if kind in {"network", "interface"}:
            _, sep, mask = value.partition("/")
            if not sep:
                raise ValueError
            # ipaddress also accepts inverse masks. Native address and
            # routing statements here require ordinary subnet masks.
            if "." in mask and mask != str(ip_network("0.0.0.0/" + mask).netmask):
                raise ValueError
        obj = {"host": ip_address, "interface": ip_interface, "network": ip_network}[kind](value)
        if family and obj.version != family:
            raise ValueError
        return str(obj)
    except (ValueError, TypeError):
        raise ConfigError(f"Invalid {kind} IP value") from None


def text_value(value):
    if not isinstance(value, str) or not value or value.strip() != value or not value.isprintable():
        raise ConfigError("Expected single-line text without surrounding whitespace")
    if any(c in value for c in [";", "|", "\\", "\x00", "`", "$", '"', "'"]):
        raise ConfigError("Unsupported control or quoting syntax")
    return value


_IOS_GUARD_PORT = r"(?:Ethernet|FastEthernet|GigabitEthernet|TenGigabitEthernet|FortyGigabitEthernet|HundredGigE)[0-9]+(?:/[0-9]+){0,3}"
_GUARD_PORTS = {
    "ios": _IOS_GUARD_PORT,
    "iosxe": _IOS_GUARD_PORT,
    "nxos": r"Ethernet[1-9][0-9]*/[1-9][0-9]*(?:/[1-9][0-9]*)?",
    "eos": r"Ethernet[1-9][0-9]*(?:/[1-9][0-9]*){0,2}",
}


def _validate_port_guards(name, cfg, defaults_profile=None):
    guard = cfg.get("stp-guard", {})
    profiles = {
        cfg[key]["profile"]
        for key in ("stp-guard", "ios-bpdu-guard", "stp-bpdu-filter", "stp-edge-mode")
        if key in cfg
    }
    if "nxos-bpdu-guard" in cfg:
        profiles.add("nxos")
    if {"eos-portfast", "eos-bpdu-guard"} & cfg.keys():
        profiles.add("eos")
    if defaults_profile is not None:
        profiles.add(defaults_profile)
    if len(profiles) != 1 or "managed-switching" in cfg:
        raise ConfigError("Conflicting spanning-tree guard profiles")
    profile = profiles.pop()
    # cEOS omits the default mode on an access port. Preserve the omission
    # here. OpenConfig export requires explicit mode or switchport evidence.
    omitted = profile == "eos" and "mode" not in cfg and "access-vlan" in cfg
    if (
        not re.fullmatch(_GUARD_PORTS[profile], name)
        or (not omitted and cfg.get("mode") not in {"access", "trunk"})
        or "channel-group" in cfg
        or (profile == "eos" and "edge-port" in cfg)
    ):
        raise ConfigError("STP guard requires a physical Ethernet access or trunk port")
    form = cfg.get("stp-edge-mode", {}).get("form")
    if form:
        supported = {
            "ios": {"trunk", "disable"},
            "iosxe": {"edge", "edge-trunk", "trunk"},
            "nxos": {"trunk"},
        }
        required_mode = "trunk" if form.endswith("trunk") else "access"
        if form not in supported[profile] or cfg["mode"] != required_mode:
            raise ConfigError("Spanning-tree edge setting does not match the port mode or platform")
    if guard.get("mode") == "loop" and (
        cfg.get("edge-port")
        or form not in {None, "disable"}
        or cfg.get("eos-portfast") in {"enabled", "edge"}
    ):
        raise ConfigError("Loop guard cannot be configured on an edge port")


def _validate_static_exit(route, ports):
    name = route["exit-interface"]
    parent, dot, unit = name.partition(".")
    # YANG restricts the accepted Ethernet names and forbids an empty unit.
    if (dot and int(unit) > 4294967295) or (parent.startswith("Vlan") and int(parent[4:]) > 4094):
        raise ConfigError("Invalid routed Ethernet unit")
    gateway = ip_address(route["next-hop"])
    if gateway.is_multicast or gateway.is_loopback or gateway.is_reserved or not int(gateway) >> 24:
        raise ConfigError("Expected a unicast IPv4 Ethernet next hop")
    port = ports.get(name)
    if port is not None:
        lookup = None if route.get("global") else route.get("vrf")
        if (
            port.get("routed") is False
            or {"mode", "channel-group"} & port.keys()
            or port.get("vrf") != lookup
        ):
            raise ConfigError("Static route requires a routed port in the next-hop table")


def validate(candidate):
    """Reject unknown leaves, invalid keys and unrepresentable native values before rendering."""
    if (
        not isinstance(candidate, dict)
        or set(candidate) != {ROOT}
        or not isinstance(candidate[ROOT], dict)
    ):
        raise ConfigError(f"Expected one {ROOT} object")
    try:
        node = datamodel().from_raw(deepcopy(candidate))
        node.validate(ctype=ContentType.config)
        raw = node.raw_value()
    except (
        YangsonException,
        DecimalException,
        TypeError,
        AttributeError,
        KeyError,
        ValueError,
        IndexError,
    ):
        raise ConfigError("Invalid opennv-rosetta YANG data") from None
    if raw != candidate:
        raise ConfigError("Candidate changed during YANG decoding")
    device = raw[ROOT]
    validate_interface_references(device)
    from . import archive, eem, file_services, nxos_fabric, vyos_files, vyos_qinq

    nxos_fabric.validate_device(device)
    from . import vyos_mac_learning

    if vyos_mac_learning.KEY in device:
        vyos_mac_learning.validate(device[vyos_mac_learning.KEY])

    if "config-archive" in device:
        archive.validate(device["config-archive"])
    if "eem-applet" in device:
        eem.validate(device["eem-applet"])
    if "file-services" in device:
        if "vyos-files" in device:
            raise ConfigError("Incompatible file-service profiles")
        file_services.validate(device["file-services"])
    if "vyos-files" in device:
        vyos_files.validate(device["vyos-files"])
    vyos_qinq.validate_device(device)
    if management_apis := device.get("management-apis"):
        from . import netconf

        netconf.validate(management_apis)
        if "nxapi-https-port" in management_apis and "nxapi" not in device.get("system", {}).get(
            "config", {}
        ).get("nxos-feature", []):
            raise ConfigError("NX-API HTTPS port requires the NX-API feature")
    from . import (
        address_client,
        catalyst_access,
        dot1x,
        eos_tracking,
        ethernet,
        icmp,
        lacp,
        managed_switching,
        pbr,
        port_isolation,
        port_security,
        sdwan_bootstrap,
        storm_control,
        urpf,
        vpn,
        xr_bundle,
        xr_etree,
        xr_services,
    )

    xr_bundle.validate_interfaces(device.get("interfaces", {}).get("interface", []))
    system = device.get("system", {}).get("config", {})
    defaults_profile = system.get("stp-edge-defaults", {}).get("profile")
    ethernet_settings = system.get("ethernet", {})
    if any(k.startswith(("bpduguard-", "recovery-interval")) for k in ethernet_settings):
        recovery_profile = ethernet_settings["profile"]
        if defaults_profile is not None and defaults_profile != recovery_profile:
            raise ConfigError("BPDU recovery and global STP defaults require the same profile")
        defaults_profile = recovery_profile
    if defaults_profile is not None and (
        ("eos-spanning-tree" in system and defaults_profile != "eos")
        or (
            {"spanning-tree-mode", "vlan-priority", "campus-switching"} & system.keys()
            and defaults_profile == "eos"
        )
        or "managed-switching" in system
    ):
        raise ConfigError("Global STP edge defaults conflict with the switch profile")
    address_client.validate(device)
    icmp.validate(system, device.get("interfaces", {}).get("interface", []))
    eos_tracking.validate(system)
    from . import sonic_resolver

    sonic_resolver.validate(system)
    if device.get("telemetry", {}).get("nxos-subscription") and "telemetry" not in system.get(
        "nxos-feature", []
    ):
        raise ConfigError("NX-OS subscriptions require feature telemetry")
    if "eos-global" in device.get("macsec", {}):
        from .macsec import validate_eos_global

        validate_eos_global(device["macsec"]["eos-global"])
    ethernet.validate(system, device.get("interfaces", {}).get("interface", []))
    managed_switching.validate(
        system,
        device.get("interfaces", {}).get("interface", []),
        device.get("vlans", {}).get("vlan", []),
    )
    if "static-fdb" in device:
        from . import static_fdb

        profile, entries = static_fdb.from_candidate(device["static-fdb"])
        if profile not in PLATFORMS:
            raise ConfigError("Invalid static FDB profile")
        static_fdb.validate(
            profile,
            entries,
            vlan_rows=device.get("vlans", {}).get("vlan", []),
            interface_rows=device.get("interfaces", {}).get("interface", []),
        )
    if "arp-inspection" in device and "l2-protection" not in device:
        raise ConfigError("ARP inspection filters require explicit inspection VLANs")
    if "l2-protection" in device:
        from . import l2_protection

        l2_protection.validate(
            l2_protection.from_candidate(device["l2-protection"]),
            inspection=device.get("arp-inspection"),
            interface_rows=device.get("interfaces", {}).get("interface", []),
            nxos_features=system.get("nxos-feature", []),
        )
    if "hostname" in system and not re.fullmatch(
        r"[A-Za-z0-9](?:[A-Za-z0-9.-]{0,61}[A-Za-z0-9])?", system["hostname"]
    ):
        raise ConfigError("Invalid hostname")
    from . import vyos_ntp

    vyos_ntp.validate(system)
    validate_ntp_ptp(system)
    for options in system.get("ntp-options", []):
        if not options.get("config") or options["address"] not in system.get("ntp-server", []):
            raise ConfigError("NTP options require an associated server and attributes")
    from . import (
        bfd,
        bmp,
        campus_switch,
        cdp,
        dhcp_relay,
        dhcpv6,
        eigrp,
        fhrp,
        ipoe,
        irb,
        isis,
        lldp,
        local_access,
        managed_lan,
        managed_nat,
        nat44,
        nat64_checks,
        nbar,
        neighbor_discovery,
        object_tracking,
        ospfv3,
        redistribution,
        sonic,
        sonic_features,
        sonic_frr,
        sonic_mirror,
        sonic_pfcwd,
        sonic_proxy_arp,
        sonic_qos,
        sonic_routes,
        sonic_services,
        sonic_techsupport,
        sonic_vrrp,
        tunnels,
        voice,
        vyos_bonding,
        vyos_bridge,
        vyos_l2_tunnel,
        vyos_macsec,
        xr_gateway,
    )
    from .acl import validate_lists, validate_port_scope
    from .bgp import validate_bgp
    from .encapsulation import validate as validate_tags
    from .filter_native import validate_filters
    from .instances import validate_rd
    from .management import validate as validate_management
    from .policy import validate_policy
    from .route_map import validate_maps, validate_origin_use
    from .route_metric import validate_bindings as validate_metric_bindings
    from .switching import allowed_vlans, validate_tunnel

    if "local-access" in device:
        access = device["local-access"]
        local_access.render(access["profile"], access)
    nat44.validate(device)
    managed_nat.validate_interfaces(device.get("interfaces", {}).get("interface", []))
    if campus_switch.KEY in system:
        campus_switch.validate(system[campus_switch.KEY])
    campus_switch.validate_interfaces(device.get("interfaces", {}).get("interface", []))
    if managed_nat.KEY in device:
        managed_nat.validate(device[managed_nat.KEY])
    managed_lan.validate(device.get(managed_lan.KEY, {}))
    managed_lan.validate_interfaces(device.get("interfaces", {}).get("interface", []))
    ipoe.validate_device(device.get("interfaces", {}).get("interface", []))
    # The interface model is target-neutral. Rendering checks the actual profile.
    for port in device.get("interfaces", {}).get("interface", []):
        nbar.validate_shape(port["name"], port["config"])
    isis.validate(
        device.get("routing", {}).get("isis-process", []),
        nxos_feature="isis" in system.get("nxos-feature", []),
    )
    passive_ports = {
        r["name"]
        for r in device.get("interfaces", {}).get("interface", [])
        if "eos-isis-passive" in r["config"]
    }
    if passive_ports:
        if any(
            not re.fullmatch(r"(?:Ethernet[0-9]+(?:/[0-9]+){0,2}|Loopback[0-9]+)", name)
            for name in passive_ports
        ):
            raise ConfigError("Expected a passive EOS Ethernet or loopback interface")
        if any(
            proc["profile"] != "eos"
            or any(link["name"] in passive_ports for link in proc.get("interface", []))
            for proc in device.get("routing", {}).get("isis-process", [])
        ):
            raise ConfigError("Ambiguous passive EOS IS-IS configuration")
    if "bfd" in device.get("routing", {}):
        bfd.validate_parents(device)
    from . import profiles

    profiles.validate(device)
    nat64_checks.validate_device(device)
    profiles.zones.validate_interfaces(device)
    dot1x.validate(system, device.get("interfaces", {}).get("interface", []))
    catalyst_access.validate_device(device)
    lacp.validate_device(system, device.get("interfaces", {}).get("interface", []))
    xr_services.validate_cfm(
        device.get("interfaces", {}).get("interface", []),
        device.get("ethernet-oam", {}),
        device.get("xr-services", {}),
        device.get("xr-storm", {}),
        device.get("xr-snoop", {}),
        device.get("mac-acl", {}),
    )
    xr_services.validate_interfaces(
        device.get("interfaces", {}).get("interface", []), device.get("xr-services", {})
    )
    xr_services.validate_routed_pairs(device)
    if "xr-evpn" in device:
        xr_etree.validate_device(device)
    if "eos-chassis" in device:
        from . import eos_chassis

        eos_chassis.validate(device["eos-chassis"])
    validate_management(system)
    if "aaa-servers" in device:
        from .aaa_servers import from_candidate

        from_candidate(device["aaa-servers"])
    if "voice" in device:
        voice.validate(device["voice"])
    vyos_bonding.validate_interfaces(device.get("interfaces", {}).get("interface", []))
    vyos_l2_tunnel.validate(device.get("interfaces", {}).get("interface", []))
    vyos_bridge.validate_interfaces(
        device.get("interfaces", {}).get("interface", []), device.get("multicast", {})
    )
    sonic_vrrp.validate(device.get("routing", {}).get("sonic-vrrp", []))
    sonic_frr.validate(device.get("routing", {}).get("sonic-frr", {}))
    sonic_qos.validate(device.get("sonic-qos", {}))
    if "sonic-pfc-watchdog" in device:
        sonic_pfcwd.validate(device["sonic-pfc-watchdog"])
    if "sonic-macsec-profile" in device:
        from . import sonic_macsec

        sonic_macsec.validate(device)
    if "sonic-buffers" in device:
        from . import sonic_buffers

        sonic_buffers.validate(device["sonic-buffers"])
    sonic_services.from_candidate(device.get("sonic-services", {}))
    if "sonic-feature" in device:
        sonic_features.render(device["sonic-feature"])
    if "sonic-techsupport" in device:
        sonic_techsupport.from_candidate(device["sonic-techsupport"])
    if "sonic-mirroring" in device:
        sonic_mirror.validate(device["sonic-mirroring"])
    relay = device.get("dhcp-relay")
    if relay:
        relay_model = {
            **relay,
            "relay": [
                {**row, "family": 4 if row["family"] == "ipv4" else 6}
                for row in relay.get("relay", [])
            ],
        }
        dhcp_relay.validate(relay_model)
        if relay.get("global", {}).get("profile") == "iosxe_sdwan":
            from . import managed_smart_relay

            managed_smart_relay.validate(device)
        interfaces_by_name = {
            item["name"]: item["config"]
            for item in device.get("interfaces", {}).get("interface", [])
        }
        guest_vrfs = set()
        for row in relay_model["relay"]:
            if row.get("local-guest"):
                config = interfaces_by_name.get(row["interface"], {})
                if config.get("routed") is False or "access-vlan" in config:
                    raise ConfigError("Local DHCP guest relay requires a routed interface")
                guest_vrfs.add(row.get("server-vrf", config.get("vrf", "default")))
        if len(guest_vrfs) > 1:
            raise ConfigError("Only one local DHCP server VRF is supported")
        for binding in relay.get("address-selection", []):
            cfg = interfaces_by_name.get(binding["interface"], {})
            if cfg.get("routed") is False or "mode" in cfg or "access-vlan" in cfg:
                raise ConfigError("DHCP address selection requires a routed interface")
        nx_global = relay.get("global", {})
        uses_nxos = any(
            row.get("profile") == "nxos"
            for row in relay.get("relay", []) + relay.get("address-selection", [])
        ) or (
            nx_global.get("profile") == "nxos"
            and ("smart-relay" in nx_global or "ipv6-smart-relay" in nx_global)
        )
        if uses_nxos and "dhcp" not in system.get("nxos-feature", []):
            raise ConfigError("NX-OS DHCP relay requires the explicit dhcp feature")
    if "dhcpv6" in device:
        dhcpv6.validate(device["dhcpv6"])
        if any(
            row.get("profile") == "nxos" for row in device["dhcpv6"].get("relay", [])
        ) and "dhcp" not in system.get("nxos-feature", []):
            raise ConfigError("NX-OS DHCPv6 relay requires the explicit dhcp feature")
        interfaces_by_name = {
            item["name"]: item["config"]
            for item in device.get("interfaces", {}).get("interface", [])
        }
        vlan_names = {
            "Vlan" + str(row["vlan-id"]) for row in device.get("vlans", {}).get("vlan", [])
        }
        for pool in device["dhcpv6"].get("server-pool", []):
            if pool.get("profile") != "iosxe_sdwan":
                continue
            from .sdwan import is_service_vpn

            service_vpn = pool.get("service-vpn")
            if not is_service_vpn(service_vpn):
                raise ConfigError("Managed DHCPv6 pool requires a valid service VPN")
            for interface in pool.get("interfaces", []):
                config = interfaces_by_name.get(interface)
                if config is None or config.get("vrf") != service_vpn:
                    raise ConfigError(
                        "Managed DHCPv6 pool binding must match its interface service VPN"
                    )
                if not any(":" in address for address in config.get("address", [])):
                    raise ConfigError("Managed DHCPv6 server needs an IPv6-enabled interface")
        for row in device["dhcpv6"].get("relay", []):
            iface = interfaces_by_name.get(row["interface"], {})
            if row["profile"] in dhcpv6.CLI_PROFILES | {"iosxe_sdwan", "iosxr"} and (
                iface.get("routed") is False or "mode" in iface
            ):
                raise ConfigError("DHCPv6 relay requires a Layer 3 attachment")
            if row["profile"] == "iosxe_sdwan":
                from .sdwan import is_service_vpn

                if not is_service_vpn(iface.get("vrf")) or not any(
                    ":" in address for address in iface.get("address", [])
                ):
                    raise ConfigError(
                        "Managed DHCPv6 relay needs an explicit client VPN and IPv6 assignment"
                    )
                outgoing = interfaces_by_name.get(row["outgoing-interface"], {})
                if "vrf" in outgoing and outgoing["vrf"] != row["server-vrf"]:
                    raise ConfigError("Managed DHCPv6 relay egress VPN mismatch")
            if row["profile"] == "eos" and "source-address" in row:
                addresses = interfaces_by_name.get(row["interface"], {}).get("address", [])
                if row["source-address"] not in {
                    str(ip_interface(address).ip) for address in addresses if ":" in address
                }:
                    raise ConfigError(
                        "EOS DHCPv6 relay source address must be assigned to its interface"
                    )
            if row["profile"] == "vyos":
                explicit = {
                    item["interface"]: item["address"] for item in row.get("listen-address", [])
                }
                for interface in row["listen-interface"]:
                    addresses = interfaces_by_name.get(interface, {}).get("address", [])
                    globals_ = {
                        str(ip_interface(address).ip)
                        for address in addresses
                        if ":" in address and not ip_interface(address).ip.is_link_local
                    }
                    if not globals_:
                        raise ConfigError(
                            "VyOS DHCPv6 listener needs an assigned global IPv6 address"
                        )
                    if interface in explicit and explicit[interface] not in globals_:
                        raise ConfigError(
                            "VyOS DHCPv6 listen address must be assigned to its interface"
                        )
            if row["profile"] == "sonic" and row["interface"] not in vlan_names:
                raise ConfigError("SONiC DHCPv6 relay interface must reference a configured VLAN")
    fhrp.validate_system(system, device.get("interfaces", {}).get("interface", []))
    lldp.validate(system)
    object_tracking.validate(device)
    if "packet-filters" in device:
        validate_filters(device["packet-filters"])
    validate_lists(device.get("access-lists", {}).get("cli-acl", []))
    validate_policy(device.get("routing-policy", {}))
    validate_maps(device.get("routing-policy", {}))
    validate_origin_use(device)
    validate_metric_bindings(device)
    pbr.validate_bindings(device)
    tables = set()
    for row in device.get("network-instances", {}).get("network-instance", []):
        cfg = row["config"]
        vpn.validate_targets(cfg)
        if "ios-vrf-definition" in cfg and (
            cfg["ios-vrf-definition"] is not True
            or cfg.keys() - {"name", "ios-vrf-definition", "route-distinguisher", "address-family"}
        ):
            raise ConfigError("Unsupported combination with IOS vrf definition")
        if "nxos-dns" in cfg:
            resolver = cfg["nxos-dns"]
            validate_management(resolver)
            if len(resolver.get("name-server", [])) > 6:
                raise ConfigError("NX-OS supports up to six DNS servers per context")
        target_profile = cfg.get("vpn-targets", {}).get("profile")
        if "iosxe-sdwan-vrf" in cfg:
            from .sdwan import is_service_vpn

            if (
                cfg["iosxe-sdwan-vrf"] is not True
                or not is_service_vpn(row["name"])
                or target_profile not in (None, "iosxe_sdwan")
                or not (cfg.keys() & {"route-distinguisher", "vpn-targets"})
            ):
                raise ConfigError(
                    "Expected a managed service VPN with explicit RD or route targets"
                )
        elif target_profile == "iosxe_sdwan":
            raise ConfigError("Managed route targets require managed VRF identity")
        if "ios-mdt-default" in cfg:
            from .multicast import check_ip

            check_ip(cfg["ios-mdt-default"], 4, multicast=True)
        if "route-distinguisher" in cfg:
            validate_rd(cfg["route-distinguisher"])
        if "table" in cfg:
            if cfg["table"] in tables:
                raise ConfigError("Duplicate routing table ID")
            tables.add(cfg["table"])

    untagged = set()
    for member in device.get("vlans", {}).get("member", []):
        if member["tagging-mode"] == "untagged":
            if member["interface"] in untagged:
                raise ConfigError("Multiple untagged VLANs on one interface")
            untagged.add(member["interface"])
    from .macsec import check_transport

    ports = device.get("interfaces", {}).get("interface", [])
    clear_tag_parents = {
        row["name"].casefold()
        for row in ports
        if "dot1q-in-clear" in row["config"].get("macsec-transport", {})
    }
    for row in ports:
        cfg = row["config"]
        if "sonic-learn-mode" in cfg and not re.fullmatch(r"Ethernet[0-9]+", row["name"]):
            raise ConfigError("SONiC learn mode requires a physical Ethernet interface")
        validate_tags(cfg)
        if clear_tag_parents or "macsec-transport" in cfg:
            check_transport(cfg, clear_tag_parents)
        validate_tunnel(row["name"], cfg)
        irb.validate(row["name"], cfg)
        urpf.validate(row["name"], cfg)
        if "sdwan-tunnel" in cfg:
            sdwan_bootstrap.validate(cfg)
        if "sonic-ra" in cfg:
            sonic.validate_ra(row["name"], cfg["sonic-ra"])
        arp_config = {}
        if "sonic-proxy-arp" in cfg:
            arp_config["proxy_arp"] = cfg["sonic-proxy-arp"]
        if "sonic-grat-arp" in cfg:
            arp_config["grat_arp"] = cfg["sonic-grat-arp"]
        if arp_config:
            sonic_proxy_arp.validate(row["name"], arp_config)
        if "ios-ip-split-horizon" in cfg:
            base, dot, tag = row["name"].partition(".")
            if not re.fullmatch(ethernet.CATALYST, base) or (
                dot and (not re.fullmatch(r"[1-9][0-9]{0,3}", tag) or int(tag) > 4094)
            ):
                raise ConfigError("Use IP split horizon on an Ethernet port or VLAN subinterface")
        if cdp.BINDING in cfg and not re.fullmatch(ethernet.CATALYST, row["name"]):
            raise ConfigError("CDP filtering requires a physical Ethernet port")
        if "eos-vmtracer-vmware-esx" in cfg and not re.fullmatch(
            ethernet.PORTS["eos"], row["name"]
        ):
            raise ConfigError("EOS VM Tracer requires a physical Ethernet port")
        port_security.validate(row["name"], cfg)
        port_isolation.validate(row["name"], cfg)
        storm_control.validate(row["name"], cfg)
        if cfg.get("ios-ospf-lfa") == {}:
            raise ConfigError("Expected an explicit LFA interface role")
        if "ospfv3" in cfg:
            ospfv3.validate_attachment(cfg["ospfv3"])
        neighbor_discovery.validate(cfg)
        fhrp.validate_interface(cfg)
        if "iosxe-eogre" in cfg:
            from .iosxe_eogre import from_interface

            from_interface(cfg)
        if "ip-tunnel" in cfg:
            settings = cfg["ip-tunnel"]
            if settings.get("profile") == "nxos" and "tunnel" not in system.get("nxos-feature", []):
                raise ConfigError("NX-OS GRE requires feature tunnel in this profile")
            if settings.get("profile") == "iosxe_sdwan":
                from .sdwan import is_service_vpn

                if not is_service_vpn(cfg.get("vrf")):
                    raise ConfigError("Managed GRE requires an explicit service VRF")
            tunnels.validate(settings.get("profile"), row["name"], settings)
        if "sonic-portchannel" in cfg:
            if not re.fullmatch(r"PortChannel[0-9]{1,4}", row["name"]):
                raise ConfigError("SONiC aggregation settings need a PortChannel")
            if "aggregate-id" in cfg:
                raise ConfigError("A SONiC PortChannel cannot join another PortChannel")
        vyos_macsec.validate_interface(cfg)
        if len({"macsec", "managed-macsec", "linksec-policy"} & cfg.keys()) > 1:
            raise ConfigError("Multiple MACsec binding representations")
        if binding := cfg.get("managed-macsec"):
            from .macsec import check_managed_binding

            check_managed_binding(row["name"], binding)
            if "dot1q-in-clear" in binding and (
                "native-vlan" in cfg or "native-vlan" in cfg.get("managed-switching", {})
            ):
                raise ConfigError("Managed XE clear-tag MACsec cannot use a native VLAN")
        if "alias" in cfg:
            text_value(cfg["alias"])
        if "lanes" in cfg:
            lanes = cfg["lanes"].split(",")
            if len(set(map(int, lanes))) != len(lanes):
                raise ConfigError("Duplicate physical lane")
        if "description" in cfg:
            text_value(cfg["description"])
        for addr in cfg.get("address", []):
            if ip(addr, "interface") != addr:
                raise ConfigError("Use canonical interface addresses")
        validate_port_scope(row["name"], cfg)
        if "nxos-ospf-timers" in cfg and not cfg["nxos-ospf-timers"]:
            raise ConfigError("Expected an explicit NX-OS OSPF timer")
        if (
            cfg.get("routed") is True
            or "address" in cfg
            or "vrf" in cfg
            or "nxos-ospf-passive" in cfg
            or "nxos-ospf-timers" in cfg
            or "ospfv2" in cfg
            or "ospfv2-controls" in cfg
            or "ios-ospf-lfa" in cfg
            or "eos-static-nat" in cfg
            or "ios-nat64-interface" in cfg
            or "xe-utd-enabled" in cfg
            or "nbar-protocol-discovery" in cfg
            or "ipv4-icmp" in cfg
            or "address-client" in cfg
            or "zone-member" in cfg
            or "ospfv3" in cfg
        ) and (
            cfg.get("routed") is False
            or any(binding.get("scope") == "port" for binding in cfg.get("access-group", []))
            or {
                "mode",
                "port-isolation",
                "port-security",
                "access-vlan",
                "catalyst-voice-vlan",
                "native-vlan",
                "trunk-allowed",
                "edge-port",
                "eos-portfast",
                "eos-bpdu-guard",
                "ios-bpdu-guard",
            }.intersection(cfg)
        ):
            raise ConfigError("Conflicting switched and routed interface attributes")
        if {
            "stp-guard",
            "ios-bpdu-guard",
            "nxos-bpdu-guard",
            "stp-bpdu-filter",
            "stp-edge-mode",
        } & cfg.keys():
            _validate_port_guards(row["name"], cfg, defaults_profile)
        elif defaults_profile is not None and (
            (defaults_profile != "eos" and {"eos-portfast", "eos-bpdu-guard"} & cfg.keys())
            or (defaults_profile == "eos" and "edge-port" in cfg)
            or "managed-switching" in cfg
        ):
            raise ConfigError("Incompatible global STP edge defaults and port settings")
        if "access-vlan" in cfg and cfg.get("mode") == "trunk":
            raise ConfigError("Access VLAN on a trunk is outside the profile")
        if {"native-vlan", "trunk-allowed"}.intersection(cfg) and (
            cfg.get("mode") == "access" or "access-vlan" in cfg
        ):
            raise ConfigError("Trunk settings on an access port")
        if "trunk-allowed" in cfg and allowed_vlans(cfg["trunk-allowed"]) != cfg["trunk-allowed"]:
            raise ConfigError("Use canonical trunk intervals")
    routing = device.get("routing", {})
    eigrp.validate(
        routing.get("eigrp-process", []), device.get("interfaces", {}).get("interface", [])
    )
    from . import vyos_interface_route, vyos_static

    if "vyos-interface-route" in routing:
        vyos_interface_route.validate(routing["vyos-interface-route"])
    ipv4_options = {"distance", "track", "exit-interface", "route-name", "tag"}
    global_options = ipv4_options | {"track-bfd"}
    vrf_options = ipv4_options | {"global"}
    route_ports = {
        port["name"]: port["config"] for port in device.get("interfaces", {}).get("interface", [])
    }
    for row in routing.get("static-route", []):
        prefix, hop = row["prefix"], row["next-hop"]
        if ip(prefix, "network") != prefix:
            raise ConfigError("Use canonical route keys")
        if hop in {"Null0", "blackhole", "reject"}:
            if "outgoing-interface" in row:
                raise ConfigError("Discard route cannot specify another interface")
        elif ip(hop, family=ip_network(prefix).version) != hop:
            raise ConfigError("Use canonical route keys")
        if row.get("profile") == "vyos" or "vyos-options" in row:
            vyos_static.validate(row)
            continue
        if "profile" in row or global_options.intersection(row):
            if row.get("profile") not in {"ios", "iosxe", "eos"}:
                raise ConfigError("Unknown IPv4 static route profile")
            if "distance" in row and (
                type(row["distance"]) is not int or not 1 <= row["distance"] <= 255
            ):
                raise ConfigError("Administrative distance must be between 1 and 255")
            if row["profile"] == "eos" and ("track" in row or "exit-interface" in row):
                raise ConfigError("Numeric tracking and explicit exit ports require IOS or IOS XE")
            if "track-bfd" in row and (row["profile"] != "eos" or row["track-bfd"] is not True):
                raise ConfigError("Static route track bfd requires explicit EOS activation")
            if ip_network(prefix).version != 4 or hop in {"Null0", "blackhole", "reject"}:
                raise ConfigError("Static route options require an IPv4 next-hop route")
            if not global_options.intersection(row):
                raise ConfigError("A static route profile requires an explicit option")
            if {"outgoing-interface", "sonic-options"} & row.keys():
                raise ConfigError("Static route options cannot be combined with SONiC settings")
            if row["profile"] == "eos":
                addr = ip_address(hop)
                if addr.is_multicast or addr.is_loopback or addr.is_reserved or not int(addr) >> 24:
                    raise ConfigError("Expected a unicast IPv4 Ethernet next hop")
            if "exit-interface" in row:
                _validate_static_exit(row, route_ports)
            if "track" in row and (type(row["track"]) is not int or not 1 <= row["track"] <= 500):
                raise ConfigError("Static route track ID must be between 1 and 500")
    for row in routing.get("vrf-static-route", []):
        prefix, hop = row["prefix"], row["next-hop"]
        if ip(prefix, "network") != prefix or (
            hop not in {"Null0", "blackhole", "reject"}
            and ip(hop, family=ip_network(prefix).version) != hop
        ):
            raise ConfigError("Use canonical VRF route keys")
        if "global" in row and (
            row["global"] is not True or row.get("profile") not in {"ios", "iosxe"}
        ):
            raise ConfigError(
                "Global next-hop lookup requires an autonomous IOS or IOS XE VRF route"
            )
        if row.get("profile") == "vyos" or "vyos-options" in row or hop in vyos_static.DISCARD:
            vyos_static.validate(row)
            continue
        if "track" in row or row.get("profile") in {"ios", "iosxe"}:
            if (
                row.get("profile") not in {"ios", "iosxe", "iosxe_sdwan"}
                or "tracker" in row
                or ip_network(prefix).version != 4
                or hop == "Null0"
                or {"outgoing-interface", "sonic-options"}.intersection(row)
                or not vrf_options.intersection(row)
            ):
                raise ConfigError("Invalid profile or next hop for IPv4 VRF static-route options")
            if "exit-interface" in row:
                _validate_static_exit(row, route_ports)
            if "track" in row and (type(row["track"]) is not int or not 1 <= row["track"] <= 500):
                raise ConfigError("Static route track ID must be between 1 and 500")
            if row["profile"] == "iosxe_sdwan":
                from .sdwan import is_service_vpn

                if not is_service_vpn(row["vrf"]) or "distance" in row:
                    raise ConfigError(
                        "Numeric managed route tracking requires a service VPN and no explicit distance"
                    )
        elif row.get("profile") == "nxos":
            if "tracker" in row or "distance" in row:
                raise ConfigError("NX-OS management route does not support SD-WAN tracking")
        elif row.get("profile") == "iosxe_sdwan":
            from .sdwan import is_service_vpn

            if (
                "tracker" not in row
                or "distance" not in row
                or not is_service_vpn(row["vrf"])
                or ip_network(prefix).version != 4
                or hop == "Null0"
            ):
                raise ConfigError("Managed tracked route requires an IPv4 service-VPN next hop")
        elif "profile" in row or "tracker" in row or "distance" in row:
            raise ConfigError("Unsupported native profile or tracking on VRF route")
        if row.get("profile") == "nxos" and (
            row["vrf"] != "management" or ip_network(prefix).version != 4 or hop == "Null0"
        ):
            raise ConfigError(
                "The NX-OS management route profile requires an IPv4 gateway in the management VRF"
            )
    if routing.get("vyos-interface-route") or any(
        r["next-hop"] in vyos_static.DISCARD
        for kind in ("static-route", "vrf-static-route")
        for r in routing.get(kind, [])
    ):
        vyos_static.validate_mix(routing, device.get("vyos-segment", {}))
    sonic_routes.validate(routing)
    xr_gateway.validate(routing.get("xr-gateway", []))
    v3_processes = {row["id"]: row for row in routing.get("ospfv3-process", [])}
    for process in v3_processes.values():
        ospfv3.validate(process)
    for row in device.get("interfaces", {}).get("interface", []):
        link = row["config"].get("ospfv3", {})
        if not link:
            continue
        pid = ospfv3.referenced_process(link)
        process = v3_processes.get(pid)
        if process and (
            process["profile"] != link["profile"]
            or (
                process["profile"] in ospfv3.IOS
                and (
                    (
                        "process" in link
                        and (process["syntax"] == "router-ospfv3")
                        != bool(link.get("explicit-ipv6"))
                    )
                    or (
                        process["syntax"] == "ipv6-router"
                        and any(row["scope"] == "ipv6" for row in link.get("ospfv3-options", []))
                    )
                )
            )
        ):
            raise ConfigError("OSPFv3 process and interface dialects do not agree")
    export_profiles = {
        row["igp-redistribution"]["profile"]
        for kind in ("ospfv2-process", "isis-process")
        for row in routing.get(kind, [])
        if "igp-redistribution" in row
    }
    if len(export_profiles) > 1:
        raise ConfigError("Cannot combine different IGP redistribution profiles")
    ls_instances = set()
    for process in routing.get("ospfv2-process", []):
        for vrf in process.get("ospf-path-vrf", []):
            if "router-id" in vrf:
                ip(vrf["router-id"], family=4)
        if "iosxe-bgp-ls" in process:
            instance = process["iosxe-bgp-ls"].get("instance-id", 0)
            if instance in ls_instances:
                raise ConfigError("Duplicate IOS XE topology distribution instance")
            ls_instances.add(instance)
        redistribution.validate(process)
        if timers := process.get("iosxr-spf-throttle"):
            if timers["hold"] > timers["max-wait"]:
                raise ConfigError("SPF minimum hold time exceeds maximum wait")
        if timers := process.get("iosxe-spf-throttle"):
            if not 1 <= timers["start"] <= timers["hold"] <= timers["max-wait"] <= 600000:
                raise ConfigError("IOS XE SPF throttle timers must be ordered within 1..600000 ms")
        for row in process.get("sdwan-ospf-range", []):
            if ip(row["prefix"], "network", 4) != row["prefix"]:
                raise ConfigError("Expected a canonical IPv4 area range")
        for nssa in process.get("ios-ospf-area", []):
            if nssa["kind"] == "stub" and "no-redistribution" in nssa:
                raise ConfigError("Redistribution flag requires an NSSA")
            if any(nssa.get(flag) is False for flag in ("no-summary", "no-redistribution")):
                raise ConfigError("NSSA flags must be explicit or omitted")
        for row in process.get("vyos-ospf-interface", []):
            if process["id"] != "default" or len(row) < 2 or row["name"] == "default":
                raise ConfigError("Expected VyOS interface settings on the default instance")
        if "iosxr-mpls-te-router-id" in process:
            ip(process["iosxr-mpls-te-router-id"], family=4)
        if "ios-lfa" in process:
            roles = process["ios-lfa"]
            if not roles or any(
                not (r.keys() & {"prefix-priority", "remote-tunnel"})
                for r in roles.get("ios-lfa-area", [])
            ):
                raise ConfigError("Expected an explicit LFA setting")
        if "router-id" in process:
            ip(process["router-id"], family=4)
        for rule in process.get("network-match", []):
            if ip(rule["prefix"], "network", 4) != rule["prefix"]:
                raise ConfigError("Noncanonical OSPF network match")
        for item in process.get("passive-interface", []):
            if item["name"] == "default":
                raise ConfigError("Reserved name for the global OSPF passive default")
    bgp = routing.get("bgp", {})
    validate_bgp(bgp)
    vpn.validate_bgp(bgp)
    bmp.validate(routing)
    if "router-id" in bgp.get("config", {}):
        ip(bgp["config"]["router-id"], family=4)
    for row in bgp.get("neighbor", []):
        if ip(row["address"]) != row["address"]:
            raise ConfigError("Use canonical neighbor addresses")
    from .sdwan import validate_wan
    from .sonic_vxlan import from_candidate as sonic_vxlan_from_candidate

    validate_wan(device.get("sd-wan", {}))
    wan = device.get("sd-wan", {}).get("config", {})
    if "system-ip" in wan:
        ip(wan["system-ip"], family=4)
    for key in ("organization-name", "sp-organization-name"):
        if key in wan:
            text_value(wan[key])
    overlays = device.get("overlays", {})
    vrf_rows = device.get("network-instances", {}).get("network-instance", [])
    if "nvgre" in overlays:
        tunnels.nvgre_tables(overlays["nvgre"])
    if overlays and "vxlan" in overlays:
        vlan_rows = device.get("vlans", {}).get("vlan", [])
        interface_rows = device.get("interfaces", {}).get("interface", [])
        sonic_vxlan_from_candidate(
            overlays["vxlan"],
            vrfs=tuple((row["config"]["name"], row["config"].get("vni")) for row in vrf_rows),
            vlans=tuple(row["vlan-id"] for row in vlan_rows),
            vlan_vrf=tuple(
                (row["name"], row["config"]["vrf"])
                for row in interface_rows
                if row["name"].startswith("Vlan") and "vrf" in row["config"]
            ),
        )
    return raw


KEYS = {
    "source-binding": ("mac", "vlan"),
    "arp-acl": ("name",),
    "permit": ("ipv4", "mac"),
    "filter": ("name",),
    "event-handler": ("name",),
    "eem-policy": ("basename",),
    "host-bridge": ("id",),
    "application": ("id",),
    "dcbx-application": ("selector", "protocol-id"),
    "ets-map": ("cos",),
    "ets-bandwidth": ("traffic-class",),
    "pnp-profile": ("name",),
    "https": ("role",),
    "xr-prefix-sid": ("instance", "interface", "family", "algorithm"),
    "adjacency-sid": ("instance", "interface", "family"),
    "mapping-server": ("family", "prefix"),
    "mapping-advertisement": ("instance", "family"),
    "connection": ("name",),
    "pool": ("name",),
    "inspection-profile": ("name",),
    "unified-policy": ("policy-name",),
    "te-dynamic-tunnel": ("id",),
    "ospf-te": ("process",),
    "snoop-profile": ("name",),
    "authorization-policy": ("name",),
    "repository": ("name",),
    "virtual-machine": ("name",),
    "xr-group-definition": ("name",),
    "xr-group-interface": ("name",),
    "vyos-qos-class": ("id",),
    "vyos-qos-match": ("name",),
    "vyos-qos-binding": ("interface", "direction"),
    "customer-vlan": ("vlan-id",),
    "service-vlan": ("vlan-id",),
    "xconnect": ("interface",),
    "pseudowire-class": ("name",),
    "vfi": ("name",),
    "peers": ("address",),
    "bridge-attachment": ("id",),
    "members": ("interface", "service-instance"),
    "sequenced-prefix": ("sequence-number",),
    "unsequenced-prefix": ("ip-prefix", "masklength-range"),
    "copp-group": ("name",),
    "copp-trap": ("name",),
    "warm-restart-module": ("module",),
    "srv6-locator": ("name",),
    "crm-threshold": ("resource",),
    "proposal": ("number",),
    "bgp-instance": ("vrf",),
    "instance-family": ("vrf", "family"),
    "session-group": ("vrf", "group-name"),
    "group-family": ("vrf", "group-name", "family"),
    "dynamic-range": ("vrf", "prefix"),
    "scoped-session": ("vrf", "address"),
    "session-family": ("vrf", "address", "family"),
    "network-origin": ("vrf", "family", "prefix"),
    "aggregate-origin": ("vrf", "family", "prefix"),
    "ikev2-proposal": ("name",),
    "ikev2-policy": ("name",),
    "ike-proposal": ("name",),
    "ike-policy": ("name",),
    "ike-profile": ("name",),
    "transform-set": ("name",),
    "ipsec-profile": ("name",),
    "eos-ike-policy": ("name",),
    "eos-sa-policy": ("name",),
    "eos-ipsec-profile": ("name",),
    "base-chain": ("family", "hook"),
    "base-rule": ("number",),
    "nat64-rule": ("number",),
    "nat64-pool": ("number",),
    "nat64-mapping": ("list", "vrf"),
    "nat66-prefix": ("inside", "vrf"),
    "nat66-route": ("vrf", "prefix"),
    "internal-pool": ("name",),
    "external-pool": ("name",),
    "external-range": ("range",),
    "cgnat-rule": ("number",),
    "counter-group": ("name",),
    "flow-record": ("flow-name",),
    "flow-exporter": ("flow-name",),
    "flow-monitor": ("flow-name",),
    "flow-sampler": ("flow-name",),
    "flow-interface": ("flow-name",),
    "flow-tracker": ("flow-name",),
    "flow-collector": ("flow-address",),
    "cfm-domain": ("name",),
    "lfs-profile": ("name",),
    "oam-port": ("name",),
    "class-map": ("name",),
    "policy-map": ("name",),
    "class": ("name",),
    "route": ("name",),
    "qos-class-map": ("name",),
    "qos-match": ("kind", "value"),
    "qos-policy-map": ("name",),
    "qos-policy-class": ("name",),
    "qos-action": ("kind",),
    "dscp-entry": ("value",),
    "client-ip-pool": ("name",),
    "ipoe-client": ("interface", "mac"),
    "vyos-ring-buffer": ("interface",),
    "container": ("name",),
    "campus-locator": ("address",),
    "campus-site": ("name",),
    "campus-source": ("name",),
    "campus-eid-prefix": ("instance-id", "prefix"),
    "lisp-address-family": ("afi",),
    "lisp-eid-table": ("table",),
    "lisp-locator-set": ("name",),
    "lisp-database-mapping": ("prefix", "locator"),
    "iosxr-lpts-flow": ("scope", "flow"),
    "eos-copp-class": ("name",),
    "service-chain": ("name",),
    "chain-service": ("type",),
    "chain-endpoint": ("role", "direction"),
    "policy-sequence": ("number",),
    "ipv6-access-list": ("name",),
    "local-access-group": ("family", "direction"),
    "ipv4-sgt-map": ("source-ip",),
    "queue": ("id",),
    "qos-service-policy-binding": ("target-kind", "target", "direction", "policy-name"),
    "qos-interface-setting": ("interface",),
    "line": ("name",),
    "remote-console-port": ("name",),
    "session": ("name",),
    "port": ("interface",),
    "vlan-stp": ("vlan-id",),
    "vlan-port-stp": ("vlan-id", "interface"),
    "mclag-domain": ("domain-id",),
    "mclag-unique-ip": ("vlan-id",),
    "mclag-member": ("domain-id", "interface"),
    "ipv6-port": ("interface",),
    "ike-group": ("name",),
    "esp-group": ("name",),
    "vti-interface": ("name",),
    "site-to-site-peer": ("name",),
    "advertised-prefix": ("prefix",),
    "pref64-prefix": ("prefix",),
    "sdwan-bridge": ("domain-id",),
    "sdwan-l2vpn-instance": ("id",),
    "mirror-session": ("id",),
    "mirror-source": ("sequence",),
    "port-mirror": ("interface", "direction"),
    "trustpoint": ("name",),
    "remote-syslog": ("address",),
    "cpu-mirror-session": ("name",),
    "source": ("interface",),
    "mc-member": ("interface",),
    "eos-track": ("name",),
    "ldp-vrf": ("name",),
    "operation": ("id",),
    "track": ("id",),
    "blackbox-module": ("type", "name"),
    "bridge-group": ("name",),
    "bridge-domain": ("name",),
    "attachment-circuit": ("interface",),
    "threshold": ("kind",),
    "bridge-rule": ("number",),
    "filter-set": ("hook",),
    "ethernet-service": ("interface",),
    "nx-l2vpn-pw": ("id",),
    "nx-l2vpn-xconnect": ("name",),
    "nx-l2vpn-vfi": ("name",),
    "nx-l2vpn-efp": ("interface", "service-instance"),
    "nx-vpls-vlan": ("vlan-id",),
    "nx-vpls-bridge-domain": ("domain-id",),
    "nx-vpls-bridge-member": ("interface", "service-instance"),
    "xr-pw-class": ("name",),
    "vpls-vfi": ("group", "bridge-domain"),
    "xr-bridge-settings": ("group", "bridge-domain"),
    "vpls-pw": ("neighbor", "pw-id"),
    "vpls-access-pw": ("group", "bridge-domain", "neighbor", "pw-id"),
    "table": ("name",),
    "mac-entry": ("name",),
    "mac-rule": ("position",),
    "mac-binding": ("interface", "direction"),
    "collector": ("id",),
    "eos-collector": ("address",),
    "sonic-collector": ("name",),
    "sonic-session": ("port",),
    "vyos-server": ("address",),
    "pac-port": ("interface",),
    "storm-limit": ("interface", "traffic-type"),
    "vpn-family": ("vrf", "family"),
    "vpn-instance": ("vrf",),
    "target-set": ("family", "direction"),
    "stitching-target-set": ("family", "direction"),
    "targeted-neighbor": ("address",),
    "eos-pseudowire": ("name",),
    "eos-patch": ("name",),
    "vlan-mapping": ("customer-vlan",),
    "service-instance": ("interface", "id"),
    "overlay-interface": ("id",),
    "overlay-service-instance": ("id",),
    "ethernet-eapol": ("interface",),
    "flowtable": ("name",),
    "wireguard-peer": ("name",),
    "fex": ("id",),
    "uplink": ("name",),
    "patch-connector": ("name",),
    "rip-process": ("id", "family", "vrf"),
    "rip-network": ("address",),
    "rip-passive-interface": ("name",),
    "rip-interface": ("name",),
    "multicast-instance": ("vrf", "family"),
    "static-rp": ("address",),
    "multicast-link": ("interface",),
    "multicast-group": ("kind", "address"),
    "msdp-peer": ("address",),
    "snooping-vlan": ("vlan-id",),
    "static-router-port": ("interface",),
    "snooping-profile": ("name",),
    "snooping-binding": ("bridge-group", "bridge-domain"),
    "snooping-bridge": ("name",),
    "proxy-interface": ("interface",),
    "multicast-route": ("prefix", "via", "next-hop"),
    "dial-peer": ("tag",),
    "codec-class": ("tag",),
    "codec-priority": ("rank",),
    "xr-gateway": ("protocol", "interface", "family", "group-id"),
    "xr-track": ("interface",),
    "ra-policy": ("name",),
    "ra-binding": ("interface",),
    "address-locking": ("interface",),
    "device-tracking-policy": ("name",),
    "tracking-threshold": ("name",),
    "gateway-group": ("protocol", "group-id", "family"),
    "bridge-member": ("interface",),
    "bridge-vif": ("vlan-id",),
    "bond-member": ("interface",),
    "pbr-hop": ("address",),
    "pbr-attachment": ("family",),
    "interface-track": ("id",),
    "track-list": ("id",),
    "route-track": ("id",),
    "track-member": ("id",),
    "priority-track": ("object",),
    "vrrp-group": ("name",),
    "cdp-tlv-list": ("name",),
    "lldp-port": ("name",),
    "lldp-tlv": ("name",),
    "vyos-lldp-mode": ("name",),
    "vyos-lldp-location": ("name",),
    "scoped-resolver": ("vrf", "address"),
    "nxos-name-server": ("vrf",),
    "nxos-dns-source": ("address",),
    "nxos-search-vrf": ("suffix",),
    "ios-vrf-search": ("vrf",),
    "static-host": ("family", "name"),
    "lookup-source": ("vrf",),
    "log-server": ("address",),
    "access-list": ("name",),
    "sonic-table-type": ("name",),
    "match": ("kind",),
    "cli-acl": ("family", "name"),
    "access-group": ("family", "direction"),
    "route-map": ("name",),
    "statement": ("sequence",),
    "route-policy": ("name",),
    "destination-branch": ("position",),
    "bgp-filter": ("kind", "name"),
    "bmp-target": ("name",),
    "monitored-peer": ("address",),
    "monitor": ("family", "stage"),
    "prefix-list": ("family", "name"),
    "rule": ("sequence",),
    "prefix-set": ("name",),
    "prefix-entry": ("position",),
    "ospfv3-process": ("id",),
    "ospfv3-range": ("area", "prefix"),
    "ospfv3-link": ("name",),
    "ospfv3-options": ("scope",),
    "tftp-listener": ("address",),
    "eem-applet": ("name",),
    "nxos-ssh-vrf-source": ("vrf",),
    "eem-notification": ("label",),
    "eigrp-process": ("id",),
    "isis-process": ("id",),
    "eigrp-family": ("family", "vrf"),
    "eigrp-network": ("address", "wildcard"),
    "eigrp-interface": ("name",),
    "eigrp-passive": ("name",),
    "nxos-eigrp": ("family",),
    "ospfv2-process": ("id",),
    "ospf-path-vrf": ("name",),
    "pvlan-domain": ("primary-vlan",),
    "pvlan-secondary": ("vlan-id",),
    "pvlan-port": ("interface",),
    "dns-host-map": ("sequence",),
    "ios-ospf-area": ("area-id",),
    "nxos-ospf-area-filter": ("area-id", "direction"),
    "sdwan-ospf-range": ("area-id", "prefix"),
    "vyos-ospf-interface": ("name",),
    "source-protocol": ("protocol",),
    "passive-interface": ("name",),
    "network-match": ("prefix",),
    "area": ("id",),
    "area-interface": ("name",),
    "rsvp": ("interface",),
    "te-interface": ("interface",),
    "rsvp-tunnel": ("kind", "id"),
    "lfa": ("process", "area", "interface"),
    "policy": ("name",),
    "vyos-af-policy": ("family", "kind", "direction"),
    "server-pool": ("profile", "name"),
    "local-pool": ("name",),
    "static-delegation": ("prefix",),
    "address-prefix": ("prefix",),
    "omp-family": ("family",),
    "service": ("name",),
    "linux-protected-service": ("protocol", "local-port"),
    "ios-port-group-operation": ("context", "slot", "port-group"),
    "client": ("port-channel",),
    "transport": ("name",),
    "encapsulation-options": ("type",),
    "bfd-color": ("color",),
    "endpoint-tracker": ("name",),
    "multicast-vpn": ("vrf",),
    "prefix-object": ("kind", "name"),
    "interface": ("name",),
    "address-selection": ("interface", "family"),
    "network-instance": ("name",),
    "tunnel": ("name",),
    "vlan-vni": ("tunnel", "map-name"),
    "nvo": ("name",),
    "vrf-static-route": ("vrf", "prefix", "next-hop"),
    "vlan": ("vlan-id",),
    "mst-priority": ("instance",),
    "mst-instance": ("id",),
    "mst-vlan-map": ("instance",),
    "helpers": ("server-vrf", "address"),
    "rp-candidate": ("vrf", "interface"),
    "prefix": ("prefix",),
    "vlan-priority": ("vlan-id",),
    "policer": ("name",),
    "sonic-feature": ("name",),
    "sonic-macsec-profile": ("name",),
    "sonic-vrrp": ("interface", "family", "vrid"),
    "sonic-ospf-router": ("vrf",),
    "sonic-ospf-area": ("vrf", "area-id"),
    "sonic-ospf-network": ("vrf", "area-id", "prefix"),
    "sonic-ospf-range": ("vrf", "area-id", "prefix"),
    "sonic-ospf-passive": ("vrf", "interface", "address"),
    "sonic-ospf-link": ("interface", "address"),
    "sonic-pim-global": ("vrf", "family"),
    "sonic-pim-link": ("vrf", "family", "interface"),
    "sonic-igmp-query": ("interface",),
    "sonic-igmp-join": ("interface", "group", "source"),
    "qos-map": ("kind", "name"),
    "map-entry": ("input",),
    "qos-binding": ("port",),
    "stack-member": ("number",),
    "member": ("vlan-id", "interface"),
    "static-peer": ("name",),
    "neighbor": ("address",),
    "address-family": ("family", "neighbor"),
    "static-map": ("protocol-address",),
    "nhs": ("protocol-address",),
    "afi-safi": ("name",),
    "eos-network-policy": ("prefix",),
    "peer-group-limit": ("name",),
    "neighbor-afi-safi": ("profile", "name"),
    "vrf-afi-safi": ("profile", "vrf", "name"),
    "domain-identifier": ("value",),
    "dci-neighbor": ("name",),
    "dci-vrf": ("name",),
    "dci-route-target": ("context", "direction", "domain"),
    "peer": ("address",),
    "nvgre-endpoint": ("name",),
    "eos-prefix-sid": ("kind", "prefix"),
    "eos-af-repair": ("family", "scope"),
    "eos-node-sid": ("interface", "family"),
    "eos-link-repair": ("interface", "scope"),
    "eos-sr-policy": ("endpoint", "color"),
    "eos-candidate": ("preference",),
    "eos-label-stack": ("position",),
    "eos-stack-entry": ("depth",),
    "eos-te-af": ("family",),
    "srgb": ("first",),
    "isis": ("instance", "family"),
    "locator": ("name",),
    "segment-list": ("name",),
    "segment": ("index",),
    "pce": ("precedence",),
    "dynamic-policy": ("color",),
    "prefix-sid": ("prefix",),
    "srv6-static-route": ("destination", "via-kind", "via"),
    "ti-lfa": ("interface", "level"),
    "rsvp-bandwidth": ("interface",),
    "explicit-path": ("name",),
    "path-option": ("preference",),
    "hop": ("sequence",),
    "ios-lfa-area": ("area-id",),
    "nvgre-map": ("endpoint", "name"),
    "ntp-options": ("address",),
    "timestamp-interface": ("name",),
    "sonic-ntp-association": ("host",),
    "static-route": ("prefix", "next-hop"),
    "vyos-interface-route": ("table", "prefix", "interface"),
}


def list_key_fields(name, fields):
    """Resolve the key of a validated row when separate YANG lists share a name."""
    if name == "rule" and "class-name" in fields:
        if "sequence" in fields:
            raise ConfigError("Ambiguous rule key")
        return ("class-name",)
    return KEYS[name]


@lru_cache(maxsize=1)
def ordered_lists():
    """Honor explicit list order in the same schema used by validate()."""

    def walk(node):
        if isinstance(node, ListNode) and node.user_ordered:
            yield node.name
        for child in getattr(node, "children", ()):
            yield from walk(child)

    return frozenset(walk(datamodel().schema))


def merge(candidate, running):
    """Return a validated full candidate. Keyed lists merge, leaf lists replace atomically."""

    def overlay(old, new, member=None):
        # Validated profile-bound subtrees are atomic. In particular, their
        # local list keys need not match similarly named lists elsewhere.
        if member in FEATURES and old == new:
            return old
        if (
            member in {"managed-policy", "managed-services", "managed-sig", "local-access-group"}
            and old != new
        ):
            raise ConfigError("Review managed policy and service changes as a unit")
        if member in {"redistribute-omp", "stub"} and isinstance(new, dict):
            return new
        if (
            member
            in {
                "ethernet",
                "urpf",
                "storm-control",
                "macsec-transport",
                "pbr-attachment",
                "port-security",
                "port-isolation",
                "xr-efp",
                "dot1x",
                "catalyst-voice-vlan",
                "vyos-bridge",
                "vyos-ethernet-tunnel",
                "vyos-anycast",
            }
            and old != new
        ):
            raise ConfigError("Review replacement of interface controls separately")
        if member == "sonic-feature" and old != new:
            raise ConfigError("Review SONiC service policy changes as a unit")
        if member == "sonic-techsupport" and old != new:
            raise ConfigError("Review diagnostic collection changes as a unit")
        if member == "sonic-macsec-profile" and old != new:
            raise ConfigError(
                "Review SONiC MACsec policy replacement and key provisioning separately"
            )
        if member == "igp-redistribution" and old != new:
            raise ConfigError("Review changes to IGP redistribution separately")
        if member in {"nxos-ssh-source-interface", "nxos-ssh-vrf-source"} and old != new:
            raise ConfigError("Review SSH client source changes separately")
        if member == "config-archive" and old != new:
            raise ConfigError("Review configuration history changes separately")
        if member == "afi-safi" and isinstance(old, list):
            families = {row["name"]: row for row in old}
            for row in new:
                prior = families.get(row["name"])
                if (
                    prior
                    and prior != row
                    and ("eos-network-policy" in prior or "eos-network-policy" in row)
                    and ("network" in row or "eos-network-policy" in row)
                    and any(
                        row.get(field) != prior.get(field)
                        for field in ("network", "eos-network-policy")
                    )
                ):
                    raise ConfigError("Review EOS origination bindings and prefixes as a unit")
        if member == "route-policy" and isinstance(old, list):
            existing = {item["name"]: item for item in old}
            for item in new:
                prior = existing.get(item["name"])
                if (
                    prior
                    and item != prior
                    and {"match-large-community", "set-large-community"}.intersection(
                        prior.keys() | item.keys()
                    )
                ):
                    raise ConfigError("Review an IOS XR large-community policy as a unit")
                if prior and item != prior and "destination-filter" in (item.keys() | prior.keys()):
                    raise ConfigError(
                        "Review changes to an ordered XR destination filter as a unit"
                    )
                if prior and item != prior and ("set-med" in item or "set-med" in prior):
                    raise ConfigError("Review an IOS XR MED policy as a unit")
            before = {item["name"]: item.get("drop-all") for item in old}
            if any(
                item["name"] in before and item.get("drop-all") != before[item["name"]]
                for item in new
            ):
                raise ConfigError(
                    "Review a change to unconditional route-policy disposition separately"
                )
        if member == "eem-applet":
            existing = {item["name"]: item for item in old}
            if any(item["name"] in existing and item != existing[item["name"]] for item in new):
                raise ConfigError("Review changes to an EEM applet as a complete unit")
        if member in {"file-services", "vyos-files"} and old != new:
            raise ConfigError("Review file-service state and listener changes separately")
        if member == "ospfv3":
            from .ospfv3 import referenced_process

            before, after = referenced_process(old), referenced_process(new)
            if (
                old["profile"] != new["profile"]
                or (before and after and before != after)
                or (
                    "process" in old
                    and "process" in new
                    and old.get("explicit-ipv6") != new.get("explicit-ipv6")
                )
            ):
                raise ConfigError(
                    "Review OSPFv3 interface profile, syntax or process changes separately"
                )
        if member in {"ospfv3-process", "eigrp-process"}:
            modes = {r["id"]: (r["profile"], r["syntax"]) for r in old}
            if any(r["id"] in modes and modes[r["id"]] != (r["profile"], r["syntax"]) for r in new):
                raise ConfigError("Cannot merge different routing process profiles")
        if member == "isis-process":
            modes = {r["id"]: r["profile"] for r in old}
            if any(r["id"] in modes and modes[r["id"]] != r["profile"] for r in new):
                raise ConfigError("Cannot merge different IS-IS process profiles")
        if member == "bfd" and isinstance(new, dict) and old != new:
            raise ConfigError("Review BFD session changes separately")
        if (
            member in {"ios-nat64-interface", "iosxe-sdwan-nat", "iosxe-sdwan-nat-interface"}
            and old != new
        ):
            raise ConfigError("Review replacement of translation settings separately")
        if member == "zone-member" and old != new:
            raise ConfigError("Review replacement of firewall zone membership separately")
        if member in {"nat44", "nat44-role", "eos-static-nat"} and old != new:
            raise ConfigError("Review replacement of NAT44 policy separately")
        if member == "nvgre" and old != new:
            raise ConfigError("Review NVGRE mapping changes separately")
        if member == "irb-gateway" and old != new:
            raise ConfigError("Review bridge MAC and VLAN changes separately")
        if member in {"ip-tunnel", "iosxe-eogre"} and old != new:
            raise ConfigError("Review replacement of tunnel endpoints separately")
        if member == "dhcpv6" and old != new:
            raise ConfigError("Replace DHCPv6 settings as a reviewed unit")
        if (
            member in {"vyos-watchdog", "vyos-commit-confirm-action", "redundancy-protocol"}
            and old != new
        ):
            raise ConfigError("Review recovery behavior changes separately")
        if member in {"session", "cpu-mirror-session"} and isinstance(new, list):
            prior = {s["name"]: s for s in old}
            if any(s["name"] in prior and s != prior[s["name"]] for s in new):
                raise ConfigError("Review replacement of mirror sessions separately")
        if (
            member
            in {
                "ios-bpdu-guard",
                "nxos-bpdu-guard",
                "stp-guard",
                "stp-bpdu-filter",
                "stp-edge-mode",
                "stp-edge-defaults",
            }
            and old != new
        ):
            raise ConfigError("Review changes to native STP guard controls separately")
        if member in {"eos-spanning-tree", "eos-portfast", "eos-bpdu-guard"} and old != new:
            raise ConfigError("Review changes to EOS spanning tree separately")
        if (
            member
            in {
                "sonic-hft",
                "sonic-dialout",
                "grpc-client",
                "grpc-client-certificates",
                "gnmi-client-certificates",
            }
            and old != new
        ):
            raise ConfigError("Review SONiC telemetry and collector changes as a unit")
        if member == "sonic-pfc-watchdog" and old != new:
            raise ConfigError(
                "Supply a complete SONiC PFC watchdog table instead of merging partial controls"
            )
        if member in {"cisco-carrier", "track-list", "route-track"} and old != new:
            raise ConfigError("Review changes to Ethernet timers and tracking lists as a unit")
        if member == "mac-learning" and old != new:
            raise ConfigError("Review MAC learning changes as a unit")
        if member == "vyos-ntp" and old != new:
            raise ConfigError("Review VyOS NTP service bindings and timestamp filters together")
        if member == "mac-aging" and old != new:
            raise ConfigError("Review replacement of MAC aging timers separately")
        if member == "nxos-name-server" and old != new:
            raise ConfigError("Replace NX-OS name servers as a complete ordered list")
        if member == "static-fdb" and old != new:
            raise ConfigError("Review static forwarding changes as a unit")
        if member == "arp-inspection" and old != new:
            raise ConfigError("Review ARP inspection filters and permit changes as a unit")
        if member == "l2-protection" and old != new:
            raise ConfigError("Replace Layer 2 protection as a reviewed unit")
        if member == "ios-netconf" and old != new:
            raise ConfigError("Review changes to classic NETCONF access separately")
        if member == "local-access" and old != new:
            raise ConfigError("Review replacement of local access metadata separately")
        if member == "path-selection" and old != new:
            raise ConfigError("Review replacement of BGP path selection separately")
        if member == "route-map" and isinstance(new, list):
            previous = {group["name"]: group for group in old}
            for group in new:
                prior = previous.get(group["name"])
                if (
                    prior
                    and prior != group
                    and any(
                        row.keys() & {"match-large-community", "set-large-community"}
                        for row in prior["statement"] + group["statement"]
                    )
                ):
                    raise ConfigError("Review replacement of large-community policies as a unit")
                if (
                    prior
                    and prior != group
                    and any("on-match" in row for row in prior["statement"] + group["statement"])
                ):
                    raise ConfigError("Review changes to route-map control flow as a unit")
                if (
                    prior
                    and prior != group
                    and any("set-metric" in row for row in prior["statement"] + group["statement"])
                ):
                    raise ConfigError("Review replacement of metric policies as a unit")
                if (
                    prior
                    and prior != group
                    and any(
                        "nxos-match-rpki" in row for row in prior["statement"] + group["statement"]
                    )
                ):
                    raise ConfigError("Review replacement of RPKI policies separately")
                if (
                    prior
                    and prior != group
                    and any(
                        row.keys() & {"pbr", "nat-match"}
                        for row in prior["statement"] + group["statement"]
                    )
                ):
                    raise ConfigError("Review replacement of forwarding policies separately")
        if member in {"ethernet-oam", "pbr-policy", "flow-export"} and old != new:
            raise ConfigError("Review replacement of port policies separately")
        if member in {"vpn-targets", "vpn-instance", "vyos-vpn"} and old != new:
            raise ConfigError("Review replacement of VPN route targets separately")
        if member == "address-client" and old != new:
            raise ConfigError("Review interface address client changes separately")
        if member in {"icmp", "ipv4-icmp"} and old != new:
            raise ConfigError("Review replacement of ICMP settings separately")
        if member == "prefix-list":
            previous = {(group["family"], group["name"]): group for group in old}
            for group in new:
                prior = previous.get((group["family"], group["name"]))
                if (
                    prior
                    and prior != group
                    and (
                        "implicit-sequence-profile" in prior or "implicit-sequence-profile" in group
                    )
                ):
                    raise ConfigError("Cannot merge implicitly numbered prefix-list edits")
        if member == "aaa-servers" and old != new:
            raise ConfigError("Review replacement of AAA server configuration separately")
        if member == "voice" and old.get("profile") != new.get("profile"):
            raise ConfigError("Cannot merge different voice profiles")
        if (
            member == "peer-controls"
            and new.get("default-originate")
            and "default-originate-route-map" in old
            and "default-originate-route-map" not in new
        ):
            raise ConfigError("Review removal of a BGP default-originate route map separately")
        if member == "peer-controls" and "maximum-prefix" in new and new["profile"] != "sonic":
            # On the CLI the limit, alert and restart options form one line.
            # CONFIG_DB stores the settings as separate fields.
            old = {
                field: value
                for field, value in old.items()
                if field
                not in {
                    "threshold-percent",
                    "threshold-routes",
                    "warning-only",
                    "restart-minutes",
                    "discard-excess",
                }
            }
        if member in {"peer-templates", "inherit-session", "inherit-policy"} and old != new:
            raise ConfigError("Review BGP inheritance changes separately")
        if member in {"evpn", "eos-vpls", "update-source"} and old != new:
            raise ConfigError("Review BGP EVPN and source changes separately")
        if member == "bgp":
            from .bgp_controls import native_profiles

            if len(set(native_profiles(old)) | set(native_profiles(new))) > 1:
                raise ConfigError("Cannot merge different native BGP profiles")
        if member == "bmp" and old.get("profile") != new.get("profile"):
            raise ConfigError("Cannot merge different monitoring profiles")
        if member in {"pfc-priority", "watchdog-priority"}:
            return new
        # An access-list reference on NETCONF or NAT is a scalar. Only
        # inspect entries on the keyed packet-filter definition list.
        if member in {"access-list", "sonic-table-type"} and isinstance(new, list):
            existing = {row["name"]: row for row in old}
            if any(row["name"] in existing and row != existing[row["name"]] for row in new):
                raise ConfigError("Review replacement of native packet filters separately")
        if member == "filter-rule" and old != new:
            raise ConfigError("Review replacement of ordered BGP filters separately")
        if (
            member == "access-group"
            and new != old
            and any(binding.get("scope") == "port" for binding in (*old, *new))
        ):
            raise ConfigError("Review Layer 2 port ACL changes as a unit")
        if member == "access-entry" and new != old:
            raise ConfigError("Review a complete replacement of ordered access entries separately")
        if (
            member == "tunnel"
            and isinstance(new, dict)
            and ("encapsulation-options" in new or "encapsulation" in new)
        ):
            # Managed transport updates are keyed by encapsulation, even when
            # either input uses the compact, one-unweighted-choice shape.
            def choices(tunnel):
                values = tunnel.copy()
                if "encapsulation" in values:
                    values["encapsulation-options"] = [{"type": values.pop("encapsulation")}]
                return values

            merged = overlay(choices(old), choices(new))
            options = merged["encapsulation-options"]
            if len(options) == 1 and "weight" not in options[0]:
                merged["encapsulation"] = merged.pop("encapsulation-options")[0]["type"]
            return merged
        if isinstance(new, dict):
            result = old.copy()
            for field, value in new.items():
                result[field] = overlay(old[field], value, field) if field in old else value
            return result
        if isinstance(new, list) and (not new or not isinstance(new[0], dict)):
            # Leaf-lists replace atomically, even when a different subtree
            # declares a keyed list with the same short name.
            if new or not old or not isinstance(old[0], dict):
                return new
        if isinstance(new, list) and member in KEYS:
            fields = list_key_fields(member, new[0] if new else old[0])

            def key(row):
                if list_key_fields(member, row) != fields:
                    raise ConfigError("Cannot merge lists with different keys")
                return tuple(row[k] for k in fields)

            index = {key(row): row for row in old}
            for row in new:
                k = key(row)
                # A named maximum-prefix line replaces the entire previous
                # command, including optional threshold and restart settings.
                index[k] = row if member == "peer-group-limit" else overlay(index.get(k, {}), row)
            if member in ordered_lists():
                # Overlay keeps omitted rows in place, appending new keys. Refuse
                # any requested ordering this operation cannot represent.
                supplied = {key(row): None for row in new}
                if [k for k in index if k in supplied] != list(supplied):
                    raise ConfigError("Cannot reorder a user-ordered list with merge")
            return list(index.values())
        return new

    from .profiles import FEATURES

    previous = validate(running)
    update = validate(candidate)
    for key in FEATURES:
        if (
            key in previous[ROOT]
            and key in update[ROOT]
            and previous[ROOT][key] != update[ROOT][key]
        ):
            raise ConfigError(f"Review changes to {key} as a unit")
    result = validate(overlay(previous, update))

    # Combining individually representable fragments can make a previously
    # scoped network apply to every router in the static SONiC template.
    def ospf_rows(tree):
        frr = tree[ROOT].get("routing", {}).get("sonic-frr", {})
        return {key: rows for key, rows in frr.items() if key.startswith("sonic-ospf-")}

    combined = ospf_rows(result)
    if combined and combined != ospf_rows(previous):
        from .sonic_frr import ospf_template_issues

        if ospf_template_issues(combined):
            raise ConfigError("Review SONiC OSPF template scope and dependencies before merging")
    return result
