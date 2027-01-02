"""Strict, conservative projection of native statements onto the OpenNV model."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from ipaddress import ip_interface

from . import (
    aaa_servers,
    acl,
    address_client,
    archive,
    arp_inspection,
    bfd,
    bgp_controls,
    bgp_paths,
    bgp_process,
    bgp_templates,
    bmp,
    campus_switch,
    cdp,
    dhcp_relay,
    dhcpv6,
    dot1x,
    eem,
    eigrp,
    encapsulation,
    eos_carrier,
    eos_chassis,
    eos_tracking,
    ethernet,
    evpn,
    fhrp,
    file_services,
    filter_native,
    icmp,
    iosxe_eogre,
    ipoe,
    irb,
    isis,
    l2_protection,
    lacp,
    lldp,
    local_access,
    managed_lan,
    managed_nat,
    managed_switching,
    management,
    nat44,
    nbar,
    neighbor_discovery,
    netconf,
    nexus_mgmt_vrf,
    object_tracking,
    ospf,
    ospfv3,
    pbr,
    port_isolation,
    port_security,
    sdwan,
    sdwan_bfd,
    sdwan_bootstrap,
    sonic,
    sonic_buffers,
    sonic_features,
    sonic_frr,
    sonic_macsec,
    sonic_mirror,
    sonic_pfcwd,
    sonic_qos,
    sonic_routes,
    sonic_services,
    sonic_techsupport,
    sonic_vrrp,
    sonic_vxlan,
    static_fdb,
    storm_control,
    tunnels,
    urpf,
    voice,
    vpn,
    vyos_bonding,
    vyos_bridge,
    vyos_files,
    vyos_interface_route,
    vyos_l2_tunnel,
    vyos_mac_learning,
    vyos_macsec,
    vyos_ntp,
    vyos_qinq,
    vyos_static,
    xr_bundle,
    xr_gateway,
    xr_services,
)
from .bgp import (
    PEER_ACTIVATION,
    VPN_FAMILIES,
    family_header,
    network_prefix,
    parse_process_setting,
    session_options,
    update_source,
    vrf_family_header,
)
from .instances import declaration
from .macsec import (
    check_binding_interface,
    check_xe_fallback,
    eos_global_setting,
    parse_binding,
    parse_transport,
    policy_header,
    policy_setting,
)
from .model import ROOT, ConfigError, ip, validate
from .native import inspect
from .policy import Policy
from .route_map import RouteMaps
from .switching import SWITCHES, allowed_vlans, expand


def number(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,10}", value):
        raise ConfigError("Expected an unsigned decimal number")
    return int(value)


def assign(mapping, key, value):
    if key in mapping and mapping[key] != value:
        raise ConfigError(f"Conflicting values for {key}")
    mapping[key] = value


def append(mapping, key, value):
    rows = mapping.setdefault(key, [])
    if value in rows:
        raise ConfigError(f"Duplicate {key}")
    rows.append(value)


@dataclass
class Projection:
    platform: str
    relay_parser: dhcp_relay.RelayParser = field(init=False)
    dhcpv6_config: dhcpv6.Projection = field(init=False)
    system: dict = field(default_factory=dict)
    interfaces: dict = field(default_factory=dict)
    awaiting_primary: set[str] = field(default_factory=set)
    vlans: dict = field(default_factory=dict)
    wan: dict = field(default_factory=dict)
    sdwan_tunnels: set[str] = field(default_factory=set)
    overlay: dict = field(default_factory=dict)
    archive_config: dict = field(default_factory=dict)
    applets: dict = field(default_factory=dict)
    file_config: dict = field(default_factory=dict)
    v3_processes: dict = field(default_factory=dict)
    eigrp_config: eigrp.Projection = field(default_factory=eigrp.Projection)
    isis_config: isis.Projection = field(init=False)
    ospf_processes: dict = field(default_factory=dict)
    evpn_state: dict = field(default_factory=dict)
    eos_vpls: dict = field(default_factory=dict)
    vpn_instances: dict = field(default_factory=dict)
    instances: dict = field(default_factory=dict)
    instance_routing: dict = field(default_factory=dict)
    policies: dict = field(default_factory=dict)
    eos_security: dict = field(default_factory=dict)
    eos_management_security: bool = False
    routing_policy: Policy = field(default_factory=Policy)
    filters: filter_native.FilterNative = field(default_factory=filter_native.FilterNative)
    access_lists: acl.Lists = field(default_factory=acl.Lists)
    maps: RouteMaps = field(default_factory=RouteMaps)
    open_family: tuple[str, ...] | None = None
    xr_gateways: dict = field(default_factory=dict)
    scoped_routes: list = field(default_factory=list)
    routes: list = field(default_factory=list)
    vyos_paths: vyos_static.Projection = field(default_factory=vyos_static.Projection)
    vyos_ports: vyos_interface_route.Projection = field(
        default_factory=vyos_interface_route.Projection
    )
    bgp: dict = field(default_factory=dict)
    telephony: voice.Projection = field(default_factory=voice.Projection)
    monitoring: bmp.Projection = field(default_factory=bmp.Projection)
    peers: dict = field(default_factory=dict)
    peer_families: dict = field(default_factory=dict)
    members: list = field(default_factory=list)
    sonic_vrrp_rows: list = field(default_factory=list)
    sonic_mirror_rows: list = field(default_factory=list)
    sonic_macsec_rows: list = field(default_factory=list)
    sonic_buffer_rows: list = field(default_factory=list)
    frr: dict = field(default_factory=dict)
    qos: dict = field(default_factory=dict)
    vyos_vpp: dict = field(default_factory=dict)
    vyos_empty_protocols: bool = False
    vyos_ntp_explicit_ptp: bool = False
    global_source_check: dict = field(default_factory=dict)
    pfcwd: dict = field(default_factory=dict)
    nvgre: dict = field(default_factory=dict)
    sonic_vxlan_db: dict = field(default_factory=dict)
    sonic_services_db: dict = field(default_factory=dict)
    sonic_feature_rows: list = field(default_factory=list)
    sonic_techsupport_db: dict = field(default_factory=dict)
    families: dict = field(default_factory=dict)
    vrf_families: dict = field(default_factory=dict)
    access: local_access.Access = field(default_factory=local_access.Access)
    aaa: aaa_servers.AAAConfig | None = None
    translations: nat44.Parser = field(default_factory=nat44.Parser)
    managed_nat_state: dict = field(default_factory=dict)
    managed_lan_state: dict = field(default_factory=dict)
    bfd_config: bfd.BFD = field(default_factory=bfd.BFD)
    templates: bgp_templates.Templates = field(default_factory=bgp_templates.Templates)
    fdb_config: static_fdb.Projection = field(init=False)
    arp_inspector: arp_inspection.Projection | None = field(init=False)
    l2_protection: l2_protection.Projection = field(init=False)
    eos_chassis_config: eos_chassis.Projection = field(init=False)
    netconf_config: netconf.Projection = field(init=False)
    campus: campus_switch.Projection = field(init=False)

    def __post_init__(self):
        self.fdb_config = static_fdb.Projection.create(self.platform)
        self.isis_config = isis.Projection(self.platform)
        self.dhcpv6_config = dhcpv6.Projection(self.platform)
        self.arp_inspector = (
            arp_inspection.Projection(self.platform)
            if self.platform in arp_inspection.PROFILES
            else None
        )
        self.l2_protection = l2_protection.Projection(self.platform)
        self.eos_chassis_config = eos_chassis.Projection(self.platform)
        self.netconf_config = netconf.Projection(self.platform)
        self.campus = campus_switch.Projection(self.platform)
        self.relay_parser = (
            dhcp_relay.RelayParser(self.platform) if self.platform in dhcp_relay.PROFILES else None
        )

    def family(self, name):
        return self.families.setdefault(name, {"name": name})

    def bgp_af(self, name, line):
        af = self.family(name)
        if name == "link-state":
            return False
        if name in VPN_FAMILIES:
            if self.platform != "iosxe" or not (
                m := re.fullmatch(
                    r"neighbor (\S+) (activate|send-community(?: (both|extended|standard))?)",
                    line,
                )
            ):
                return False
            addr = ip(m[1])
            peer = af.setdefault("peer", {}).setdefault(addr, {"address": addr, "config": {}})
            key = m[2].split()[0]
            if key in peer["config"]:
                raise ConfigError("Duplicate IOS XE provider VPN peer setting")
            peer["config"][key] = True if key == "activate" else m[3] or "bare"
            return True
        if name == "link-state-link-state":
            if not re.fullmatch(r"neighbor (\S+) activate", line):
                return False
            if self.platform != "iosxe":
                raise ConfigError("Global BGP Link-State AF requires autonomous IOS XE")
            af["profile"] = "iosxe"
        if bgp_paths.family_cli(af, self.platform, line):
            return True
        version = 4 if name == "ipv4-unicast" else 6
        if self.platform == "eos" and (
            bound := re.fullmatch(r"network (\S+/[0-9]+) route-map (\S+)", line)
        ):
            prefix = ip(bound[1], "network", version)
            append(af, "network", prefix)
            append(af, "eos-network-policy", {"prefix": prefix, "route-map": bound[2]})
            return True
        if prefix := network_prefix(self.platform, line, version):
            append(af, "network", prefix)
            return True
        m = re.fullmatch(r"redistribute omp route-map (\S+)", line)
        if line == "redistribute omp" or m:
            if self.platform != "iosxe_sdwan":
                raise ConfigError("OMP redistribution is restricted to managed IOS XE cEdge")
            if name != "ipv4-unicast":
                raise ConfigError("OMP redistribution is supported only for cEdge IPv4 BGP")
            if af.get("redistribute-omp"):
                raise ConfigError("Duplicate OMP redistribution")
            af["profile"] = self.platform
            af["redistribute-omp"] = True
            if m:
                af["redistribute-omp-route-map"] = m[1]
            return True
        if m := re.fullmatch(
            r"redistribute ospf ([A-Za-z0-9][A-Za-z0-9_.:/-]{0,127})(?: (route-map|route-policy) ([A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}))?",
            line,
        ):
            if name != "ipv4-unicast" or self.platform not in {"iosxe", "iosxr"}:
                raise ConfigError(
                    "OSPF redistribution is supported only in autonomous IOS XE or IOS XR IPv4 BGP"
                )
            if self.platform == "iosxe":
                if not re.fullmatch(r"[1-9][0-9]{0,4}", m[1]) or int(m[1]) > 65535:
                    raise ConfigError("Invalid OSPF redistribution process ID")
                if m[2] not in (None, "route-map"):
                    raise ConfigError("IOS XE OSPF BGP redistribution requires a route-map")
                process_id = int(m[1])
                policy_key = "route-map"
            else:
                if m[2] not in (None, "route-policy"):
                    raise ConfigError("IOS XR OSPF BGP redistribution requires a route-policy")
                process_id = m[1]
                policy_key = "route-policy"
            rows = af.setdefault("redistribute-ospf", [])
            if any(row["process-id"] == process_id for row in rows):
                raise ConfigError("Duplicate OSPF BGP redistribution source")
            af["profile"] = self.platform
            row = {"process-id": process_id}
            if m[3]:
                row[policy_key] = m[3]
            rows.append(row)
            return True
        if (
            self.platform == "eos"
            and name in bgp_controls.FAMILIES
            and (group := re.fullmatch(r"neighbor (\S+) activate", line))
            and bgp_controls.group_name(group[1])
        ):
            append(af, "eos-activate-peer-group", group[1])
            return True
        if (
            self.platform == "iosxe"
            and name in bgp_controls.FAMILIES
            and (m := re.fullmatch(r"neighbor (\S+) ((?:advertise )?additional-paths .+)", line))
        ):
            addr = ip(m[1])
            af["profile"] = self.platform
            peer = af.setdefault("peer", {}).setdefault(addr, {"address": addr, "config": {}})
            bgp_paths.peer_cli(peer["config"], m[2])
            return True
        if self.platform == "iosxe" and (
            m := re.fullmatch(r"neighbor (\S+) inherit peer-policy (\S+)", line)
        ):
            addr = ip(m[1])
            peer = af.setdefault("peer", {}).setdefault(addr, {"address": addr, "config": {}})
            if "inherit-policy" in peer["config"]:
                raise ConfigError("Duplicate BGP peer policy assignment")
            peer["config"]["inherit-policy"] = m[2]
            return True
        if (
            self.platform in {"iosxe", "iosxe_sdwan"}
            and name in bgp_controls.FAMILIES
            and (
                m := re.fullmatch(
                    r"neighbor (\S+) send-community(?: (both|extended|standard))?", line
                )
            )
        ):
            if self.platform == "iosxe_sdwan" and m[2] != "both":
                raise ConfigError("Unqualified managed community transmission selector")
            addr = ip(m[1])
            af["profile"] = self.platform
            peer = af.setdefault("peer", {}).setdefault(addr, {"address": addr, "config": {}})
            if "send-community" in peer["config"]:
                raise ConfigError("Duplicate community transmission command")
            peer["config"]["send-community"] = m[2] or "bare"
            return True
        if self.platform in bgp_controls.IOS and (m := re.fullmatch(r"neighbor (\S+) (.+)", line)):
            if options := bgp_controls.parse_cli(self.platform, m[2]):
                if (
                    self.platform == "iosxe_sdwan"
                    and name == "ipv4-unicast"
                    and "maximum-prefix" in options
                    and bgp_controls.group_name(m[1])
                ):
                    if "warning-only" in options:
                        raise ConfigError("Unsupported managed BGP prefix action")
                    af["profile"] = self.platform
                    af.setdefault("peer-group-limit", []).append({"name": m[1], **options})
                    return True
                addr = ip(m[1])
                peer = af.setdefault("peer", {}).setdefault(addr, {"address": addr, "config": {}})
                bgp_controls.attach(peer["config"], self.platform, options)
                return True
        if self.platform in PEER_ACTIVATION and (
            m := re.fullmatch(r"neighbor (\S+) (activate|route-map (\S+) (in|out))", line)
        ):
            addr = ip(m[1])
            peers = af.setdefault("peer", {})
            if name == "link-state-link-state" and addr in peers:
                raise ConfigError("Duplicate BGP Link-State peer activation")
            peer = peers.setdefault(addr, {"address": addr, "config": {}})
            if m[2] == "activate":
                assign(peer["config"], "activate", True)
            else:
                assign(peer["config"], "route-map-" + m[4], m[3])
            return True
        return False

    def peer(self, address, values):
        cfg = self.peers.setdefault(ip(address), {})
        for key, value in values.items():
            assign(cfg, key, value)
        return True

    def peer_family(self, profile, address, name, line=None):
        address = ip(address)
        key = (profile, address, name)
        if name in VPN_FAMILIES and line is None and key in self.peer_families:
            raise ConfigError("Duplicate IOS XR VPN peer activation")
        if name in {"link-state-link-state", "link-state"} and (
            key in self.peer_families or line is not None
        ):
            raise ConfigError("Duplicate BGP Link-State neighbor address family")
        row = self.peer_families.setdefault(
            key,
            {"profile": profile, "name": name, "config": {"activate": True}},
        )
        if line is None:
            return True
        if profile == "iosxr" and (
            send := re.fullmatch(r"send-community-ebgp(?: (inheritance-disable))?", line)
        ):
            if "iosxr-send-community-ebgp" in row["config"]:
                raise ConfigError("Duplicate IOS XR community transmission command")
            row["config"]["iosxr-send-community-ebgp"] = send[1] or "enabled"
            return True
        if profile == "nxos" and (
            send := re.fullmatch(r"send-community(?: (standard|extended|both))?", line)
        ):
            if name not in bgp_controls.FAMILIES or "send-community" in row["config"]:
                raise ConfigError("Expected a single Nexus unicast community setting")
            row["config"]["send-community"] = send[1] or "bare"
            return True
        if options := bgp_controls.parse_cli(profile, line):
            bgp_controls.attach(row["config"], profile, options)
            return True
        if profile == "iosxr":
            match = re.fullmatch(r"route-policy (\S+) (in|out)", line)
            kind = "route-policy-"
        else:
            match = re.fullmatch(r"route-map (\S+) (in|out)", line)
            kind = "route-map-"
        if not match:
            return False
        if name in VPN_FAMILIES and kind + match[2] in row["config"]:
            raise ConfigError("Duplicate IOS XR VPN policy direction")
        assign(row["config"], kind + match[2], match[1])
        return True

    def bgp_vrf_af(self, profile, vrf, name, line):
        key = (profile, vrf, name)
        family = self.vrf_families.setdefault(
            key,
            {"profile": profile, "vrf": vrf, "name": name},
        )
        version = 4 if name == "ipv4-unicast" else 6
        if prefix := network_prefix(profile, line, version):
            append(family, "network", prefix)
            return True
        if (m := re.fullmatch(r"neighbor (\S+) (.+)", line)) and (
            control := bgp_controls.parse_cli(profile, m[2])
        ):
            addr = ip(m[1])
            peer = family.setdefault("neighbor", {}).setdefault(
                addr, {"address": addr, "config": {}}
            )
            bgp_controls.attach(peer["config"], profile, control)
            return True
        if (m := re.fullmatch(r"neighbor (\S+) (.+)", line)) and (options := session_options(m[2])):
            address = ip(m[1])
            peers = family.setdefault("neighbor", {})
            cfg = peers.setdefault(address, {"address": address, "config": {}})["config"]
            for key, value in options.items():
                assign(cfg, key, value)
            return True
        if m := re.fullmatch(
            r"neighbor (\S+) (remote-as ([0-9]+)|activate|next-hop-self|route-map (\S+) (in|out)|send-community both)",
            line,
        ):
            address = ip(m[1])
            neighbors = family.setdefault("neighbor", {})
            cfg = neighbors.setdefault(address, {"address": address, "config": {}})["config"]
            if m[3]:
                if "remote-as" in cfg:
                    raise ConfigError("Duplicate BGP neighbor in VRF address family")
                cfg["remote-as"] = number(m[3])
            elif m[4]:
                assign(cfg, "route-map-" + m[5], m[4])
            elif m[2] == "send-community both":
                assign(cfg, "send-community", "both")
            else:
                assign(cfg, m[2], True)
            return True
        m = re.fullmatch(r"redistribute omp route-map (\S+)", line)
        if line == "redistribute omp" or m:
            if profile != "iosxe_sdwan":
                raise ConfigError("OMP redistribution is restricted to managed IOS XE cEdge")
            if name != "ipv4-unicast":
                raise ConfigError("OMP redistribution is supported only for cEdge IPv4 BGP")
            if family.get("redistribute-omp"):
                raise ConfigError("Duplicate OMP redistribution")
            family["redistribute-omp"] = True
            if m:
                family["redistribute-omp-route-map"] = m[1]
            return True
        if m := re.fullmatch(
            r"redistribute (connected|static)(?: route-map ([A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}))?",
            line,
        ):
            if profile != "iosxe_sdwan" or name != "ipv4-unicast":
                raise ConfigError(
                    "Connected/static BGP redistribution is restricted to cEdge IPv4 service VRFs"
                )
            source, route_map = m.groups()
            field = "redistribute-" + source
            if family.get(field):
                raise ConfigError("Duplicate BGP redistribution source")
            family[field] = True
            if route_map:
                family[field + "-route-map"] = route_map
            return True
        return False

    def interface(self, name):
        return self.interfaces.setdefault(name, {"name": name})

    def vlan(self, vid):
        key = number(vid)
        return self.vlans.setdefault(key, {"vlan-id": key})

    def vrf_route(
        self,
        vrf,
        prefix,
        hop,
        family,
        profile=None,
        distance=None,
        tracker=None,
        *,
        track=None,
        global_lookup=False,
    ):
        row = {
            "vrf": vrf,
            "prefix": ip(prefix, "network", family),
            "next-hop": "Null0" if hop.lower() == "null0" else ip(hop, family=family),
        }
        if profile:
            row["profile"] = profile
        if distance is not None:
            row["distance"] = number(distance)
        if tracker is not None:
            row["tracker"] = tracker
        if track is not None:
            row["track"] = number(track)
        if global_lookup:
            row["global"] = True
        self.scoped_routes.append(row)

    def ntp(self, server, **options):
        addr = vyos_ntp.endpoint(server) if self.platform == "vyos" else ip(server)
        servers = self.system.setdefault("ntp-server", [])
        if self.platform == "vyos":
            if addr in servers and not options:
                raise ConfigError("Duplicate NTP server")
            if addr not in servers:
                servers.append(addr)
        else:
            append(self.system, "ntp-server", addr)
        if options:
            if self.platform == "vyos":
                rows = self.system.setdefault("ntp-options", [])
                row = next((item for item in rows if item["address"] == addr), None)
                if row is None:
                    row = {"address": addr, "config": {}}
                    rows.append(row)
                config = row["config"]
                for key, value in options.items():
                    if key in config:
                        raise ConfigError(f"Duplicate NTP option {key}")
                    config[key] = value
            else:
                append(self.system, "ntp-options", {"address": addr, "config": options})

    def ntp_cli(self, line):
        if self.platform == "iosxe_sdwan" and (
            m := re.fullmatch(r"server (\S+)( prefer)?(?: version ([1-4]))?", line)
        ):
            attrs = {}
            if m[2]:
                attrs["prefer"] = True
            if m[3]:
                attrs["version"] = number(m[3])
            self.ntp(m[1], **attrs)
            return True
        if self.platform == "nxos" and (m := re.fullmatch(r"server (\S+) use-vrf (\S+)", line)):
            self.ntp(m[1], vrf=m[2])
            return True
        if m := re.fullmatch(r"server (\S+)(?: version ([1-4]))?( prefer)?", line):
            options = {}
            if m[2]:
                if self.platform not in {"ios", "iosxe", "iosxr", "nxos"}:
                    return False
                options["version"] = number(m[2])
            if m[3]:
                if self.platform == "iosxe_sdwan":
                    return False
                options["prefer"] = True
            self.ntp(m[1], **options)
            return True
        return False

    def route(self, prefix, hop):
        if self.platform not in {"vyos", "sonic"} and hop.lower() == "null0":
            hop = "Null0"
        else:
            hop = ip(hop)
        self.routes.append({"prefix": ip(prefix, "network"), "next-hop": hop})

    def data(self, extensions):
        if self.awaiting_primary:
            raise ConfigError("Missing or ambiguous primary IPv4 address")
        if self.isis_config.pending_links:
            raise ConfigError(
                "IS-IS interface settings require explicit activation on the same port"
            )
        if self.isis_config.passive_ports:
            self.isis_config.finish_passive_ports(self.interface)
        if self.platform == "vyos":
            for cfg in self.interfaces.values():
                tunnel = cfg.get("ip-tunnel", {})
                if "nhrp" in tunnel:
                    if tunnel.get("mode") != "gre-ipv4":
                        raise ConfigError("VyOS NHRP requires explicit IPv4 GRE encapsulation")
                    tunnel["mode"] = "gre-ipv4-multipoint"
        device = {
            name: value
            for name, extension in extensions.items()
            if (value := extension.data()) is not None
        }
        if self.global_source_check:
            device[urpf.VYOS_GLOBAL] = self.global_source_check
        if self.vyos_empty_protocols:
            device["vyos-empty-protocols"] = True
        if self.platform == "vyos" and self.vyos_vpp:
            device[vyos_mac_learning.KEY] = self.vyos_vpp
        if self.archive_config:
            device["config-archive"] = self.archive_config
        if self.applets:
            device["eem-applet"] = list(self.applets.values())
        if self.file_config:
            device["vyos-files" if self.platform == "vyos" else "file-services"] = self.file_config
        if chassis := self.eos_chassis_config.data():
            device["eos-chassis"] = chassis
        if self.arp_inspector and (inspection := self.arp_inspector.data()):
            device["arp-inspection"] = inspection
        if protection := self.l2_protection.data():
            device["l2-protection"] = protection
        if bfd_data := self.bfd_config.data():
            device.setdefault("routing", {})["bfd"] = bfd_data
        if self.managed_nat_state:
            device[managed_nat.KEY] = self.managed_nat_state
        if self.platform in campus_switch.PROFILES:
            if campus := self.campus.finish():
                self.system.update(campus)
            for name, values in self.campus.interfaces.items():
                self.interface(name).update(values)
        if self.managed_lan_state:
            device[managed_lan.KEY] = self.managed_lan_state
        if self.translations.data:
            device["nat44"] = {"profile": self.platform, **self.translations.data}
        if self.nvgre:
            device.setdefault("overlays", {})["nvgre"] = self.nvgre
        if self.access.data:
            device["local-access"] = {"profile": self.platform, **self.access.data}
        if self.aaa and (
            self.aaa.servers
            or self.aaa.groups
            or self.aaa.source_address
            or self.aaa.enabled
            or self.aaa.method_lists
            or self.aaa.vyos_login
            or self.aaa.eos_endpoints
            or self.aaa.xe_tacacs
            or self.aaa.xr_radius
        ):
            device["aaa-servers"] = self.aaa.candidate()
            aaa_servers.render(self.platform, device["aaa-servers"])
        relay = self.relay_parser.data() if self.relay_parser else {}
        if relay.get("relay") or relay.get("global") or relay.get("address-selection"):
            for row in relay.get("relay", []):
                row["family"] = "ipv4" if row["family"] == 4 else "ipv6"
            device["dhcp-relay"] = relay
        if dhcpv6_data := self.dhcpv6_config.data():
            device["dhcpv6"] = dhcpv6_data
        if self.sonic_vrrp_rows:
            device.setdefault("routing", {})["sonic-vrrp"] = self.sonic_vrrp_rows
        if self.frr:
            device.setdefault("routing", {})["sonic-frr"] = self.frr
        if self.pfcwd:
            device["sonic-pfc-watchdog"] = sonic_pfcwd.parse(self.pfcwd)
        if self.qos:
            device["sonic-qos"] = self.qos
        if self.sonic_macsec_rows:
            device["sonic-macsec-profile"] = self.sonic_macsec_rows
        if self.sonic_buffer_rows:
            device["sonic-buffers"] = sonic_buffers.to_candidate(self.sonic_buffer_rows)
        if filters := self.filters.data():
            device["packet-filters"] = filters
        if self.access_lists.groups:
            device["access-lists"] = {"cli-acl": list(self.access_lists.groups.values())}
        if policy := self.routing_policy.data():
            device["routing-policy"] = policy
        if maps := self.maps.data():
            device.setdefault("routing-policy", {}).update(maps)
        if self.system:
            if self.platform == "vyos" and "ntp-options" in self.system:
                order = {name: index for index, name in enumerate(self.system["ntp-server"])}
                self.system["ntp-options"].sort(key=lambda item: order[item["address"]])
            device["system"] = {"config": self.system}
        if netconf_data := self.netconf_config.data():
            device["management-apis"] = netconf_data
        if self.wan:
            device["sd-wan"] = {"config": self.wan}
        if self.overlay:
            overlay = sdwan.data(
                self.overlay, flow_visibility="visibility" in device.get("flow-export", {})
            )
            if overlay:
                device.setdefault("sd-wan", {}).update(overlay)
        for name, values in self.instance_routing.items():
            if name not in self.instances:
                raise ConfigError("Per-VRF forwarding requires an explicit VRF declaration")
            self.instances[name].update(values)
        for key, parent, items, leaf in [
            ("interface", "interfaces", self.interfaces, "name"),
            ("policy", "macsec", self.policies, "name"),
            ("vlan", "vlans", self.vlans, "vlan-id"),
            ("network-instance", "network-instances", self.instances, "name"),
        ]:
            if items:
                device[parent] = {key: [{leaf: k, "config": v} for k, v in items.items()]}
        if self.eos_security:
            device.setdefault("macsec", {})["eos-global"] = self.eos_security
        if self.eos_management_security and "eos-entropy-source" not in self.system:
            raise ConfigError("Missing EOS management security setting")
        if fdb := self.fdb_config.data(
            interface_rows=device.get("interfaces", {}).get("interface", [])
        ):
            device["static-fdb"] = fdb
        if self.members:
            device.setdefault("vlans", {})["member"] = self.members
        if any(
            table in self.sonic_vxlan_db
            for table in {"VXLAN_TUNNEL", "VXLAN_TUNNEL_MAP", "VXLAN_EVPN_NVO"}
        ):
            profile = sonic_vxlan.parse(json.dumps(self.sonic_vxlan_db))
            device.setdefault("overlays", {})["vxlan"] = sonic_vxlan.to_candidate(profile)
        if self.sonic_services_db:
            profile = sonic_services.parse(json.dumps(self.sonic_services_db))
            candidate = sonic_services.to_candidate(profile)
            if candidate:
                device["sonic-services"] = candidate
        if self.sonic_feature_rows:
            device["sonic-feature"] = self.sonic_feature_rows
        if self.sonic_techsupport_db:
            device["sonic-techsupport"] = sonic_techsupport.parse_db(self.sonic_techsupport_db)
        if self.sonic_mirror_rows:
            device["sonic-mirroring"] = {
                "profile": "sonic",
                "session": self.sonic_mirror_rows,
            }
        if self.vyos_ports.rows:
            device.setdefault("routing", {})["vyos-interface-route"] = self.vyos_ports.rows
        if self.routes:
            device.setdefault("routing", {})["static-route"] = self.routes
        if telephony := self.telephony.data(self.platform):
            device["voice"] = telephony
        if monitor := self.monitoring.data(self.platform):
            device.setdefault("routing", {})["bmp"] = monitor
        if self.xr_gateways:
            device.setdefault("routing", {})["xr-gateway"] = list(self.xr_gateways.values())
        if self.v3_processes:
            device.setdefault("routing", {})["ospfv3-process"] = list(self.v3_processes.values())
        if processes := self.eigrp_config.data():
            device.setdefault("routing", {})["eigrp-process"] = processes
        if self.isis_config.processes:
            device.setdefault("routing", {})["isis-process"] = list(
                self.isis_config.processes.values()
            )
        if self.ospf_processes:
            device.setdefault("routing", {})["ospfv2-process"] = list(self.ospf_processes.values())
        if self.scoped_routes:
            device.setdefault("routing", {})["vrf-static-route"] = self.scoped_routes
        if (
            self.bgp
            or self.templates.rows
            or self.peers
            or self.peer_families
            or self.families
            or self.vrf_families
        ):
            bgp = device.setdefault("routing", {}).setdefault("bgp", {"config": self.bgp})
            if self.eos_vpls:
                bgp["eos-vpls"] = self.eos_vpls
            if self.evpn_state:
                bgp["evpn"] = evpn.data(self.platform, self.evpn_state)
            if self.vpn_instances:
                bgp["vpn-instance"] = [vpn.materialize(row) for row in self.vpn_instances.values()]
            if self.templates.rows:
                bgp["peer-templates"] = self.templates.data(self.platform)
            if self.families:
                bgp["afi-safi"] = [
                    {**row, **({"peer": list(row["peer"].values())} if "peer" in row else {})}
                    for row in self.families.values()
                ]
            if any(address not in self.peers for _, address, _ in self.peer_families):
                raise ConfigError("Missing BGP parent neighbor")
            if self.peers:
                peer_af_by_address = {}
                for (_, address, _), row in self.peer_families.items():
                    peer_af_by_address.setdefault(address, []).append(row)
                bgp["neighbor"] = [
                    {
                        "address": n,
                        "config": values,
                        **(
                            {"neighbor-afi-safi": peer_af_by_address[n]}
                            if n in peer_af_by_address
                            else {}
                        ),
                    }
                    for n, values in self.peers.items()
                ]
            if self.vrf_families:
                bgp["vrf-afi-safi"] = [
                    {
                        **row,
                        **(
                            {"neighbor": list(row["neighbor"].values())}
                            if "neighbor" in row
                            else {}
                        ),
                    }
                    for row in self.vrf_families.values()
                ]
        if self.platform == "sonic":
            sonic_routes.validate(device.get("routing", {}), sonic=True)
        return validate({ROOT: device})

    def cli(self, s):
        line = s.command
        os = self.platform
        if nbar.consume(os, s, self.interfaces):
            return True
        if ipoe.consume(os, s, self.interfaces):
            return True
        if (s.parents or (line,))[0] == "archive":
            self.open_family = None
            return archive.cli(os, self.archive_config, s)
        if (s.parents or (line,))[0].startswith("event manager applet "):
            self.open_family = None
            return eem.cli(os, self.applets, s)
        if not s.parents and file_services.cli(os, self.file_config, s):
            return True
        if self.netconf_config.consume(s):
            return True
        xr = os == "iosxr"
        legacy = os in {"ios", "iosxe", "iosxe_sdwan"}
        if not s.parents and lacp.global_command(os, line, self.system):
            return True
        if not s.parents and os in dot1x.PROFILES and dot1x.global_command(os, line, self.system):
            return True
        if not s.parents and os in icmp.PROFILES and icmp.global_command(os, line, self.system):
            return True
        if not s.parents and managed_switching.global_command(os, line, self.system):
            return True
        if not s.parents and managed_nat.global_command(os, line, self.managed_nat_state):
            return True
        if not s.parents and managed_lan.global_command(os, line, self.managed_lan_state):
            return True
        if ethernet.global_command(os, s, self.system):
            return True
        if self.fdb_config.cli(s):
            return True
        if self.dhcpv6_config.cli(s):
            return True
        if self.arp_inspector and self.arp_inspector.cli(s):
            return True
        if self.l2_protection.cli(s):
            return True
        if os in campus_switch.PROFILES and self.campus.global_command(line, s.parents):
            return True
        if self.access.cli(os, s):
            return True
        if self.bfd_config.cli(os, s):
            return True
        if self.translations.cli(os, s) or self.templates.cli(self, s):
            self.open_family = None
            return True
        if self.isis_config.cli(s):
            return True
        if (
            len(s.parents) == 1
            and s.parents[0].startswith("interface ")
            and not (xr and s.parents[0].endswith(" l2transport"))
        ):
            if self.isis_config.interface_cli(ospfv3.interface_name(os, s.parents[0][10:]), line):
                return True
        if self.relay_parser:
            relay_statement = self.relay_parser.cli(s)
            if relay_statement:
                return True
        if self.maps.filters.opened is not None:
            return self.maps.filters.xr(s)
        if self.maps.active is not None:
            return self.maps.iosxr(s)
        if (s.parents or (line,))[0].startswith("router eigrp "):
            self.open_family = None
            return self.eigrp_config.cli(os, s)
        if self.telephony.cli(os, s):
            self.open_family = None
            return True
        if self.monitoring.cli(os, s):
            return True
        if self.routing_policy.cli(os, s) or self.maps.cli(os, s):
            self.open_family = None
            return True
        if not s.parents and os == "eos" and line in {"banner login", "banner motd"} and s.fields:
            kind = line.split()[1]
            if {f"{kind}-banner", f"eos-{kind}-text"} & self.system.keys():
                raise ConfigError("Repeated EOS banner stage")
            text = "\n".join(s.fields)
            assign(self.system, management.eos_banner_leaf(kind, text), text)
            return True
        if os == "eos" and not s.parents and line == "management security":
            if self.eos_management_security:
                raise ConfigError("Duplicate EOS management security context")
            self.eos_management_security = True
            return True
        if os == "eos" and s.parents == ("management security",):
            if line != "entropy source hardware" or "eos-entropy-source" in self.system:
                raise ConfigError("Unsupported or duplicate EOS management security setting")
            self.system["eos-entropy-source"] = "hardware"
            return True
        if not s.parents and os == "eos" and eos_tracking.consume(line, self.system):
            return True
        if cdp.consume(os, self.system, s):
            return True
        if xr and lldp.xr_command(self.system, self.interfaces, s):
            return True
        if object_tracking.consume(os, self.system, s):
            return True
        if not s.parents and fhrp.global_command(os, self.system, line):
            return True
        if fhrp.command(os, self.interfaces, s):
            return True
        if not s.parents and management.cli(os, self.system, line):
            return True
        if self.access_lists.cli(os, s):
            self.open_family = None
            return True
        if line == "exit-address-family":
            if not legacy or self.open_family != s.parents:
                raise ConfigError("Unmatched address family exit")
            self.open_family = None
            return True
        if len(s.parents) < 2:
            self.open_family = None
        if (s.parents or (line,))[0].startswith(("router ospfv3 ", "ipv6 router ospf ")):
            accepted = ospfv3.cli(os, self.v3_processes, s)
            if accepted and os in ospfv3.IOS and line == "address-family ipv6 unicast":
                self.open_family = s.parents
            return accepted
        if (s.parents or (line,))[0].startswith("router ospf "):
            return ospf.cli(os, self.ospf_processes, s)
        if (
            os == "iosxe_sdwan"
            and not s.parents
            and (m := re.fullmatch(r"track (\S+) endpoint-tracker", line))
        ):
            sdwan.set_once(self.overlay.setdefault("tracked", {}), m[1], True)
            return True
        if os == "iosxe_sdwan" and (
            (s.parents or (line,))[0]
            in {
                "sdwan",
                "policy",
                "policy lists",
                "bfd",
                "port-channel load-balance-hash-algo sdwan",
            }
            or (s.parents or (line,))[0].startswith(
                (
                    "bfd ",
                    "no bfd enhanced-app-route ",
                    "endpoint-tracker ",
                    "sdwan interface ",
                    "policy ipv6",
                    "policy access-list ",
                    "policy lists ",
                )
            )
        ):
            return sdwan.parse_statement(self.overlay, s)
        if os == "eos" and not s.parents and line == "mac security":
            return True
        base = ("mac security",) if os == "eos" else ()
        if s.parents == base and (name := policy_header(os, line)):
            self.policies.setdefault(name, {"name": name})
            return True
        if os == "eos" and s.parents == base:
            key, value = eos_global_setting(line)
            if key in self.eos_security:
                raise ConfigError("Duplicate switch-wide MAC security setting")
            self.eos_security[key] = value
            return True
        if s.parents and s.parents[:-1] == base and (name := policy_header(os, s.parents[-1])):
            key, value = policy_setting(os, line)
            assign(self.policies[name], key, value)
            return True
        if not s.parents:
            if m := re.fullmatch(r"hostname (\S+)", line):
                if os == "iosxe_sdwan":
                    return False
                assign(self.system, "hostname", m[1])
            elif name := declaration(os, line):
                modern = os == "ios" and line.startswith("vrf definition ")
                if (
                    os == "ios"
                    and name in self.instances
                    and (modern or self.instances[name].get("ios-vrf-definition"))
                ):
                    raise ConfigError("Conflicting IOS VRF declarations")
                cfg = self.instances.setdefault(name, {"name": name})
                if modern:
                    cfg["ios-vrf-definition"] = True
            elif os == "eos" and (
                m := re.fullmatch(r"(no )?(ip routing|ipv6 unicast-routing) vrf (\S+)", line)
            ):
                assign(
                    self.instance_routing.setdefault(m[3], {}),
                    management.ROUTING_FLAGS[m[2]],
                    not m[1],
                )
            elif os == "iosxe_sdwan" and (
                m := re.fullmatch(
                    r"ip route vrf (\S+) (\d+\.\d+\.\d+\.\d+) "
                    r"(\d+\.\d+\.\d+\.\d+) (\d+\.\d+\.\d+\.\d+) "
                    r"([1-9][0-9]{0,2}) track name (\S+)",
                    line,
                )
            ):
                from .sdwan import is_service_vpn

                if not is_service_vpn(m[1]):
                    raise ConfigError("Tracked static route requires a managed service VPN")
                self.vrf_route(m[1], f"{m[2]}/{m[3]}", m[4], 4, "iosxe_sdwan", m[5], m[6])
            elif (
                os in {"ios", "iosxe", "iosxe_sdwan"}
                and (
                    m := re.fullmatch(
                        r"ip route vrf (\S+) (\d+\.\d+\.\d+\.\d+) "
                        r"(\d+\.\d+\.\d+\.\d+) (\d+\.\d+\.\d+\.\d+)"
                        r"(?P<global_lookup> global)?(?: (?P<distance>[0-9]+))?"
                        r"(?: track (?P<track>[0-9]+))?",
                        line,
                    )
                )
                and any(m.groupdict().values())
            ):
                if os == "iosxe_sdwan":
                    from .sdwan import is_service_vpn

                    if m["global_lookup"]:
                        raise ConfigError(
                            "Global next-hop lookup requires an autonomous IOS profile"
                        )
                    if not is_service_vpn(m[1]) or m["distance"] is not None:
                        raise ConfigError(
                            "Numeric managed route tracking requires a service VPN and no explicit distance"
                        )
                self.vrf_route(
                    m[1],
                    f"{m[2]}/{m[3]}",
                    m[4],
                    4,
                    os,
                    m["distance"],
                    track=m["track"],
                    global_lookup=bool(m["global_lookup"]),
                )
            elif legacy and (
                m := re.fullmatch(r"ip route vrf (\S+) (\S+) (\d+\.\d+\.\d+\.\d+) (\S+)", line)
            ):
                self.vrf_route(m[1], f"{m[2]}/{m[3]}", m[4], 4)
            elif legacy and (m := re.fullmatch(r"ipv6 route vrf (\S+) (\S+/[0-9]+) (\S+)", line)):
                self.vrf_route(m[1], m[2], m[3], 6)
            elif os == "nxos" and (m := re.fullmatch(r"feature (\S+|mpls l3vpn)", line)):
                append(self.system, "nxos-feature", m[1])
            elif xr and (m := re.fullmatch(r"interface (.+) l2transport", line)):
                name = ospfv3.interface_name(os, m[1])
                if name in self.interfaces:
                    raise ConfigError("Duplicate IOS XR Ethernet attachment")
                if xr_services.PORT.fullmatch(name):
                    self.interface(name)["xr-efp"] = {}
                elif xr_services.BRIDGE_PORT.fullmatch(name):
                    self.interface(name)["xr-l2transport"] = True
                else:
                    raise ConfigError("Unsupported IOS XR Ethernet attachment")
            elif m := re.fullmatch(r"interface (.+)", line):
                name = ospfv3.interface_name(os, m[1])
                if not re.fullmatch(r"\S+", name) or name.lower() == "range":
                    return False
                if {"xr-efp", "xr-l2transport"} & self.interface(name).keys():
                    raise ConfigError("Conflicting Layer 2 and routed XR interface sections")
            elif (m := re.fullmatch(r"vlan (\d+)", line)) and os in SWITCHES | {
                managed_switching.PROFILE
            }:
                self.vlan(m[1])
                if os == managed_switching.PROFILE:
                    managed_switching.bind(self.system)
            elif os == "eos" and (m := re.fullmatch(r"vlan ([0-9][0-9,-]+)", line)):
                for vid in sorted(expand(m[1])):
                    self.vlan(str(vid))
            elif not xr and line.startswith("ntp server "):
                return self.ntp_cli(line[4:])
            elif m := re.fullmatch(r"router bgp (\d+)", line):
                assign(self.bgp, "local-as", number(m[1]))
            elif legacy and (m := re.fullmatch(r"ip route (\S+) (\d+\.\d+\.\d+\.\d+) (\S+)", line)):
                self.route(f"{m[1]}/{m[2]}", m[3])
            elif os in {"ios", "iosxe"} and (
                m := re.fullmatch(
                    r"ip route (\d+\.\d+\.\d+\.\d+) (\d+\.\d+\.\d+\.\d+) "
                    r"(?:([A-Za-z]+) ?([0-9/]+) )?(\d+\.\d+\.\d+\.\d+)"
                    r"(?: ([0-9]+))?(?: track ([0-9]+))?",
                    line,
                )
            ):
                route = {
                    "prefix": ip(f"{m[1]}/{m[2]}", "network"),
                    "next-hop": ip(m[5], family=4),
                    "profile": os,
                }
                if m[3] is not None:
                    route["exit-interface"] = m[3] + m[4]
                if m[6] is not None:
                    route["distance"] = number(m[6])
                if m[7] is not None:
                    route["track"] = number(m[7])
                self.routes.append(route)
            elif os == "eos" and (
                m := re.fullmatch(r"(ip|ipv6) route vrf (\S+) (\S+/\d+) (\S+)", line)
            ):
                self.vrf_route(m[2], m[3], ip(m[4]), 4 if m[1] == "ip" else 6)
            elif os == "eos" and re.match(r"(?:ip|ipv6) route vrf ", line):
                raise ConfigError("Unsupported EOS named VRF static route syntax")
            elif os == "eos" and (
                m := re.fullmatch(
                    r"ip route ([0-9.]+/[0-9]+) ([0-9.]+) "
                    r"(?:([0-9]+)( track bfd)?|track bfd(?: ([0-9]+))?)",
                    line,
                )
            ):
                # EOS accepts distance before track bfd, and prints it after.
                route = {
                    "prefix": ip(m[1], "network", 4),
                    "next-hop": ip(m[2], family=4),
                    "profile": "eos",
                }
                if distance := m[3] or m[5]:
                    route["distance"] = number(distance)
                if m[3] is None or m[4]:
                    route["track-bfd"] = True
                self.routes.append(route)
            elif not xr and (m := re.fullmatch(r"(ip|ipv6) route (\S+/\d+) (\S+)", line)):
                if legacy and m[1] == "ip":
                    return False
                self.route(ip(m[2], "network", 6 if m[1] == "ipv6" else 4), m[3])
            elif os == "iosxe_sdwan" and line == "system":
                return True
            elif xr and line in {"ntp", "router static"}:
                return True
            else:
                return False
            return True
        parent = s.parents[0]
        if (name := declaration(os, parent)) and vpn.consume_vrf(
            os, self.instances[name], s.parents, line
        ):
            return True
        if len(s.parents) == 1 and (name := declaration(os, parent)):
            cfg = self.instances[name]
            if os == "nxos" and line.startswith(("ip domain-", "no ip domain-", "ip name-server ")):
                return nexus_mgmt_vrf.consume(cfg.setdefault("nxos-dns", {}), line)
            if (
                os == "nxos"
                and name == "management"
                and (m := re.fullmatch(r"ip route (\S+/\d+) (\S+)", line))
            ):
                self.vrf_route(name, m[1], m[2], 4, profile="nxos")
                return True
            if (
                os == "nxos"
                and name != "management"
                and (m := re.fullmatch(r"(ip|ipv6) route (\S+/\d+) (\S+)", line))
            ):
                family = 4 if m[1] == "ip" else 6
                self.vrf_route(name, m[2], ip(m[3]), family)
                return True
            if os == "nxos" and name != "management" and re.match(r"(?:ip|ipv6) route ", line):
                raise ConfigError("Unsupported NX-OS named VRF static route syntax")
            if os in {"ios", "iosxe", "iosxe_sdwan", "nxos"} and (
                m := re.fullmatch(r"rd (\S+)", line)
            ):
                if os == "iosxe_sdwan":
                    cfg["iosxe-sdwan-vrf"] = True
                assign(cfg, "route-distinguisher", m[1])
                return True
            if os == "ios" and (m := re.fullmatch(r"mdt default (\S+)", line)):
                assign(cfg, "ios-mdt-default", ip(m[1], family=4))
                return True
            if (os == "iosxe" and vpn.XE_VRF_FAMILY.fullmatch(line)) or (
                (os == "iosxe_sdwan" or cfg.get("ios-vrf-definition"))
                and line in {"address-family ipv4", "address-family ipv6"}
            ):
                self.open_family = s.parents
                append(cfg, "address-family", line.split()[1])
                return True
            return False
        if len(s.parents) == 1 and parent.startswith("interface "):
            header = parent[10:].removesuffix(" l2transport") if xr else parent[10:]
            interface_name = ospfv3.interface_name(os, header)
            if interface_name not in self.interfaces:
                return False
            cfg = self.interfaces[interface_name]
            if xr and line == "l2transport" and xr_services.BRIDGE_PORT.fullmatch(interface_name):
                if "xr-l2transport" in cfg:
                    raise ConfigError("Duplicate IOS XR Layer 2 transport declaration")
                cfg["xr-l2transport"] = True
                return True
            if "xr-efp" in cfg and xr_services.consume(cfg, line):
                return True
            if (
                os in dot1x.PROFILES
                and os in dot1x.INTERFACE_PROFILES
                and not line.startswith("authentication linksec ")
                and dot1x.consume(os, interface_name, line, cfg)
            ):
                return True
            if lacp.consume(os, interface_name, line, cfg):
                return True
            if pbr.consume_interface(os, cfg, line):
                return True
            if port_isolation.consume(os, line, cfg):
                return True
            if port_security.consume(os, interface_name, line, cfg):
                return True
            if managed_switching.port_command(os, line, cfg):
                return True
            if os in {"ios", "iosxe"} and (
                member := re.fullmatch(r"zone-member security (\S+)", line)
            ):
                assign(cfg, "zone-member", {"profile": os, "zone": member[1]})
                return True
            if os == "iosxe" and line == "utd enable":
                if "xe-utd-enabled" in cfg:
                    raise ConfigError("Duplicate UTD interface activation")
                cfg["xe-utd-enabled"] = True
                return True
            if os in {"ios", "iosxe"} and line == "nat64 enable":
                if "ios-nat64-interface" in cfg:
                    raise ConfigError("Repeated NAT64 interface activation")
                cfg["ios-nat64-interface"] = {"profile": os, "enabled": True}
                return True
            if managed_nat.interface_command(os, line, cfg):
                return True
            if managed_lan.interface_command(os, line, cfg):
                return True
            if address_client.consume(os, line, cfg):
                return True
            if icmp.consume(os, interface_name, line, cfg):
                return True
            if storm_control.consume(os, interface_name, line, cfg):
                return True
            if ethernet.consume(os, interface_name, line, cfg) or urpf.consume(
                os, interface_name, line, cfg
            ):
                return True
            if xr and (bundle_setting := xr_bundle.parse_parent_setting(interface_name, line)):
                bundle = cfg.setdefault("iosxr-bundle", {"profile": "iosxr"})
                if bundle.keys() & bundle_setting.keys():
                    raise ConfigError("Repeated IOS XR Bundle-Ether parent setting")
                bundle.update(bundle_setting)
                return True
            if xr and (member_setting := xr_bundle.parse_member_setting(interface_name, line)):
                member = cfg.setdefault("iosxr-bundle-member", {"profile": "iosxr"})
                for setting, value in member_setting.items():
                    assign(member, setting, value)
                return True
            if irb.consume(os, interface_name, line, cfg):
                return True
            if os in campus_switch.PROFILES and self.campus.interface_command(interface_name, line):
                if cfg.get("routed") is True:
                    raise ConfigError("DTP on a routed port")
                cfg["routed"] = False
                return True
            if interface_name in self.sdwan_tunnels and sdwan_bootstrap.consume(cfg, line):
                return True
            if tunnels.cli(os, interface_name, line, cfg):
                return True
            if os in nat44.ROLES and line in {"ip nat inside", "ip nat outside"}:
                if "nat44-role" in cfg:
                    raise ConfigError("Duplicate NAT role")
                cfg["nat44-role"] = {"profile": os, "side": line.split()[-1]}
                return True
            if ospf.interface_option(os, cfg, line):
                return True
            if eigrp.interface(os, cfg, line) or ospfv3.interface(os, cfg, line):
                return True
            if os == "eos" and line in {"vmtracer vmware-esx", "no vmtracer vmware-esx"}:
                assign(cfg, "eos-vmtracer-vmware-esx", not line.startswith("no "))
                return True
            if os in {"ios", "iosxe"} and line in {"ip split-horizon", "no ip split-horizon"}:
                assign(cfg, "ios-ip-split-horizon", not line.startswith("no "))
                return True
            if os in cdp.PROFILES and cdp.bind(cfg, line):
                return True
            if line in {"cdp", "no cdp", "cdp enable", "no cdp enable"} and os in management.CDP:
                cdp_command = management.cdp_interface_command(os, interface_name)
                if line.removeprefix("no ") != cdp_command:
                    return False
                assign(cfg, "cdp-enabled", line == cdp_command)
            elif os in {"ios", "iosxe", "iosxe_sdwan", "eos", "nxos"} and (
                direction := re.fullmatch(r"(no )?lldp (transmit|receive)", line)
            ):
                assign(cfg, "lldp-" + direction[2], not direction[1])
            elif nd := neighbor_discovery.parse(os, line):
                neighbor_discovery.add(cfg, nd)
            elif tags := encapsulation.cli(os, line):
                assign(cfg, "dot1q", tags)
            elif binding := acl.attachment(os, line):
                append(cfg, "access-group", binding)
            elif os == "ios" and (
                m := re.fullmatch(
                    r"ip ospf fast-reroute per-prefix (candidate|protection)( disable)?", line
                )
            ):
                assign(cfg.setdefault("ios-ospf-lfa", {}), m[1], not m[2])
            elif attachment := ospf.attachment(os, line):
                assign(cfg, "ospfv2", attachment)
            elif os == "ios" and (
                m := re.fullmatch(
                    r"authentication linksec policy (must-secure|should-secure|must-not-secure)",
                    line,
                )
            ):
                assign(cfg, "linksec-policy", m[1])
            elif transport := parse_transport(os, line):
                target = cfg.setdefault("macsec-transport", {"profile": os})
                if transport.keys() & target.keys():
                    raise ConfigError("Repeated MACsec transport declaration")
                target.update(transport)
            elif binding := parse_binding(os, line):
                check_binding_interface(os, interface_name)
                if os == "iosxe":
                    check_xe_fallback(interface_name, binding)
                target = cfg.setdefault("managed-macsec" if os == "iosxe_sdwan" else "macsec", {})
                # The primary and optional fallback are a single declaration.
                # A fieldwise merge could retain a stale fallback on repetition.
                if "key-chain" in binding and "key-chain" in target:
                    raise ConfigError("Repeated MACsec key-chain declaration")
                for k, v in binding.items():
                    assign(target, k, v)
            elif line.startswith("description "):
                assign(cfg, "description", line[12:])
            elif line in {"shutdown", "no shutdown"}:
                assign(cfg, "enabled", line == "no shutdown")
            elif os == "iosxr" and (m := re.fullmatch(r"(?:(ipv[46]) )?mtu ([0-9]+)", line)):
                key = f"xr-{m[1] or 'frame'}-mtu"
                if key in cfg:
                    raise ConfigError("Repeated IOS XR MTU")
                cfg[key] = number(m[2])
            elif m := re.fullmatch(r"mtu (\d+)", line):
                assign(cfg, "mtu", number(m[1]))
            elif os in SWITCHES | {managed_switching.PROFILE} and (
                m := re.fullmatch(r"switchport trunk native vlan ([0-9]+)", line)
            ):
                assign(cfg, "native-vlan", number(m[1]))
                if os == managed_switching.PROFILE:
                    managed_switching.bind(cfg)
            elif os in SWITCHES | {managed_switching.PROFILE} and (
                m := re.fullmatch(r"switchport trunk allowed vlan (.+)", line)
            ):
                cfg["trunk-allowed"] = allowed_vlans(m[1], cfg.get("trunk-allowed"))
                if os == managed_switching.PROFILE:
                    managed_switching.bind(cfg)
            elif xr and (
                m := re.fullmatch(r"bundle id ([0-9]+)(?: mode (active|passive|on))?", line)
            ):
                assign(cfg, "channel-group", xr_bundle.membership(interface_name, m[1], m[2]))
            elif os in SWITCHES | {managed_switching.PROFILE} and (
                m := re.fullmatch(r"channel-group ([0-9]+) mode (active|passive|on)", line)
            ):
                assign(cfg, "channel-group", {"id": number(m[1]), "mode": m[2]})
                if os == managed_switching.PROFILE:
                    managed_switching.bind(cfg)
            elif os == "eos" and (
                m := re.fullmatch(r"spanning-tree portfast(?: (edge|normal|network|auto))?", line)
            ):
                if "eos-portfast" in cfg:
                    raise ConfigError("Repeated EOS portfast setting")
                assign(cfg, "eos-portfast", m[1] or "enabled")
            elif os in {"ios", "iosxe"} and (
                m := re.fullmatch(r"spanning-tree bpduguard (enable|disable)", line)
            ):
                if "ios-bpdu-guard" in cfg:
                    raise ConfigError("Repeated IOS BPDU guard setting")
                assign(cfg, "ios-bpdu-guard", {"profile": os, "enabled": m[1] == "enable"})
            elif os in {"ios", "iosxe", "nxos", "eos"} and (
                m := re.fullmatch(r"spanning-tree guard (root|loop|none)", line)
            ):
                if "stp-guard" in cfg:
                    raise ConfigError("Repeated spanning-tree guard setting")
                assign(cfg, "stp-guard", {"profile": os, "mode": m[1]})
            elif os in {"ios", "iosxe", "nxos", "eos"} and (
                m := re.fullmatch(r"spanning-tree bpdufilter (enable|disable)", line)
            ):
                if "stp-bpdu-filter" in cfg:
                    raise ConfigError("Repeated spanning-tree BPDU filter")
                assign(cfg, "stp-bpdu-filter", {"profile": os, "enabled": m[1] == "enable"})
            elif os == "nxos" and (
                m := re.fullmatch(r"spanning-tree bpduguard (enable|disable)", line)
            ):
                if "nxos-bpdu-guard" in cfg:
                    raise ConfigError("Repeated NX-OS BPDU guard setting")
                assign(cfg, "nxos-bpdu-guard", m[1] == "enable")
            elif os == "eos" and (
                m := re.fullmatch(r"spanning-tree bpduguard (enable|disable)", line)
            ):
                if "eos-bpdu-guard" in cfg:
                    raise ConfigError("Repeated EOS BPDU guard setting")
                assign(cfg, "eos-bpdu-guard", m[1] == "enable")
            elif os in {"ios", "iosxe", "nxos"} and (
                (os == "nxos" and line == "spanning-tree port type edge trunk")
                or (os != "nxos" and line.startswith("spanning-tree portfast "))
            ):
                if "stp-edge-mode" in cfg:
                    raise ConfigError("Repeated spanning-tree edge setting")
                form = "trunk" if os == "nxos" else line.removeprefix("spanning-tree portfast ")
                if form not in {"trunk", "disable", "edge", "edge trunk"}:
                    raise ConfigError("Unsupported spanning-tree edge setting")
                assign(cfg, "stp-edge-mode", {"profile": os, "form": form.replace(" ", "-")})
            elif (os in {"ios", "iosxe", "iosxe_sdwan"} and line == "spanning-tree portfast") or (
                os == "nxos" and line == "spanning-tree port type edge"
            ):
                assign(cfg, "edge-port", True)
                if os == managed_switching.PROFILE:
                    managed_switching.bind(cfg)
            elif line in {"switchport", "no switchport"} and not xr:
                assign(cfg, "routed", line == "no switchport")
            elif os == "nxos" and line == "switchport mode fabricpath":
                if "nxos-fabricpath" in cfg:
                    raise ConfigError("Duplicate NX-OS FabricPath mode")
                assign(cfg, "nxos-fabricpath", True)
            elif not xr and (m := re.fullmatch(r"switchport mode (access|trunk)", line)):
                assign(cfg, "mode", m[1])
            elif os in SWITCHES and line == "switchport mode dot1q-tunnel":
                assign(cfg, "mode", "dot1q-tunnel")
            elif os == "nxos" and (
                m := re.fullmatch(
                    r"switchport vlan mapping ([1-9][0-9]{0,3})(?:-([1-9][0-9]{0,3}))? dot1q-tunnel ([1-9][0-9]{0,3})",
                    line,
                )
            ):
                mapping = {"customer-vlan": number(m[1]), "service-vlan": number(m[3])}
                if m[2]:
                    mapping["customer-end"] = number(m[2])
                append(cfg, "vlan-mapping", mapping)
            elif os == "eos" and line == "switchport dot1q priority tag transmit":
                assign(cfg, "eos-priority-tag-transmit", True)
            elif os == "eos" and (
                m := re.fullmatch(
                    r"switchport dot1q ethertype (0[xX][0-9a-fA-F]{3,4}|[1-9][0-9]{3,4})", line
                )
            ):
                assign(cfg, "eos-dot1q-ethertype", f"0x{int(m[1], 0):04x}")
            elif not xr and (m := re.fullmatch(r"switchport access vlan (\d+)", line)):
                assign(cfg, "access-vlan", number(m[1]))
            elif m := re.fullmatch(
                r"(ip vrf forwarding|vrf forwarding|vrf member|vrf) (\S+)", line
            ):
                valid = {
                    "ios": ("ip vrf forwarding", "vrf forwarding"),
                    "iosxe": ("ip vrf forwarding", "vrf forwarding"),
                    "iosxe_sdwan": ("vrf forwarding",),
                    "nxos": ("vrf member",),
                }.get(os, ("vrf",))
                if m[1] not in valid:
                    return False
                assign(cfg, "vrf", m[2])
            elif m := re.fullmatch(
                r"(ip|ipv4|ipv6) address (\S+)(?: (\d+\.\d+\.\d+\.\d+))?( secondary)?", line
            ):
                family = 6 if m[1] == "ipv6" else 4
                if family == 4:
                    if (
                        (m[1] == "ipv4") != xr
                        or (legacy and not m[3])
                        or (not legacy and not xr and m[3])
                    ):
                        return False
                    prior = any(ip_interface(a).version == 4 for a in cfg.get("address", []))
                    if legacy and m[4] and not prior:
                        # IOS XE can list every secondary before the primary in show running-config.
                        self.awaiting_primary.add(interface_name)
                    elif prior != bool(m[4]) and interface_name not in self.awaiting_primary:
                        raise ConfigError("Missing or ambiguous primary IPv4 address")
                elif m[3] or m[4]:
                    return False
                addr = m[2] if not m[3] else f"{m[2]}/{m[3]}"
                if "/" not in addr:
                    return False
                append(cfg, "address", ip(addr, "interface", family))
                if family == 4 and not m[4] and interface_name in self.awaiting_primary:
                    # Rotate only the IPv4 slots. Preserve secondary order and IPv6 positions.
                    self.awaiting_primary.remove(interface_name)
                    values = cfg["address"]
                    slots = [i for i, value in enumerate(values) if ":" not in value]
                    primary = values[-1]
                    for i in range(len(slots) - 1, 0, -1):
                        values[slots[i]] = values[slots[i - 1]]
                    values[slots[0]] = primary
            else:
                return False
            return True
        if (
            len(s.parents) == 1
            and (m := re.fullmatch(r"vlan (\d+)", parent))
            and number(m[1]) in self.vlans
        ):
            if line.startswith("name "):
                assign(self.vlan(m[1]), "name", line[5:])
                return True
            if os == "nxos" and (fcoe := re.fullmatch(r"fcoe vsan ([0-9]+)", line)):
                vlan = number(m[1])
                if vlan == 1:
                    raise ConfigError("FCoE cannot use VLAN 1")
                if "nxos-fcoe-vsan" in self.vlan(m[1]):
                    raise ConfigError("Duplicate NX-OS FCoE VLAN mapping")
                assign(self.vlan(m[1]), "nxos-fcoe-vsan", number(fcoe[1]))
                return True
        if os == "iosxe_sdwan" and s.parents == ("system",):
            if managed_lan.system_command(os, line, self.managed_lan_state):
                return True
            if sdwan.system_option(self.wan, line):
                return True
            if m := re.fullmatch(r"(host-name|system-ip|site-id|organization-name) (.+)", line):
                key, val = m.groups()
                if key == "host-name":
                    assign(self.system, "hostname", val)
                else:
                    assign(self.wan, key, number(val) if key == "site-id" else val)
                return True
        if xr and s.parents == ("ntp",):
            return self.ntp_cli(line)
        if xr and parent == "router static":
            path = s.parents[1:]
            if not path and re.fullmatch(r"vrf \S+", line):
                return True
            scope = None
            if path and (vrf := re.fullmatch(r"vrf (\S+)", path[0])):
                scope = vrf[1]
                path = path[1:]
            families = {"address-family ipv4 unicast": 4, "address-family ipv6 unicast": 6}
            if not path:
                return line in families
            if (
                len(path) == 1
                and path[0] in families
                and (m := re.fullmatch(r"([a-fA-F0-9:.]+/\d+) (\S+)", line))
            ):
                family = families[path[0]]
                if scope is None:
                    self.route(ip(m[1], "network", family), m[2])
                else:
                    self.vrf_route(scope, m[1], ip(m[2]), family)
                return True
            return False
        if re.fullmatch(r"router bgp \d+", parent):
            if os == "eos" and eos_carrier.consume_bgp(self.eos_vpls, s.parents, line):
                return True
            if evpn.consume(os, self.evpn_state, s):
                if len(s.parents) == 1:
                    self.open_family = s.parents
                return True
            if vpn.consume_bgp(os, self.vpn_instances, s.parents, line):
                return True
            if (
                os in {"iosxr", "nxos"}
                and len(s.parents) == 3
                and (
                    neighbor := re.fullmatch(r"neighbor (\S+)(?: remote-as [0-9]+)?", s.parents[1])
                )
                and (family := family_header(os, s.parents[2]))
            ):
                return self.peer_family(os, neighbor[1], family, line)
            if len(s.parents) == 2:
                if (
                    os in {"iosxr", "nxos"}
                    and (
                        neighbor := re.fullmatch(
                            r"neighbor (\S+)(?: remote-as [0-9]+)?", s.parents[1]
                        )
                    )
                    and (family := family_header(os, line))
                ):
                    return self.peer_family(os, neighbor[1], family)
                if vrf_af := vrf_family_header(os, s.parents[1]):
                    name, vrf = vrf_af
                    return self.bgp_vrf_af(os, vrf, name, line)
                if af := family_header(os, s.parents[1]):
                    return self.bgp_af(af, line)
            if len(s.parents) == 1:
                if process_tuning := bgp_process.parse_cli(os, line):
                    bgp_process.merge(self.bgp, process_tuning)
                    return True
                if os == "iosxr" and (setting := parse_process_setting(os, line)):
                    for key, value in setting.items():
                        assign(self.bgp, key, value)
                    return True
                if os == "iosxr" and line == "bgp graceful-restart":
                    assign(self.bgp, "iosxr-graceful-restart", True)
                    return True
                if os == "ios" and line == "address-family ipv4 mdt":
                    self.open_family = s.parents
                    assign(self.bgp, "ios-ipv4-mdt", True)
                    return True
                if vrf_af := vrf_family_header(os, line):
                    name, vrf = vrf_af
                    self.open_family = s.parents
                    self.vrf_families.setdefault(
                        (os, vrf, name), {"profile": os, "vrf": vrf, "name": name}
                    )
                    return True
                if af := family_header(os, line):
                    if af == "link-state-link-state" and os != "iosxe":
                        return False
                    if af in {"link-state", "link-state-link-state"} and af in self.families:
                        raise ConfigError("Duplicate global BGP Link-State family")
                    self.open_family = s.parents
                    if af in VPN_FAMILIES and af in self.families:
                        raise ConfigError("Duplicate provider VPN family")
                    row = self.family(af)
                    if af in VPN_FAMILIES and os == "iosxe" and line.endswith(" unicast"):
                        row["iosxe-explicit-unicast"] = True
                    if af in {"link-state", "link-state-link-state"} or af in VPN_FAMILIES:
                        row["profile"] = os
                    return True
                if bgp_paths.process_cli(self.bgp, os, line):
                    return True
                if legacy and line == "bgp log-neighbor-changes":
                    assign(self.bgp, "log-neighbor-changes", True)
                    return True
                if os in PEER_ACTIVATION and (prefix := network_prefix(os, line, 4)):
                    append(self.bgp, "network", prefix)
                    return True
                if m := re.fullmatch(r"(bgp )?router-id (\S+)", line):
                    if bool(m[1]) != (legacy or xr):
                        return False
                    assign(self.bgp, "router-id", ip(m[2], family=4))
                    return True
                if not xr and (m := re.fullmatch(r"neighbor (\S+) remote-as (\d+)", line)):
                    return self.peer(m[1], {"remote-as": number(m[2])})
                if os in PEER_ACTIVATION and (m := re.fullmatch(r"neighbor (\S+) (.+)", line)):
                    if policy := bgp_controls.parse_router_policy(os, m[2]):
                        bgp_controls.attach(self.peers.setdefault(ip(m[1]), {}), os, policy)
                        return True
                    if source := update_source(os, m[2]):
                        return self.peer(m[1], source)
                    if controls := bgp_controls.parse_cli(os, m[2]):
                        bgp_controls.attach(self.peers.setdefault(ip(m[1]), {}), os, controls)
                        return True
                    if options := session_options(m[2]):
                        return self.peer(m[1], options)
                if os in {"iosxr", "nxos"} and (m := re.fullmatch(r"neighbor (\S+)", line)):
                    return self.peer(m[1], {})
            if (
                len(s.parents) == 2
                and os in {"iosxr", "nxos"}
                and (m := re.fullmatch(r"neighbor (\S+)(?: remote-as [0-9]+)?", s.parents[1]))
            ):
                if source := update_source(os, line):
                    return self.peer(m[1], source)
                if a := re.fullmatch(r"remote-as (\d+)", line):
                    return self.peer(m[1], {"remote-as": number(a[1])})
                if os == "iosxr" and (
                    timer := re.fullmatch(r"maximum-prefix-restart-time ([0-9]+)", line)
                ):
                    bgp_controls.attach(
                        self.peers.setdefault(ip(m[1]), {}),
                        os,
                        {bgp_controls.XR_SESSION_TIMER: bgp_controls.decimal(timer[1])},
                    )
                    return True
                if options := session_options(line):
                    return self.peer(m[1], options)
        return False

    def vyos(self, s):
        if urpf.consume_vyos_global(s.fields, self.global_source_check):
            return True
        if vyos_mac_learning.consume(s.fields, self.vyos_vpp):
            return True
        if s.fields[:3] == ("set", "service", "tftp-server"):
            return vyos_files.consume(self.file_config, s.fields)
        if self.dhcpv6_config.vyos(s.fields):
            return True
        if self.access.vyos(s):
            return True
        if self.bfd_config.vyos(s):
            return True
        if self.translations.vyos(s.fields) or self.templates.vyos(self, s.fields):
            return True
        if self.relay_parser and self.relay_parser.cli(s):
            return True
        if self.monitoring.vyos(s.fields):
            return True
        if fhrp.vyos(self.system, s.fields):
            return True
        if management.vyos(self.system, s.fields):
            return True
        if self.filters.vyos(s.fields):
            return True
        if self.isis_config.vyos(s.fields):
            return True
        if self.routing_policy.vyos(s.fields) or self.maps.vyos(s.fields):
            return True
        if s.fields[:3] == ("set", "protocols", "bgp"):
            if process_tuning := bgp_process.parse_cli("vyos", " ".join(s.fields)):
                bgp_process.merge(self.bgp, process_tuning)
                return True
        match s.fields:
            case ("set", "protocols", "ospfv3", *parts):
                return ospfv3.vyos(self.v3_processes, parts)
            case ("set", "protocols", "ospf", *parts):
                return ospf.vyos(self.ospf_processes, parts)
            case ("set", "protocols", "nhrp", "tunnel", name, *parts):
                return tunnels.vyos_nhrp(
                    ("set", "protocols", "nhrp", "tunnel", name, *parts), self.interface(name)
                )
            case (
                "set",
                "vrf",
                "name",
                name,
                "protocols",
                "static",
                ("route" | "route6") as kind,
                prefix,
                *parts,
            ):
                if len(parts) >= 2 and parts[0] == "interface":
                    return self.vyos_ports.consume(name, kind, prefix, parts[1], parts[2:])
                return self.vyos_paths.consume(self.scoped_routes, name, kind, prefix, parts)
            case ("set", "vrf", "name", name, "table", table):
                assign(self.instances.setdefault(name, {"name": name}), "table", number(table))
            case ("set", "system", "host-name", name):
                assign(self.system, "hostname", name)
            case ("set", "protocols", "static", ("route" | "route6") as kind, prefix, *parts):
                if len(parts) >= 2 and parts[0] == "interface":
                    return self.vyos_ports.consume(None, kind, prefix, parts[1], parts[2:])
                return self.vyos_paths.consume(self.routes, None, kind, prefix, parts)
            case ("set", "service", "ntp", *path):
                return vyos_ntp.consume(self, path)
            case (
                "set",
                "protocols",
                "bgp",
                "address-family",
                ("ipv4-unicast" | "ipv6-unicast") as af,
                "network",
                prefix,
            ):
                if "/" not in prefix:
                    return False
                append(
                    self.family(af),
                    "network",
                    ip(prefix, "network", 4 if af == "ipv4-unicast" else 6),
                )
            case (
                "set",
                "protocols",
                "bgp",
                "address-family",
                ("ipv4-unicast" | "ipv6-unicast") as af,
                "redistribute",
                source,
                *tail,
            ):
                if source not in {"connected", "static"} or af != "ipv4-unicast":
                    return False
                if tail and (
                    len(tail) != 2
                    or tail[0] != "route-map"
                    or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}", tail[1])
                ):
                    return False
                family = self.family(af)
                field = "redistribute-" + source
                if family.get(field):
                    raise ConfigError("Duplicate BGP redistribution source")
                family["profile"] = "vyos"
                family[field] = True
                if tail:
                    family[field + "-route-map"] = tail[1]
                return True
            case (
                "set",
                "protocols",
                "bgp",
                "address-family",
                family,
                "maximum-paths",
                kind,
                count,
            ):
                if family not in bgp_controls.FAMILIES or kind not in ("ebgp", "ibgp"):
                    return False
                return bgp_paths.vyos(self.family(family), kind, count)
            case ("set", "protocols", "bgp", "system-as", asn):
                assign(self.bgp, "local-as", number(asn))
            case ("set", "protocols", "bgp", "parameters", "router-id", addr):
                assign(self.bgp, "router-id", ip(addr, family=4))
            case ("set", "protocols", "bgp", "neighbor", peer, "remote-as", asn):
                return self.peer(peer, {"remote-as": number(asn)})
            case ("set", "protocols", "bgp", "neighbor", peer, "address-family", family, *control):
                if not control and (family == "link-state" or family in bgp_controls.FAMILIES):
                    if ("vyos", ip(peer), family) in self.peer_families:
                        raise ConfigError("Duplicate VyOS BGP address family activation")
                    return self.peer_family("vyos", peer, family)
                if family not in bgp_controls.FAMILIES:
                    return False
                return self.peer_family("vyos", peer, family, " ".join(control))
            case ("set", "protocols", "bgp", "neighbor", peer, "description", label):
                return self.peer(peer, {"description": label})
            case ("set", "protocols", "bgp", "neighbor", peer, "ebgp-multihop", ttl):
                return self.peer(peer, {"ebgp-multihop": number(ttl)})
            case (
                "set",
                "protocols",
                "bgp",
                "neighbor",
                peer,
                "timers",
                ("keepalive" | "holdtime") as timer,
                value,
            ):
                return self.peer(
                    peer, {"hold-time" if timer == "holdtime" else timer: number(value)}
                )
            case (
                "set",
                "interfaces",
                (
                    "ethernet" | "loopback" | "macsec" | "bonding" | "bridge" | "pseudo-ethernet"
                ) as kind,
                name,
                *tail,
            ):
                if (
                    kind == "ethernet"
                    and not re.fullmatch(r"(eth|lan)\d+", name)
                    or kind == "loopback"
                    and name != "lo"
                    or kind == "bonding"
                    and not re.fullmatch(r"bond[0-9]+", name)
                ):
                    return False
                if kind == "pseudo-ethernet":
                    settings = self.interface(name).setdefault("vyos-anycast", {})
                    if tail == ["anycast-gateway"]:
                        vyos_bridge.add(settings, "anycast-gateway", True)
                        return True
                    if len(tail) == 2 and tail[0] in {"source-interface", "mac"}:
                        vyos_bridge.add(settings, tail[0], tail[1])
                        return True
                if kind == "bridge" and vyos_bridge.consume(self.interface(name), tail):
                    return True
                if kind == "bonding" and vyos_bonding.consume(name, tail, self.interface(name)):
                    return True
                if kind == "macsec":
                    settings = self.interface(name).setdefault("vyos-macsec", {})
                    if tail and tail[0] in {"source-interface", "security"}:
                        return vyos_macsec.security_option(settings, tail)
                if (
                    kind == "ethernet"
                    and tail[:1] == ["vif-s"]
                    and vyos_qinq.consume(self.interface(name), tail)
                ):
                    return True
                if len(tail) >= 2 and tail[0] == "vif":
                    if kind != "ethernet" or not re.fullmatch("[1-9][0-9]{0,3}", tail[1]):
                        return False
                    name += "." + tail[1]
                    assign(self.interface(name), "dot1q", {"outer-id": number(tail[1])})
                    tail = tail[2:]
                    if not tail:
                        return True
                if kind == "ethernet" and all(
                    word and not any(c.isspace() for c in word) for word in tail
                ):
                    command = " ".join(tail)
                    if address_client.consume("vyos", command, self.interface(name)):
                        return True
                    if ethernet.consume(
                        "vyos", name, command, self.interface(name)
                    ) or urpf.consume("vyos", name, command, self.interface(name)):
                        return True
                if kind == "ethernet" and tail == ["ip", "proxy-arp-pvlan"]:
                    assign(self.interface(name), "vyos-proxy-arp-pvlan", True)
                elif len(tail) == 1 and tail[0] == "disable":
                    assign(self.interface(name), "enabled", False)
                elif len(tail) == 2 and tail[0] in {"description", "mtu", "vrf", "address"}:
                    key, val = tail
                    if key == "address":
                        if "/" not in val:
                            return False
                        append(self.interface(name), key, ip(val, "interface"))
                    else:
                        assign(self.interface(name), key, number(val) if key == "mtu" else val)
                else:
                    return False
            case ("set", "interfaces", "tunnel", name, *tail):
                if not re.fullmatch(r"tun[0-9]+", name):
                    return False
                return tunnels.vyos(
                    ("set", "interfaces", "tunnel", name, *tail), self.interface(name)
                )
            case _:
                return False
        return True

    def sonic(self, s):
        table = s.parents[0]
        key = s.command
        fields = s.fields
        if not key:
            return False
        if table == "FEATURE":
            self.sonic_feature_rows.append(sonic_features.parse_row(key, fields))
            return True
        if table in {"AUTO_TECHSUPPORT", "AUTO_TECHSUPPORT_FEATURE"}:
            if not all(isinstance(v, str) for v in fields.values()):
                raise ConfigError("Expected string-valued SONiC techsupport fields")
            rows = self.sonic_techsupport_db.setdefault(table, {})
            if key in rows:
                raise ConfigError("Duplicate SONiC techsupport row")
            rows[key] = dict(fields)
            return True
        if table == "MACSEC_PROFILE":
            self.sonic_macsec_rows.append(sonic_macsec.parse_row(key, fields))
            return True
        if table == "SWITCH_FAST_LINKUP":
            return ethernet.fast_linkup(key, fields, self.system)
        if self.dhcpv6_config.sonic(table, key, fields):
            return True
        if sonic_mirror.consume(self.sonic_mirror_rows, table, key, fields):
            return True
        if self.translations.sonic(table, key, fields):
            return True
        if table in {"POLICER", "REST_SERVER", "DEVICE_METADATA"}:
            self.sonic_services_db.setdefault(table, {})[key] = dict(fields)
            if table == "DEVICE_METADATA" and key == "localhost" and "hostname" in fields:
                assign(self.system, "hostname", fields["hostname"])
            return True
        if table == "BGP_NEIGHBOR_AF":
            tokens = key.split("|")
            if (
                len(tokens) != 3
                or tokens[0] != "default"
                or tokens[2] not in ("ipv4_unicast", "ipv6_unicast")
            ):
                return False
            addr = ip(tokens[1])
            name = tokens[2].replace("_", "-")
            self.peer_family("sonic", addr, name)
            if values := bgp_controls.sonic(fields):
                bgp_controls.attach(
                    self.peer_families["sonic", addr, name]["config"], "sonic", values
                )
            return True
        if table == "BMP":
            return self.monitoring.sonic(key, fields)
        if table in sonic_vrrp.TABLES:
            self.sonic_vrrp_rows.append(sonic_vrrp.parse_row(table, key, fields))
            return True
        if sonic_frr.consume(self.frr, table, key, fields):
            return True
        if table == "PFC_WD":
            if key in self.pfcwd:
                raise ConfigError("Duplicate SONiC PFC watchdog row")
            self.pfcwd[key] = dict(fields)
            return True
        if sonic_qos.consume(self.qos, table, key, fields):
            return True
        if sonic_buffers.consume(self.sonic_buffer_rows, table, key, fields):
            return True
        if tunnels.nvgre_row(self.nvgre, table, key, fields):
            return True
        vxlan_tables = {
            "VXLAN_TUNNEL",
            "VXLAN_TUNNEL_MAP",
            "VXLAN_EVPN_NVO",
            "VRF",
            "VLAN",
            "VLAN_INTERFACE",
        }
        if table in vxlan_tables:
            self.sonic_vxlan_db.setdefault(table, {})[key] = dict(fields)
        if self.relay_parser and self.relay_parser.sonic_row(table, key, fields):
            return True
        if management.sonic(self.system, table, key, fields):
            return True
        if table in {"ACL_TABLE_TYPE", "ACL_TABLE", "ACL_RULE"}:
            return self.filters.sonic(table, key, fields)
        if table in {"VXLAN_TUNNEL", "VXLAN_TUNNEL_MAP", "VXLAN_EVPN_NVO"}:
            return True
        if self.maps.filters.sonic(table, key, fields):
            return True
        if table == "ROUTE_MAP":
            return self.maps.sonic(key, fields)
        if table == "PREFIX_LIST":
            return self.routing_policy.sonic(key, fields)
        if table == "NTP_SERVER" and set(fields) <= {
            "server_address",
            "admin_state",
            "version",
            "iburst",
        }:
            if fields.get("server_address", key) != key:
                raise ConfigError("Mismatched NTP server key")
            options = {}
            if "iburst" in fields:
                options["iburst"] = fields["iburst"]
            if "admin_state" in fields:
                options["admin-state"] = fields["admin_state"]
            if "version" in fields:
                options["version"] = number(fields["version"])
            self.ntp(key, **options)
        elif table in {"PORT", "PORTCHANNEL"}:
            cfg = self.interface(key)
            for k, v in sonic.port_config(table, key, fields).items():
                assign(cfg, k, v)
        elif table == "PORTCHANNEL_MEMBER" and not fields:
            channel, port = sonic.aggregate_member(key)
            assign(self.interface(port), "aggregate-id", channel)
        elif table == "VLAN_MEMBER":
            self.members.append(sonic.vlan_member(key, fields))
        elif table == "VRF" and set(fields) <= {"vni"}:
            cfg = self.instances.setdefault(sonic.vrf_name(key), {"name": key})
            if "vni" in fields:
                assign(cfg, "vni", number(fields["vni"]))
        elif table in sonic.L3_TABLES:
            name, sep, addr = key.partition("|")
            if sonic.interface_table(name) != table:
                return False
            if sep and not fields and "/" in addr:
                append(self.interface(name), "address", ip(addr, "interface"))
            elif not sep and table == "VLAN_SUB_INTERFACE":
                cfg = self.interface(name)
                for attribute, value in sonic.vlan_sub_interface_config(name, fields).items():
                    assign(cfg, attribute, value)
            elif (
                not sep
                and table == "VLAN_INTERFACE"
                and fields
                and set(fields)
                & {"nd_ra_interval", "nd_other_config_flag", "nd_mtu", "proxy_arp", "grat_arp"}
                and set(fields)
                <= {
                    "nd_ra_interval",
                    "nd_other_config_flag",
                    "nd_mtu",
                    "proxy_arp",
                    "grat_arp",
                    "vrf_name",
                }
            ):
                cfg = self.interface(name)
                if "vrf_name" in fields:
                    assign(cfg, "vrf", sonic.vrf_name(fields["vrf_name"]))
                if {"nd_ra_interval", "nd_other_config_flag", "nd_mtu"} & fields.keys():
                    ra = cfg.setdefault("sonic-ra", {"profile": "sonic"})
                    if "nd_ra_interval" in fields:
                        raw = fields["nd_ra_interval"]
                        if not isinstance(raw, str) or not re.fullmatch(r"0|[1-9][0-9]{0,3}", raw):
                            raise ConfigError("Invalid SONiC RA interval")
                        value = int(raw)
                        if not 1 <= value <= 1800:
                            raise ConfigError("Invalid SONiC RA interval")
                        assign(ra, "interval-s", value)
                    if "nd_other_config_flag" in fields:
                        value = fields["nd_other_config_flag"]
                        if value not in {"true", "false"}:
                            raise ConfigError("Invalid SONiC RA O flag")
                        assign(ra, "other-configuration", value == "true")
                    if "nd_mtu" in fields:
                        assign(ra, "nd-mtu", sonic.ra_mtu(fields["nd_mtu"]))
                if "proxy_arp" in fields:
                    assign(cfg, "sonic-proxy-arp", fields["proxy_arp"])
                if "grat_arp" in fields:
                    assign(cfg, "sonic-grat-arp", fields["grat_arp"])
            elif not sep and table == "INTERFACE" and set(fields) & {"mpls", "proxy_arp", "nd_mtu"}:
                if (
                    set(fields) - {"mpls", "vrf_name", "proxy_arp", "nd_mtu"}
                    or ("mpls" in fields and fields["mpls"] not in {"enable", "disable"})
                    or (
                        "proxy_arp" in fields and fields["proxy_arp"] not in {"enabled", "disabled"}
                    )
                ):
                    return False
                cfg = self.interface(name)
                if "mpls" in fields:
                    assign(cfg, "sonic-mpls-enabled", fields["mpls"] == "enable")
                if "proxy_arp" in fields:
                    assign(cfg, "sonic-proxy-arp", fields["proxy_arp"])
                if "vrf_name" in fields:
                    assign(cfg, "vrf", sonic.vrf_name(fields["vrf_name"]))
                if "nd_mtu" in fields:
                    assign(
                        cfg.setdefault("sonic-ra", {"profile": "sonic"}),
                        "nd-mtu",
                        sonic.ra_mtu(fields["nd_mtu"]),
                    )
            elif not sep and table == "PORTCHANNEL_INTERFACE" and "nd_mtu" in fields:
                if set(fields) - {"nd_mtu", "vrf_name"}:
                    return False
                cfg = self.interface(name)
                if "vrf_name" in fields:
                    assign(cfg, "vrf", sonic.vrf_name(fields["vrf_name"]))
                assign(
                    cfg.setdefault("sonic-ra", {"profile": "sonic"}),
                    "nd-mtu",
                    sonic.ra_mtu(fields["nd_mtu"]),
                )
            elif not sep and set(fields) == {"vrf_name"}:
                assign(self.interface(name), "vrf", fields["vrf_name"])
            elif not sep and not fields:
                self.interface(name)
            else:
                return False
        elif (
            table == "VLAN"
            and "vlanid" in fields
            and set(fields) <= {"vlanid", "alias", "admin_status", "mtu"}
        ):
            vid = fields["vlanid"]
            if key != f"Vlan{number(vid)}":
                raise ConfigError("Mismatched SONiC VLAN key")
            cfg = self.vlan(vid)
            if "mtu" in fields:
                assign(cfg, "sonic-mtu", sonic.link_mtu(table, fields["mtu"]))
            if "alias" in fields:
                assign(cfg, "name", fields["alias"])
            if "admin_status" in fields:
                assign(cfg, "enabled", sonic.enabled(fields["admin_status"]))
        elif table == "STATIC_ROUTE":
            for row in sonic_routes.parse_row(key, fields):
                target = self.scoped_routes if "vrf" in row else self.routes
                target.append(row)
        elif (
            table == "BGP_GLOBALS"
            and key == "default"
            and "local_asn" in fields
            and set(fields) <= ({"local_asn", "router_id"} | bgp_paths.SONIC_FIELDS.keys())
        ):
            bgp_paths.sonic(self.bgp, fields)
            assign(self.bgp, "local-as", number(fields["local_asn"]))
            if "router_id" in fields:
                assign(self.bgp, "router-id", ip(fields["router_id"], family=4))
        elif table == "BGP_NEIGHBOR" and "asn" in fields and key.startswith("default|"):
            if set(fields) - {
                "asn",
                "name",
                "holdtime",
                "keepalive",
                "ebgp_multihop",
                "ebgp_multihop_ttl",
            }:
                return False
            if ("ebgp_multihop_ttl" in fields) != ("ebgp_multihop" in fields) or fields.get(
                "ebgp_multihop", "true"
            ) != "true":
                return False
            values = {"remote-as": number(fields["asn"])}
            if "name" in fields:
                values["description"] = fields["name"]
            for native, leaf in (
                ("keepalive", "keepalive"),
                ("holdtime", "hold-time"),
                ("ebgp_multihop_ttl", "ebgp-multihop"),
            ):
                if native in fields:
                    values[leaf] = number(fields[native])
            return self.peer(key[8:], values)
        else:
            return False
        return True


def parse(platform, text, *, mirror_platform: str | None = None):
    """Project native input. A local SPAN module must be supplied explicitly."""
    snapshot = inspect(platform, text)
    from .profiles import projections

    project = Projection(platform)
    extensions = projections(platform)
    if mirror_platform is not None:
        from .mirroring import Projection as MirrorProjection

        extensions["mirroring"] = MirrorProjection(platform, platform=mirror_platform)
    project.aaa = aaa_servers.parse(
        platform, aaa_servers.selected_native(platform, text, snapshot.statements)
    )
    process = {"sonic": project.sonic, "vyos": project.vyos}.get(platform, project.cli)
    statements = snapshot.statements
    if platform in {"ios", "iosxe"}:
        project.maps.nat_selectors = nat44.route_map_names(statements)
    if platform == "iosxr":
        lldp.xr_headers(statements)
    if platform == "iosxe_sdwan":
        sdwan_bfd.check_headers(statements)
        project.sdwan_tunnels = sdwan_bootstrap.tunnel_names(statements)
    if platform in {"ios", "iosxe", "eos"}:
        from .ethernet_ranges import expand as expand_ranges

        statements = expand_ranges(
            statements, eos=platform == "eos", instant_access=platform == "ios"
        )
    # Reserve a complete EOS CPU session for the original chassis model, even
    # when the source precedes the destination or another session interleaves.
    cpu_sessions = (
        {
            m[1]
            for statement in statements
            if not statement.parents
            and (m := re.fullmatch(r"monitor session (\S+) destination cpu", statement.command))
        }
        if platform == "eos"
        else set()
    )
    if "ios-campus-vxlan" in extensions:
        extensions["ios-campus-vxlan"].prepare(statements)
    if "managed-waas" in extensions:
        extensions["managed-waas"].prepare(statements)
    if "ios-instant-access" in extensions:
        statements = extensions["ios-instant-access"].prepare(statements)
    if "ios-te" in extensions:
        extensions["ios-te"].prepare(statements)
    if "flexvpn" in extensions:
        extensions["flexvpn"].prepare(statements)
    if "flow-export" in extensions:
        extensions["flow-export"].prepare(statements)
    if "xr-nat64" in extensions:
        extensions["xr-nat64"].prepare(statements)
    if "xr-snoop" in extensions:
        extensions["xr-snoop"].prepare(statements)
    if "xr-rsvp" in extensions:
        extensions["xr-rsvp"].prepare(statements)
    if "xr-services" in extensions:
        extensions["xr-services"].prepare(statements)
    if "private-vlan" in extensions:
        extensions["private-vlan"].prepare(statements)
    if "eos-interconnect" in extensions:
        extensions["eos-interconnect"].prepare(statements)
    if "nx-te" in extensions:
        extensions["nx-te"].prepare(statements)
    if "nxos-segment" in extensions:
        extensions["nxos-segment"].prepare(statements)
    if platform == "sonic":
        extensions["sonic-mac"].prepare(statements)
        extensions["sonic-bgp"].prepare(statements)
        extensions["sonic-redistribution"].prepare(statements)
    if platform == "sonic" and any(s.parents[0] == "ACL_TABLE_TYPE" for s in statements):
        # JSON object ordering cannot determine whether a custom type resolves.
        statements = sorted(statements, key=lambda s: s.parents[0] != "ACL_TABLE_TYPE")
    snooping_only = vyos_bridge.inventory(statements) if platform == "vyos" else set()
    gretap_names = vyos_l2_tunnel.gretap_names(statements) if platform == "vyos" else set()
    ethernet_gre = iosxe_eogre.device_blocks(statements) if platform == "iosxe" else {}
    flow = extensions.get("flowspec")
    remaining = [ext for ext in extensions.values() if ext is not flow]
    for index, stmt in enumerate(statements):
        if ethernet_gre:
            if not stmt.parents and stmt.command in ethernet_gre:
                cfg = ethernet_gre[stmt.command]
                if cfg["name"] in project.interfaces:
                    raise ConfigError("Conflicting Ethernet over GRE interface")
                project.interfaces[cfg["name"]] = cfg
                continue
            if (
                stmt.parents
                and stmt.parents[0] in ethernet_gre
                and not iosxe_eogre.is_common(stmt.command)
            ):
                # The complete tunnel was validated before consuming its header.
                continue
        if platform == "vyos" and stmt.fields == ("set", "protocols"):
            # Check the complete input, including routes consumed by extensions.
            if sum(s.fields[:2] == stmt.fields for s in statements) != 1:
                raise ConfigError("An empty VyOS protocols node cannot repeat or have children")
            project.vyos_empty_protocols = True
            continue
        if flow and flow.consume(stmt):
            if platform in {"ios", "iosxe"} and stmt.command.startswith("address-family "):
                project.open_family = stmt.parents
            continue
        if platform == "vyos" and vyos_l2_tunnel.consume(
            stmt.fields, gretap_names, project.interface
        ):
            continue
        if (
            platform == "vyos"
            and stmt.fields[:3] == ("set", "interfaces", "bridge")
            and len(stmt.fields) >= 4
            and stmt.fields[3] not in snooping_only
        ):
            if (
                len(stmt.fields) == 7
                and stmt.fields[4:6] == ("member", "interface")
                and stmt.fields[6].startswith("vxlan")
                and extensions["vyos-vxlan"].consume(stmt)
            ):
                continue
            if not project.vyos(stmt):
                raise ConfigError(f"Unsupported VyOS bridge line {stmt.index}")
            continue
        if (
            cpu_sessions
            and not stmt.parents
            and (match := re.match(r"monitor session (\S+) ", stmt.command))
            and match[1] in cpu_sessions
        ):
            if not project.eos_chassis_config.consume(stmt):
                raise ConfigError("Unsupported command for an EOS CPU mirror session")
            continue
        if any(extension.consume(stmt) for extension in remaining):
            continue
        if project.eos_chassis_config.consume(stmt):
            continue
        if aaa_servers.is_statement(platform, stmt):
            continue
        if platform == "iosxr" and (stmt.parents or (stmt.command,))[0] in xr_gateway.ROOTS:
            has_child = index + 1 < len(snapshot.statements) and snapshot.statements[
                index + 1
            ].parents == stmt.parents + (stmt.command,)
            if not xr_gateway.command(project.xr_gateways, stmt, has_child):
                raise ConfigError(f"Unsupported XR gateway line {stmt.index}")
        elif not process(stmt):
            unit = "row" if platform == "sonic" else "line"
            raise ConfigError(f"{platform} {unit} {stmt.index} is outside the typed profile")
    return project.data(extensions)
