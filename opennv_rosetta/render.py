"""Offline candidate renderers. No device connections or implicit configuration resets."""

from __future__ import annotations

import json
import re
from ipaddress import ip_interface, ip_network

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
    catalyst_access,
    cdp,
    cisco_rep,
    dhcp_relay,
    dhcpv6,
    dot1x,
    eem,
    eigrp,
    encapsulation,
    eos_chassis,
    eos_tracking,
    ethernet,
    evpn,
    fhrp,
    file_services,
    filter_native,
    flowspec,
    icmp,
    iosxe_eogre,
    ipoe,
    irb,
    isis,
    l2_protection,
    lacp,
    lldp,
    local_access,
    mac_acl,
    managed_lan,
    managed_nat,
    managed_services,
    managed_switching,
    management,
    nat44,
    nbar,
    neighbor_discovery,
    netconf,
    nexus_mgmt_vrf,
    nxos_fabric,
    nxos_l2vpn,
    object_tracking,
    ospf,
    ospfv3,
    pbr,
    policy,
    port_isolation,
    port_security,
    route_map,
    rpki,
    sdwan,
    sdwan_bootstrap,
    sflow,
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
    xr_sid,
    zones,
)
from .bgp import (
    PEER_ACTIVATION,
    VPN_FAMILIES,
    network_line,
    process_lines,
    render_families,
    render_peer_families,
    render_vrf_families,
    session_lines,
)
from .instances import instances, ipv4_route_command, render_vrf_routes, xr_static_routes
from .macsec import check_binding_interface, check_xe_fallback, policy_lines, transport_lines
from .macsec import lines as macsec_lines
from .model import KEYS, PLATFORMS, ROOT, ConfigError, list_key_fields, ordered_lists, validate
from .parsers import parse
from .switching import SWITCHES, trunk_commands


def _ntp_options(system):
    return {row["address"]: row["config"] for row in system.get("ntp-options", [])}


def _cli(
    os,
    system,
    interfaces,
    vlans,
    routing,
    overlay,
    vrfs,
    policies,
    rules,
    lists,
    protection,
    label_settings=None,
    mac_filters=None,
    sampling=None,
    embedded=(),
    xr_sr=(),
    xr_repairs=(),
    managed_ip=None,
    inspection=None,
    flow_settings=None,
    firewall=None,
    eos_security=None,
    deferred_interfaces=(),
):
    wan = overlay.get("config", {})
    lines = []
    xr = os == "iosxr"
    legacy = os in {"ios", "iosxe", "iosxe_sdwan"}
    isis_links = isis.attachments(os, routing.get("isis-process", []))
    bfd_interfaces = {}
    static_neighbors = []
    bfd_processes = {}
    if config := routing.get("bfd"):
        bfd.validate(config, os)
        for setting in config["setting"]:
            children = bfd.children(setting)
            static_neighbors.extend(bfd.static_lines(setting))
            if "interface" in setting:
                bfd_interfaces[setting["interface"]] = children
            else:
                bfd_processes["router ospf " + setting["process-id"]] = children
    if os == "iosxe_sdwan":
        managed_ip = managed_ip or {}
        if wan or "hostname" in system or "bfd-syslog" in managed_ip:
            lines.append("system")
            if "hostname" in system:
                lines.append(f" host-name {system['hostname']}")
            for key in ("system-ip", "site-id", "organization-name"):
                if key in wan:
                    lines.append(f" {key} {wan[key]}")
            lines.extend(" " + s for s in sdwan.system_lines(wan))
            lines.extend(managed_lan.system_lines(managed_ip))
            if "validator" in wan:
                port = f" port {wan['validator-port']}" if "validator-port" in wan else ""
                lines.append(" vbond " + wan["validator"] + port)
            lines.append("!")
    elif "hostname" in system:
        lines.append(f"hostname {system['hostname']}")
    if features := system.get("nxos-feature"):
        if os != "nxos":
            raise ConfigError("Explicit feature activation requires NX-OS")
        lines.extend(f"feature {name}" for name in features)
    if inspection:
        lines.extend(arp_inspection.render(inspection))
    globals_, protected_ports = l2_protection.render(
        protection,
        nxos_features=system.get("nxos-feature", []),
        interface_rows=interfaces,
        inspection=inspection,
    )
    lines.extend(globals_)
    # Keep the entire DNS list together when a later suffix or server
    # depends on a VRF or source interface declared below.
    client_after_ports = []
    for line in management.lines(os, system):
        if (
            os == "nxos"
            and system.keys() & nexus_mgmt_vrf.NXOS_KEYS
            and line.startswith(("ip domain-", "no ip domain-", "ip name-server "))
        ) or (os in {"ios", "iosxe"} and line.startswith("ip domain list vrf ")):
            client_after_ports.append(line)
        else:
            lines.append(line)
    lines.extend(cdp.global_lines(system))
    lines.extend(managed_switching.global_lines(system))
    if "lacp" in system:
        lines.extend(lacp.global_lines(os, system))
    lines.extend(campus_switch.render(os, system, interfaces))
    mac_ports = {entry["interface"] for entry in (mac_filters or {}).get("mac-binding", [])}
    sample_ports = (
        {entry["name"] for entry in (sampling or {}).get("interface", [])}
        if os in {"ios", "iosxr"}
        else set()
    )
    label_ports = set()
    if label_settings and os in {"ios", "iosxe", "iosxe_sdwan"}:
        label_ports = {entry["name"] for entry in label_settings.get("interface", [])}
    if "dot1x" in system:
        lines.extend(dot1x.global_lines(os, system).splitlines())
    if "icmp" in system:
        lines.extend(icmp.global_lines(os, system))
    lines.extend(ethernet.global_lines(system))
    lines.extend(eos_tracking.lines(system))
    vrf_lines = instances(os, vrfs, routing.get("vrf-static-route", []))
    modern_ios_vrfs = {row["name"] for row in vrfs if row["config"].get("ios-vrf-definition")}
    # A prefix tracker needs its VRF before the tracker. Route maps and scoped
    # routes can in turn depend on a tracker. Preserve the usual order otherwise.
    if any("vrf" in row for row in system.get("route-track", [])):
        lines.extend(vrf_lines)
        vrf_lines = []
    lines.extend(object_tracking.lines(system))
    lines.extend(fhrp.global_lines(os, system))
    lines.extend(acl.render(os, lists))
    if firewall:
        # Firewall classes can refer to ACLs and must precede port membership.
        lines.extend(zones.render(os, firewall).splitlines())
    embedded_ports = {}
    embedded_vlans = {}
    embedded_bgp = []
    flow_commands = []
    for module, settings in embedded:
        if module is managed_services:
            # Global service definitions are emitted once alongside the SD-WAN overlay.
            for port in settings.get("appqoe", {}).get("service-interface", []):
                command = (
                    " service-insertion appqoe"
                    if port["enabled"]
                    else " no service-insertion appqoe"
                )
                embedded_ports.setdefault(port["name"], []).append(command)
            continue
        if module is rpki:
            # CLI cache commands share the BGP process with peers and families.
            embedded_bgp.extend(rpki.render(os, settings).splitlines())
            continue
        # Some standalone renderers include attachments. Emit only their
        # definitions here so each binding stays inside its single port stanza.
        definitions = getattr(module, "render_definitions", None) or module.render
        if hasattr(module, "vlan_commands"):
            for tag, commands in module.vlan_commands(os, settings).items():
                embedded_vlans.setdefault(tag, []).extend(commands)
        elif hasattr(module, "vlan_ids"):
            for tag in module.vlan_ids(settings):
                embedded_vlans.setdefault(tag, []).extend(module.vlan_lines(os, tag, settings))
        elif hasattr(module, "vlan_lines"):
            for item in settings.get("cisco-vlan-vni", []):
                tag = item["vlan"]
                embedded_vlans.setdefault(tag, []).extend(module.vlan_lines(os, tag, settings))
        if hasattr(module, "bgp_lines"):
            embedded_bgp.extend(module.bgp_lines(settings))
        commands = definitions(os, settings).splitlines()
        if os == "iosxe_sdwan" and "visibility" in settings:
            if not commands or commands[0] != "policy":
                raise ConfigError("Expected managed flow visibility under policy")
            flow_commands = commands[1:]
        else:
            lines.extend(commands)
        if index := getattr(module, "interface_commands", None):
            for name, commands in index(os, settings).items():
                embedded_ports.setdefault(name, []).extend(" " + line for line in commands)
            continue
        for name in module.interface_names(settings):
            commands = module.interface_lines(os, name, settings)
            embedded_ports.setdefault(name, []).extend(" " + line for line in commands)
    if "eos-entropy-source" in system:
        lines.extend(["management security", " entropy source hardware", "!"])
    lines.extend(management.classic_netconf_lines(os, system))
    lines.extend(policy_lines(os, policies, eos_security))
    lines.extend(policy.render(os, rules))
    lines.extend(route_map.render(os, rules))
    lines.extend(vrf_lines)
    if servers := system.get("ntp-server"):
        if xr:
            lines.append("ntp")
        attributes = _ntp_options(system)
        for server in servers:
            cfg = attributes.get(server, {})
            suffix = ""
            if "vrf" in cfg:
                if os != "nxos" or len(cfg) != 1:
                    raise ConfigError("Unsupported NTP VRF combination")
                suffix = " use-vrf " + cfg["vrf"]
            if os == "iosxe_sdwan" and cfg.get("prefer"):
                suffix += " prefer"
            if "version" in cfg:
                suffix += f" version {cfg['version']}"
            if cfg.get("prefer") and os != "iosxe_sdwan":
                suffix += " prefer"
            lines.append((" server " if xr else "ntp server ") + server + suffix)
        if xr:
            lines.append("!")
    for row in vlans:
        if os not in SWITCHES | {managed_switching.PROFILE}:
            raise ConfigError("VLAN database unavailable on this target profile")
        lines.append(f"vlan {row['vlan-id']}")
        lines.extend(" " + cmd for cmd in embedded_vlans.pop(row["vlan-id"], ()))
        lines.extend(nxos_fabric.vlan_lines(os, row["config"]))
        if "name" in row["config"]:
            lines.append(" name " + row["config"]["name"])
        lines.append("!")
    flow_ports = {port["name"] for port in (flow_settings or {}).get("interface", [])}
    flow_process, flow_peers = flowspec.cli_groups(os, flow_settings)
    for row in interfaces:
        cfg = row["config"]
        start = len(lines)
        lines.append(
            "interface "
            + row["name"]
            + (" l2transport" if "xr-efp" in cfg or "xr-l2transport" in cfg else "")
        )
        if "iosxe-eogre" in cfg:
            # Emit the validated Ethernet tunnel once, including its inner IP assignment.
            if "description" in cfg:
                lines.append(" description " + cfg["description"])
            if "mtu" in cfg:
                lines.append(f" mtu {cfg['mtu']}")
            lines.extend(iosxe_eogre.render(iosxe_eogre.from_interface(cfg)).splitlines()[1:])
            if "enabled" in cfg:
                lines.append(" no shutdown" if cfg["enabled"] else " shutdown")
            lines.append("!")
            continue
        if "xr-efp" in cfg:
            lines.extend(xr_services.lines(cfg["xr-efp"]))
        if "storm-control" in cfg:
            lines.extend(" " + command for command in storm_control.lines(os, row["name"], cfg))
        if "ethernet" in cfg:
            lines.extend(" " + line for line in ethernet.lines(cfg["ethernet"]))
        if "sdwan-tunnel" in cfg:
            lines.extend(sdwan_bootstrap.lines(os, cfg))
        if "ip-tunnel" in cfg:
            lines.extend(tunnels.render_cli(os, row["name"], cfg["ip-tunnel"]))
        if "description" in cfg:
            lines.append(" description " + cfg["description"])
        if "irb-gateway" in cfg:
            lines.extend(irb.lines(os, cfg))
        if "dot1q" in cfg:
            lines.append(encapsulation.render(os, cfg))
        if "nat44-role" in cfg:
            lines.append(" ip nat " + cfg["nat44-role"]["side"])
        lines.extend(managed_nat.interface_lines(cfg))
        lines.extend(managed_lan.interface_lines(cfg))
        if "routed" not in cfg:
            lines.extend(acl.attachments(os, cfg))
        if "ios-ip-split-horizon" in cfg:
            if os not in {"ios", "iosxe"}:
                raise ConfigError("IP split horizon requires IOS or standalone IOS XE")
            lines.append((" " if cfg["ios-ip-split-horizon"] else " no ") + "ip split-horizon")
        if "cdp-enabled" in cfg:
            cdp_command = management.cdp_interface_command(os, row["name"])
            lines.append((" " if cfg["cdp-enabled"] else " no ") + cdp_command)
        if "eos-vmtracer-vmware-esx" in cfg:
            prefix = " " if cfg["eos-vmtracer-vmware-esx"] else " no "
            lines.append(prefix + "vmtracer vmware-esx")
        if cdp.BINDING in cfg:
            lines.append(" " + cdp.APPLY + cfg[cdp.BINDING])
        lines.extend(lldp.port_lines(os, row["name"], cfg))

        lines.extend(eigrp.interface_lines(cfg))
        if "ios-ospf-lfa" in cfg:
            if os != "ios":
                raise ConfigError("Classic OSPF LFA interface settings require IOS")
            for role in ("candidate", "protection"):
                if role in cfg["ios-ospf-lfa"]:
                    suffix = "" if cfg["ios-ospf-lfa"][role] else " disable"
                    lines.append(f" ip ospf fast-reroute per-prefix {role}{suffix}")
        if "linksec-policy" in cfg:
            if os != "ios":
                raise ConfigError("No matching classic IOS LinkSec policy")
            lines.append(" authentication linksec policy " + cfg["linksec-policy"])
        if "macsec-transport" in cfg:
            lines.extend(transport_lines(os, cfg["macsec-transport"]))
        if "managed-macsec" in cfg:
            if os != "iosxe_sdwan":
                raise ConfigError("Controller-owned MACsec reference requires managed XE")
            lines.extend(macsec_lines(os, cfg["managed-macsec"]))
        if "macsec" in cfg:
            if os == "iosxe_sdwan":
                raise ConfigError("Managed MACsec needs an explicit controller binding")
            check_binding_interface(os, row["name"])
            if os == "iosxe":
                check_xe_fallback(row["name"], cfg["macsec"])
            lines.extend(macsec_lines(os, cfg["macsec"]))
        if cfg.get("macsec-transport", {}).get("wan-enabled"):
            lines.append(" macsec")
        if "routed" in cfg:
            lines.append(" no switchport" if cfg["routed"] else " switchport")
            lines.extend(acl.attachments(os, cfg))
        lines.extend(nxos_fabric.interface_lines(os, cfg))
        if row["name"] in flow_ports:
            lines.append(" flow-spec ipv4 ipv6")
        # Apply the redirect setting before timers can start BFD echo.
        bfd_port = bfd_interfaces.pop(row["name"], [])
        early_icmp = bool(bfd_port and os in {"ios", "iosxe"} and "ipv4-icmp" in cfg)
        if early_icmp:
            lines.extend(" " + command for command in icmp.lines(os, row["name"], cfg))
        lines.extend(bfd_port)
        lines.extend(isis_links.pop(row["name"], []))
        if cfg.get("eos-isis-passive"):
            lines.append(" isis passive")
        if "mode" in cfg:
            if cfg["mode"] == "dot1q-tunnel" and os not in {"ios", "iosxe", "nxos", "eos"}:
                raise ConfigError("No dot1q tunnel switchport mapping for this target")
            lines.append(" switchport mode " + cfg["mode"])
        elif cfg.get("dtp-mode"):
            lines.append(" switchport mode dynamic " + cfg["dtp-mode"])
        if "vlan-mapping" in cfg:
            if os != "nxos":
                raise ConfigError("Selective QinQ mapping requires NX-OS")
            for mapping in cfg["vlan-mapping"]:
                suffix = f"-{mapping['customer-end']}" if "customer-end" in mapping else ""
                lines.append(
                    f" switchport vlan mapping {mapping['customer-vlan']}{suffix} dot1q-tunnel {mapping['service-vlan']}"
                )
        if "eos-priority-tag-transmit" in cfg:
            if os != "eos" or cfg.get("mode") != "dot1q-tunnel":
                raise ConfigError("EOS priority tagging requires a dot1q tunnel port")
            lines.append(" switchport dot1q priority tag transmit")
        if "eos-dot1q-ethertype" in cfg:
            if os != "eos":
                raise ConfigError("EOS dot1q ethertype requires the EOS profile")
            lines.append(" switchport dot1q ethertype " + cfg["eos-dot1q-ethertype"])
        if "access-vlan" in cfg:
            lines.append(f" switchport access vlan {cfg['access-vlan']}")
        if catalyst_access.VOICE in cfg:
            lines.append(" " + catalyst_access.voice_line(cfg))
        if {"trunk-allowed", "native-vlan", "edge-port"}.intersection(
            cfg
        ) and os not in SWITCHES | {managed_switching.PROFILE}:
            raise ConfigError("No switchport mapping for this target")
        if "native-vlan" in cfg:
            lines.append(f" switchport trunk native vlan {cfg['native-vlan']}")
        if "trunk-allowed" in cfg:
            lines.extend(trunk_commands(cfg["trunk-allowed"]))
        if "rep" in cfg:
            lines.extend(" " + line for line in cisco_rep.lines(cfg["rep"]))
        if cfg.get("dtp-nonegotiate"):
            lines.append(" switchport nonegotiate")
        if "dot1x" in cfg:
            lines.extend(dot1x.lines(os, row["name"], cfg).splitlines())
        if "port-security" in cfg:
            lines.extend(" " + line for line in port_security.lines(os, row["name"], cfg))
        lines.extend(" " + line for line in port_isolation.lines(os, cfg))
        if row["name"] in mac_ports:
            lines.extend(
                " " + line.rstrip("\n")
                for line in mac_acl.interface_lines(os, row["name"], mac_filters)
            )
        if row["name"] in sample_ports:
            lines.extend(" " + line for line in sflow.interface_lines(os, row["name"], sampling))
        lines.extend(protected_ports.get(row["name"], ()))
        lines.extend(xr_bundle.interface_lines(os, row["name"], cfg))
        if portfast := cfg.get("eos-portfast"):
            lines.append(
                " spanning-tree portfast" + ("" if portfast == "enabled" else " " + portfast)
            )
        if "eos-bpdu-guard" in cfg:
            lines.append(
                " spanning-tree bpduguard " + ("enable" if cfg["eos-bpdu-guard"] else "disable")
            )
        if "edge-port" in cfg:
            if os == "eos" or not cfg["edge-port"]:
                raise ConfigError("Unsupported spanning tree edge setting")
            lines.append(
                " spanning-tree port type edge" if os == "nxos" else " spanning-tree portfast"
            )
        if guard := cfg.get("ios-bpdu-guard"):
            lines.append(
                " spanning-tree bpduguard " + ("enable" if guard["enabled"] else "disable")
            )
        if edge := cfg.get("stp-edge-mode"):
            if os == "nxos":
                lines.append(" spanning-tree port type edge trunk")
            else:
                lines.append(" spanning-tree portfast " + edge["form"].replace("-", " "))
        if bpdu_filter := cfg.get("stp-bpdu-filter"):
            lines.append(
                " spanning-tree bpdufilter " + ("enable" if bpdu_filter["enabled"] else "disable")
            )
        if guard := cfg.get("stp-guard"):
            lines.append(" spanning-tree guard " + guard["mode"])
        if "nxos-bpdu-guard" in cfg:
            lines.append(
                " spanning-tree bpduguard " + ("enable" if cfg["nxos-bpdu-guard"] else "disable")
            )
        lines.extend(managed_switching.interface_lines(cfg))
        if group := cfg.get("channel-group"):
            if not xr and os not in SWITCHES | {managed_switching.PROFILE}:
                raise ConfigError("No link aggregation mapping for this target")
            keyword = "bundle id" if xr else "channel-group"
            lines.append(f" {keyword} {group['id']} mode {group['mode']}")
        if "lacp" in cfg:
            lines.extend(" " + cmd for cmd in lacp.lines(os, row["name"], cfg))
        if "vrf" in cfg:
            vrf = {
                "ios": ("vrf forwarding" if cfg["vrf"] in modern_ios_vrfs else "ip vrf forwarding"),
                "iosxe": "vrf forwarding",
                "iosxe_sdwan": "vrf forwarding",
                "nxos": "vrf member",
            }.get(os, "vrf")
            lines.append(f" {vrf} {cfg['vrf']}")
        if "mtu" in cfg:
            lines.append(f" mtu {cfg['mtu']}")
        if os == "iosxr":
            for key, command in ethernet.XR_MTU.items():
                if key in cfg:
                    lines.append(f" {command} {cfg[key]}")
        lines.extend(" " + line for line in address_client.lines(os, cfg))
        seen = False
        for addr in cfg.get("address", []):
            iface = ip_interface(addr)
            if iface.version == 6:
                lines.append(f" ipv6 address {addr}")
            else:
                pair = f"{iface.ip} {iface.netmask}" if legacy or xr else addr
                command = "ipv4" if xr else "ip"
                lines.append(f" {command} address {pair}" + (" secondary" if seen else ""))
                seen = True
        if "nxos-ospf-passive" in cfg:
            if os != "nxos":
                raise ConfigError("Nexus OSPF interface override requires NX-OS")
            prefix = " " if cfg["nxos-ospf-passive"] else " no "
            lines.append(prefix + "ip ospf passive-interface")
        lines.extend(nat44.eos_interface_lines(cfg))
        if "nxos-ospf-timers" in cfg:
            if os != "nxos":
                raise ConfigError("NX-OS interface timers require NX-OS")
            lines.extend(
                " ip ospf " + option for option in ospf.timer_lines(cfg["nxos-ospf-timers"])
            )
        if "ospfv2" in cfg:
            lines.append(ospf.interface_line(os, cfg["ospfv2"]))
        lines.extend(ospf.interface_control_lines(os, cfg))
        if member := cfg.get("zone-member"):
            lines.append(" zone-member security " + member["zone"])
        if "xe-utd-enabled" in cfg:
            lines.append(" utd enable")
        if "ios-nat64-interface" in cfg:
            lines.append(" nat64 enable")
        lines.extend(embedded_ports.pop(row["name"], ()))
        lines.extend(pbr.interface_lines(os, cfg))
        if row["name"] in label_ports:
            lines.append(" mpls bgp forwarding" if os == "iosxe_sdwan" else " mpls ip")
        if nbar.KEY in cfg:
            lines.extend(" " + command for command in nbar.lines(os, row["name"], cfg))
        if "ipv4-icmp" in cfg and not early_icmp:
            lines.extend(" " + command for command in icmp.lines(os, row["name"], cfg))
        if "urpf" in cfg:
            lines.extend(" " + command for command in urpf.lines(os, row["name"], cfg))
        if "ospfv3" in cfg:
            lines.extend(ospfv3.interface_lines(os, cfg["ospfv3"]))
        lines.extend(fhrp.interface_lines(os, cfg))
        lines.extend(neighbor_discovery.render(os, cfg.get("neighbor-discovery")))
        if "enabled" in cfg:
            lines.append(" no shutdown" if cfg["enabled"] else " shutdown")
        lines.extend(ipoe.lines(os, row["name"], cfg))
        # A port whose only setting comes after its policy needs no empty stanza.
        if row["name"] in deferred_interfaces and len(lines) == start + 1:
            lines.pop()
        else:
            lines.append("!")
    lines.extend(client_after_ports)
    lines.extend(sdwan.lines(overlay, flow_commands=flow_commands))
    lines.extend(xr_gateway.lines(os, routing.get("xr-gateway", [])))
    lines.extend(eigrp.settings(os, routing.get("eigrp-process", [])))
    lines.extend(isis.settings(os, routing.get("isis-process", []), xr_sr=xr_sr))
    for ospf_line in ospf.settings(os, routing.get("ospfv2-process", []), xr_repairs=xr_repairs):
        lines.append(ospf_line)
        lines.extend(bfd_processes.pop(ospf_line, []))
    if isis_links:
        raise ConfigError("IS-IS attachment requires a matching interface")
    if embedded_vlans:
        raise ConfigError("Fabric mapping requires its VLAN declaration")
    if embedded_bgp and "bgp" not in routing:
        raise ConfigError("BGP-scoped configuration requires a BGP process")
    if embedded_ports:
        raise ConfigError("Missing interface for a bound feature")
    if bfd_interfaces or bfd_processes:
        raise ConfigError("BFD requires a matching interface or routing process")
    lines.extend(ospfv3.settings(os, routing.get("ospfv3-process", [])))
    lines.extend(static_neighbors)
    scoped_routes = routing.get("vrf-static-route", [])
    routes = routing.get("static-route", [])
    if xr:
        lines.extend(xr_static_routes(routes, scoped_routes))
        routes = []
    else:
        lines.extend(render_vrf_routes(os, scoped_routes))
    for version in (4, 6):
        subset = [r for r in routes if ip_network(r["prefix"]).version == version]
        for route in subset:
            prefix, hop = route["prefix"], route["next-hop"]
            if version == 6:
                lines.append(f"ipv6 route {prefix} {hop}")
            elif legacy:
                lines.append(ipv4_route_command(route))
            else:
                distance = f" {route['distance']}" if "distance" in route else ""
                tracking = " track bfd" if route.get("track-bfd") else ""
                lines.append(f"ip route {prefix} {hop}{tracking}{distance}")
    monitoring = routing.get("bmp")
    if monitoring and xr:
        lines.extend(bmp.render(monitoring))
    if bgp := routing.get("bgp"):
        cfg = bgp["config"]
        if "iosxr-graceful-restart" in cfg:
            if os != "iosxr" or cfg["iosxr-graceful-restart"] is not True:
                raise ConfigError("BGP graceful restart is bound to IOS XR")
        lines.append(f"router bgp {cfg['local-as']}")
        if os == "nxos" and any(af["name"] == "link-state" for af in bgp.get("afi-safi", [])):
            lines.append(" address-family link-state")
        monitored = {}
        if monitoring and not xr:
            lines.extend(bmp.render(monitoring))
            monitored = {r["address"]: r["target"] for r in monitoring.get("monitored-peer", [])}
        if "router-id" in cfg:
            command = "bgp router-id" if legacy or xr else "router-id"
            lines.append(f" {command} {cfg['router-id']}")
        if cfg.get("iosxr-graceful-restart"):
            lines.append(" bgp graceful-restart")
        lines.extend(process_lines(os, cfg))
        if "process-tuning" in cfg:
            lines.extend(bgp_process.lines(os, cfg["process-tuning"]))
        lines.extend(bgp_paths.process_lines(cfg, os))
        if cfg.get("log-neighbor-changes") and legacy:
            lines.append(" bgp log-neighbor-changes")
        for prefix in cfg.get("network", []):
            if os not in PEER_ACTIVATION:
                raise ConfigError("Target requires explicit address families")
            lines.append(" " + network_line(os, prefix))
        fabric = bgp.get("evpn", {})
        nested = {r["address"]: r for r in fabric.get("evpn-peer", [])} if os in evpn.NESTED else {}
        if os in evpn.NESTED:
            lines.extend(evpn.global_lines(os, fabric))
        provider = xr and any(f["name"] in VPN_FAMILIES for f in bgp.get("afi-safi", []))
        if provider:
            lines.extend(render_families(os, bgp))
        lines.extend(vpn.bgp_lines(os, bgp))
        lines.extend(bgp_templates.render(os, bgp))
        if xr:
            lines.extend(flow_process)
        for peer in bgp.get("neighbor", []):
            if binding := peer["config"].get("inherit-session"):
                if peer["address"] in monitored:
                    raise ConfigError("Inherited peers with monitoring are outside the profile")
                lines.extend(bgp_templates.binding_lines(os, peer["address"], binding))
                continue
            name, asn = peer["address"], peer["config"]["remote-as"]
            if xr or os == "nxos":
                lines.extend([f" neighbor {name}", f"  remote-as {asn}"])
            else:
                lines.append(f" neighbor {name} remote-as {asn}")
            lead = "  " if xr or os == "nxos" else f" neighbor {name} "
            if source := peer["config"].get("update-source"):
                lines.append(lead + "update-source " + source["interface"])
            lines.extend(session_lines(peer["config"], lead))
            lines.extend(bgp_controls.lines(os, peer["config"], lead))
            if name in monitored:
                command = "bmp-activate-server" if os == "nxos" else "bmp-activate server"
                lines.append(f"{lead}{command} {monitored[name]}")
            lines.extend(render_peer_families(os, peer))
            lines.extend(flow_peers.get(name, []))
            if name in nested:
                lines.extend(evpn.peer_lines(os, nested[name]))
        lines.extend(" " + cmd for cmd in embedded_bgp)
        if os in evpn.FLAT:
            lines.extend(evpn.global_lines(os, fabric))
        if "eos-vpls" in bgp:
            lines.append(" address-family vpls")
            lines.extend(
                "  neighbor " + address + " activate"
                for address in bgp["eos-vpls"].get("active-peer", [])
            )
        if not provider:
            lines.extend(render_families(os, bgp))
        lines.extend(render_vrf_families(os, bgp))
        if not xr:
            lines.extend(flow_process)
        if cfg.get("ios-ipv4-mdt"):
            if os != "ios":
                raise ConfigError("MDT family selection requires classic IOS")
            lines.extend([" address-family ipv4 mdt", " exit-address-family"])
        lines.append("!")
    return "".join(line + "\n" for line in lines)


def _vyos(system, interfaces, vlans, routing):
    if vlans:
        raise ConfigError("VyOS VLANs require explicit parent interface mapping")
    lines = []
    if "hostname" in system:
        lines.append(f"set system host-name {system['hostname']}")
    if "ntp-ptp" in system:
        lines.append("set service ntp ptp")
    if "ntp-ptp-port" in system:
        lines.append(f"set service ntp ptp port {system['ntp-ptp-port']}")
    lines.extend(management.lines("vyos", system))
    lines.extend(fhrp.global_lines("vyos", system))
    lines.extend(vyos_ntp.lines(system))
    for row in interfaces:
        name = row["name"]
        cfg = row["config"]
        if settings := cfg.get(vyos_l2_tunnel.KEY):
            kind = "geneve" if settings["encapsulation"] == "geneve" else "tunnel"
            base = f"set interfaces {kind} {name}"
            lines.extend(vyos_l2_tunnel.lines(base, settings))
        elif "ip-tunnel" in cfg:
            base = f"set interfaces tunnel {name}"
            lines.extend(tunnels.render_vyos(name, cfg["ip-tunnel"]))
        elif "vyos-macsec" in cfg:
            base = f"set interfaces macsec {name}"
            lines.extend(vyos_macsec.render(base, cfg["vyos-macsec"]))
        elif "vyos-anycast" in cfg:
            base = f"set interfaces pseudo-ethernet {name}"
            gateway = cfg["vyos-anycast"]
            lines.extend(
                [
                    f"{base} source-interface {gateway['source-interface']}",
                    f"{base} mac {gateway['mac']}",
                    f"{base} anycast-gateway",
                ]
            )
        elif "vyos-bridge" in cfg:
            base = f"set interfaces bridge {name}"
            lines.extend(vyos_bridge.render(base, cfg["vyos-bridge"]))
        elif "vyos-bonding" in cfg:
            if not re.fullmatch(r"bond[0-9]+", name):
                raise ConfigError("Invalid VyOS bond name")
            base = f"set interfaces bonding {name}"
            lines.extend(vyos_bonding.render(base, cfg["vyos-bonding"]))
        elif "dot1q" in cfg:
            base = encapsulation.vyos_base(name, cfg)
            if set(cfg) == {"name", "dot1q"}:
                lines.append(base)
        else:
            if name != "lo" and not re.fullmatch("(eth|lan)[0-9]+", name):
                raise ConfigError("Unmapped VyOS interface name")
            kind = "loopback" if name == "lo" else "ethernet"
            base = f"set interfaces {kind} {name}"
        if "description" in cfg:
            lines.append(f"{base} description '{cfg['description']}'")
        for key in ("vrf", "mtu"):
            if key in cfg:
                lines.append(f"{base} {key} {cfg[key]}")
        for addr in cfg.get("address", []):
            lines.append(f"{base} address {addr}")
        lines.extend(f"{base} {line}" for line in address_client.lines("vyos", cfg))
        if "ethernet" in cfg:
            lines.extend(base + " " + line for line in ethernet.lines(cfg["ethernet"]))
        if "urpf" in cfg:
            lines.extend(urpf.lines("vyos", name, cfg))
        if cfg.get("vyos-proxy-arp-pvlan"):
            if not base.startswith("set interfaces ethernet "):
                raise ConfigError("Local proxy ARP requires VyOS Ethernet or VIF")
            lines.append(base + " ip proxy-arp-pvlan")
        if cfg.get("enabled") is False:
            lines.append(base + " disable")
        if cfg.get("enabled") is True:
            raise ConfigError("Explicit VyOS enable requires a delete operation")
        if "vyos-qinq" in cfg:
            lines.extend(vyos_qinq.render(name, cfg["vyos-qinq"]))
    if "bfd" in routing:
        lines.extend(bfd.render("vyos", routing["bfd"]))
    lines.extend(ospf.settings("vyos", routing.get("ospfv2-process", [])))
    lines.extend(isis.settings("vyos", routing.get("isis-process", [])))
    lines.extend(ospfv3.settings("vyos", routing.get("ospfv3-process", [])))
    lines.extend(vyos_interface_route.lines(routing.get("vyos-interface-route", [])))
    for key in ("vrf-static-route", "static-route"):
        for route in routing.get(key, []):
            if route["next-hop"] == "Null0":
                raise ConfigError("VyOS requires an explicit discard mapping")
            lines.extend(vyos_static.lines(route))
    if bgp := routing.get("bgp"):
        cfg = bgp["config"]
        bgp_paths.options(cfg, "vyos")
        lines.extend(render_families("vyos", bgp))
        lines.append(f"set protocols bgp system-as {cfg['local-as']}")
        if "router-id" in cfg:
            lines.append("set protocols bgp parameters router-id " + cfg["router-id"])
        if "process-tuning" in cfg:
            lines.extend(bgp_process.lines("vyos", cfg["process-tuning"]))
        lines.extend(bgp_templates.render("vyos", bgp))
        for peer in bgp.get("neighbor", []):
            if binding := peer["config"].get("inherit-session"):
                lines.extend(bgp_templates.binding_lines("vyos", peer["address"], binding))
                continue
            lines.append(
                f"set protocols bgp neighbor {peer['address']} remote-as {peer['config']['remote-as']}"
            )
            cfg = peer["config"]
            base = f"set protocols bgp neighbor {peer['address']} "
            for af in peer.get("neighbor-afi-safi", []):
                if af["profile"] != "vyos":
                    raise ConfigError("Wrong VyOS BGP peer family profile")
                if af["config"] == {"activate": True}:
                    lines.append(base + "address-family " + af["name"])
                    continue
                lines.extend(
                    bgp_controls.lines(
                        "vyos", af["config"], base + "address-family " + af["name"] + " "
                    )
                )
            if "description" in cfg:
                lines.append(base + f"description '{cfg['description']}'")
            for leaf, native in (
                ("ebgp-multihop", "ebgp-multihop"),
                ("keepalive", "timers keepalive"),
                ("hold-time", "timers holdtime"),
            ):
                if leaf in cfg:
                    lines.append(base + f"{native} {cfg[leaf]}")
    return "".join(line + "\n" for line in lines)


def _sonic(
    system,
    interfaces,
    vlans,
    routing,
    vrfs,
    members,
    rules,
    filters,
    overlays,
    qos,
    pfcwd,
    buffers,
    services,
    feature_rows,
    techsupport,
    macsec_profiles,
    mirroring,
):
    result = sonic_qos.render(qos)
    if pfcwd:
        result["PFC_WD"] = sonic_pfcwd.render(pfcwd)
    if macsec_profiles:
        result["MACSEC_PROFILE"] = sonic_macsec.render(macsec_profiles)
    result.update(sonic_buffers.render(buffers) if buffers else {})
    if "ethernet" in system:
        result["SWITCH_FAST_LINKUP"] = {
            "GLOBAL": {
                k.replace("-", "_"): str(v) for k, v in system["ethernet"]["fast-linkup"].items()
            }
        }
    result.update(sonic_vrrp.render(routing.get("sonic-vrrp", [])))
    result.update(sonic_frr.render(routing.get("sonic-frr", {})))
    result.update(sonic_mirror.render(mirroring) if mirroring else {})
    if "bmp" in routing:
        result.update(bmp.render(routing["bmp"]))
    if filters:
        filter_native.render("sonic", filters, result)
    policy.render("sonic", rules, result)
    route_map.render("sonic", rules, result)
    for row in vrfs:
        cfg = row["config"]
        fields = {"vni": str(cfg["vni"])} if "vni" in cfg else {}
        result.setdefault("VRF", {})[sonic.vrf_name(row["name"])] = fields
    if "hostname" in system:
        result["DEVICE_METADATA"] = {"localhost": {"hostname": system["hostname"]}}
    if "ntp-server" in system:
        result["NTP_SERVER"] = {n: {} for n in system["ntp-server"]}
        for addr, cfg in _ntp_options(system).items():
            fields = result["NTP_SERVER"][addr]
            if "admin-state" in cfg:
                fields["admin_state"] = cfg["admin-state"]
            if "version" in cfg:
                fields["version"] = str(cfg["version"])
            if "iburst" in cfg:
                fields["iburst"] = cfg["iburst"]
    management.sonic_db(system, result)
    for row in interfaces:
        sonic.write_interface(result, row)
    for row in vlans:
        vid = str(row["vlan-id"])
        vlan = {"vlanid": vid}
        if "name" in row["config"]:
            vlan["alias"] = row["config"]["name"]
        if "enabled" in row["config"]:
            vlan["admin_status"] = "up" if row["config"]["enabled"] else "down"
        if "sonic-mtu" in row["config"]:
            vlan["mtu"] = str(row["config"]["sonic-mtu"])
        result.setdefault("VLAN", {})["Vlan" + vid] = vlan
    for row in members:
        key = f"Vlan{row['vlan-id']}|{row['interface']}"
        result.setdefault("VLAN_MEMBER", {})[key] = {"tagging_mode": row["tagging-mode"]}
    if routes := sonic_routes.render(routing):
        result["STATIC_ROUTE"] = routes
    if bgp := routing.get("bgp"):
        cfg = bgp["config"]
        fields = {"local_asn": str(cfg["local-as"])}
        if "router-id" in cfg:
            fields["router_id"] = cfg["router-id"]
        fields.update(bgp_paths.sonic_fields(cfg))
        result["BGP_GLOBALS"] = {"default": fields}
        for peer in bgp.get("neighbor", []):
            cfg = peer["config"]
            values = {"asn": str(cfg["remote-as"])}
            for leaf, native in (
                ("description", "name"),
                ("keepalive", "keepalive"),
                ("hold-time", "holdtime"),
                ("ebgp-multihop", "ebgp_multihop_ttl"),
            ):
                if leaf in cfg:
                    values[native] = str(cfg[leaf])
            if "ebgp-multihop" in cfg:
                values["ebgp_multihop"] = "true"
            bgp_controls.render_sonic(peer, result)
            result.setdefault("BGP_NEIGHBOR", {})["default|" + peer["address"]] = values
    if nvgre := overlays.get("nvgre"):
        result.update(tunnels.nvgre_tables(nvgre))
    if vxlan := overlays.get("vxlan"):
        typed = sonic_vxlan.from_candidate(
            vxlan,
            vrfs=tuple((row["config"]["name"], row["config"].get("vni")) for row in vrfs),
            vlans=tuple(row["vlan-id"] for row in vlans),
            vlan_vrf=tuple(
                (row["name"], row["config"]["vrf"])
                for row in interfaces
                if row["name"].startswith("Vlan") and "vrf" in row["config"]
            ),
        )
        result = sonic_vxlan.render(typed, result)
    result = sonic_services.render(sonic_services.from_candidate(services), result)
    if feature_rows:
        result["FEATURE"] = sonic_features.render(feature_rows)
    if techsupport:
        result = sonic_techsupport.render(techsupport, result)
    return json.dumps(result, indent=2, ensure_ascii=False) + "\n"


def _merge_relay_cli(base, fragment):
    """Merge relay commands into rendered interface sections without resetting VRFs."""
    global_lines = []
    sections = {}
    active = None
    for line in fragment.splitlines():
        if line.startswith("interface "):
            active = line.split(maxsplit=1)[1]
            sections.setdefault(active, [])
        elif active is None:
            if line:
                global_lines.append(line)
        elif line == "!":
            active = None
        else:
            sections[active].append(line)

    lines = base.splitlines()
    if global_lines:
        # The NX-OS feature must precede both IPv4 and IPv6 relay defaults.
        at = lines.index("feature dhcp") + 1 if "feature dhcp" in lines else 0
        lines[at:at] = global_lines
    rendered = []
    cursor = 0
    emitted = set()
    while cursor < len(lines):
        line = lines[cursor]
        rendered.append(line)
        cursor += 1
        if not line.startswith("interface "):
            continue
        name = line.split(maxsplit=1)[1]
        body = []
        while (
            cursor < len(lines)
            and lines[cursor] != "!"
            and not lines[cursor].startswith("interface ")
        ):
            body.append(lines[cursor])
            cursor += 1
        additions = sections.get(name)
        if additions:
            emitted.add(name)
            base_vrfs = [
                row.strip()
                for row in body
                if row.strip().startswith(("vrf forwarding ", "ip vrf forwarding ", "vrf member "))
            ]
            relay_vrfs = [
                row.strip()
                for row in additions
                if row.strip().startswith(("vrf forwarding ", "ip vrf forwarding ", "vrf member "))
            ]
            if base_vrfs and relay_vrfs and base_vrfs != relay_vrfs:
                raise ConfigError("DHCP relay interface VRF conflicts with rendered interface VRF")
            vrf_additions = [
                row
                for row in additions
                if row.strip().startswith(("vrf forwarding ", "ip vrf forwarding ", "vrf member "))
                and not base_vrfs
            ]
            command_additions = [
                row
                for row in additions
                if row not in vrf_additions and row.strip() not in {item.strip() for item in body}
            ]
            body = vrf_additions + body + command_additions
        rendered.extend(body)
        if cursor < len(lines) and lines[cursor] == "!":
            rendered.append("!")
            cursor += 1
    for name, body in sections.items():
        if name not in emitted:
            rendered.extend(["interface " + name, *body, "!"])
    return "\n".join(rendered).rstrip() + "\n"


def normalized(data, field=None):
    if isinstance(data, dict):
        return {k: normalized(v, k) for k, v in data.items()}
    if field == "blocked-tlv" and isinstance(data, list):
        # CDP suppression is a set. Keep the supplied order when rendering.
        return sorted(data)
    # A leaf-list can share a name with a keyed list in another container
    # (community member strings vs VLAN member rows).
    if isinstance(data, list) and (not data or not isinstance(data[0], dict)):
        return data
    if isinstance(data, list) and field in ordered_lists():
        return [normalized(row) for row in data]
    if isinstance(data, list) and field in KEYS:
        return {tuple(row[k] for k in list_key_fields(field, row)): normalized(row) for row in data}
    return data


def _check_ntp_target(platform, system):
    vyos_ntp.require_target(platform, system)
    has_ntp_ptp = any(key in system for key in ("ntp-ptp", "ntp-ptp-port")) or any(
        "ptp" in row.get("config", {}) for row in system.get("ntp-options", [])
    )
    if has_ntp_ptp and platform != "vyos":
        raise ConfigError("NTP over PTP is supported only for VyOS")


def translate(platform, candidate):
    from . import profiles

    if platform not in PLATFORMS:
        raise ConfigError("Unknown platform")
    device = validate(candidate)[ROOT]
    if (platform == "eos" and "cisco-nve" in device) or (
        platform == "nxos" and "eos-vxlan" in device
    ):
        from .static_vxlan import convert

        return translate(platform, {ROOT: convert(device, platform)})
    if urpf.VYOS_GLOBAL in device and platform != "vyos":
        raise ConfigError("VyOS global source validation requires VyOS")
    if "vyos-empty-protocols" in device and platform != "vyos":
        raise ConfigError("An empty VyOS protocols node requires a VyOS target")
    if vyos_mac_learning.KEY in device and platform != "vyos":
        raise ConfigError("VyOS VPP MAC learning settings require VyOS")
    for port in device.get("interfaces", {}).get("interface", []):
        if "iosxe-eogre" in port["config"] and platform != "iosxe":
            raise ConfigError("Ethernet over GRE requires autonomous IOS XE")
        phone = port.get("config", {}).get(catalyst_access.VOICE)
        if phone and phone["profile"] != platform:
            raise ConfigError("Voice VLAN rendering requires the source Catalyst profile")
        if port.get("config", {}).get("address-client", {}).get("profile", platform) != platform:
            raise ConfigError("DHCP client requires its source profile")
    if platform not in {"ios", "iosxe"} and "ios-vrf-search" in device.get("system", {}).get(
        "config", {}
    ):
        raise ConfigError("IOS scoped domain search requires IOS or autonomous IOS XE")
    nxos_fabric.require_profile(platform, device)
    nbar.validate_device(platform, device.get("interfaces", {}).get("interface", []))
    system_config = device.get("system", {}).get("config", {})
    if platform != "eos" and "eos-entropy-source" in system_config:
        raise ConfigError("EOS management security requires an EOS target")
    if platform != "eos" and any(
        "eos-vmtracer-vmware-esx" in row["config"]
        for row in device.get("interfaces", {}).get("interface", [])
    ):
        raise ConfigError("VMware VM Tracer port settings require EOS")
    if platform not in cdp.PROFILES and cdp.LISTS in system_config:
        raise ConfigError("Named CDP filters require IOS or autonomous IOS XE")
    lldp.require_profile(platform, system_config)
    object_tracking.require_profile(platform, system_config)
    if platform != "nxos" and (
        system_config.keys() & nexus_mgmt_vrf.NXOS_KEYS
        or any(
            "nxos-dns" in vrf["config"]
            for vrf in device.get("network-instances", {}).get("network-instance", [])
        )
        or any(row.keys() & {"severity", "facility"} for row in system_config.get("log-server", []))
    ):
        raise ConfigError("NX-OS scoped DNS and syslog facilities require NX-OS")
    if platform != "eos" and management.EOS_BANNERS & system_config.keys():
        raise ConfigError("EOS editor text requires an EOS target")
    _check_ntp_target(platform, system_config)
    if (
        platform != "sonic"
        and {"sonic-ntp-association", "sonic-dns-options"} & system_config.keys()
    ):
        raise ConfigError("SONiC resolver and time source settings require a SONiC target")
    if platform != "eos" and any(
        "eos-isis-passive" in row["config"]
        for row in device.get("interfaces", {}).get("interface", [])
    ):
        raise ConfigError("EOS passive IS-IS ports require an EOS target")
    if platform != "vyos" and any(
        "vyos-qinq" in row["config"] for row in device.get("interfaces", {}).get("interface", [])
    ):
        raise ConfigError("VyOS QinQ interface hierarchy requires the VyOS profile")
    bgp = device.get("routing", {}).get("bgp", {})
    if platform != "nxos" and any(row["profile"] == "nxos" for row in bgp.get("vpn-instance", [])):
        raise ConfigError("Nexus BGP VRF settings require an NX-OS target")
    if platform != "iosxr" and (
        any(
            af["name"] in VPN_FAMILIES and af.get("profile") != "iosxe"
            for af in bgp.get("afi-safi", [])
        )
        or any(
            af["name"] in VPN_FAMILIES
            for peer in bgp.get("neighbor", [])
            for af in peer.get("neighbor-afi-safi", [])
        )
        or any(row["profile"] == "iosxr" for row in bgp.get("vpn-instance", []))
    ):
        raise ConfigError("IOS XR provider and customer VPN settings require IOS XR")
    if platform != "iosxe" and any(
        af["name"] in VPN_FAMILIES and af.get("profile") == "iosxe"
        for af in bgp.get("afi-safi", [])
    ):
        raise ConfigError("IOS XE provider VPN settings require autonomous IOS XE")
    if "eos-vpls" in bgp and platform != "eos":
        raise ConfigError("BGP VPLS address family requires an EOS target")
    if "iosxr-nsr-disabled" in bgp.get("config", {}) and platform != "iosxr":
        raise ConfigError("IOS XR BGP NSR controls require their source platform")
    if "iosxr-graceful-restart" in bgp.get("config", {}) and platform != "iosxr":
        raise ConfigError("BGP graceful restart requires an IOS XR target")
    if bgp.get("evpn", {}).get("profile", platform) != platform or any(
        p["config"].get("update-source", {}).get("profile", platform) != platform
        for p in bgp.get("neighbor", [])
    ):
        raise ConfigError("EVPN and source interfaces require their original native BGP profile")
    if platform != "iosxr" and xr_bundle.has_profile_bound_bundle(device):
        raise ConfigError("IOS XR Bundle-Ether settings require the IOS XR renderer")
    scoped_routes = device.get("routing", {}).get("vrf-static-route", [])
    if platform != "vyos" and (
        "vyos-interface-route" in device.get("routing", {})
        or any(route.get("profile") == "vyos" for route in scoped_routes)
    ):
        raise ConfigError("VyOS static route options require their source profile")
    if any(
        route.get("profile") in {"ios", "iosxe"} and route["profile"] != platform
        for route in scoped_routes
    ):
        raise ConfigError("IOS VRF route options require their original profile")
    if scoped_routes and any(route.get("profile") == "nxos" for route in scoped_routes):
        if platform != "nxos":
            raise ConfigError("NX-OS management VRF routes require an NX-OS target")
    if scoped_routes and any(route.get("profile") == "iosxe_sdwan" for route in scoped_routes):
        if platform != "iosxe_sdwan":
            raise ConfigError("Managed IOS XE SD-WAN tracked routes require their source profile")
    args = (
        device.get("system", {}).get("config", {}),
        device.get("interfaces", {}).get("interface", []),
        device.get("vlans", {}).get("vlan", []),
        device.get("routing", {}),
    )
    if "icmp" in args[0] and args[0]["icmp"]["profile"] != platform:
        raise ConfigError("ICMP controls require their original platform")
    if any(
        port["config"].get("ipv4-icmp", {}).get("profile", platform) != platform for port in args[1]
    ):
        raise ConfigError("Ethernet ICMP controls require their original platform")
    ethernet.require_profile(platform, args[0], args[1])
    managed_switching.require_profile(platform, args[0], args[1], args[2])
    managed_nat.require_profile(platform, device)
    if "sdwan-low-watermark" in args[0] and platform != "iosxe_sdwan":
        raise ConfigError("Processor free memory threshold requires managed IOS XE")
    if any(
        row["config"].get("zone-member", {}).get("profile", platform) != platform for row in args[1]
    ):
        raise ConfigError("Firewall zone membership requires its source profile")
    if any(
        setting["profile"] != platform
        for row in args[1]
        if (setting := row["config"].get("ios-nat64-interface"))
    ):
        raise ConfigError("NAT64 interface activation requires its source profile")
    if platform != "iosxe" and any("xe-utd-enabled" in row["config"] for row in args[1]):
        raise ConfigError("UTD interface selection requires autonomous IOS XE")
    if managed_lan.KEY in device and platform != managed_lan.PROFILE:
        raise ConfigError("Managed LAN IP services require the original SD-WAN profile")
    if platform != "iosxr" and any(
        {"xr-efp", "xr-l2transport"} & row["config"].keys() for row in args[1]
    ):
        raise ConfigError("IOS XR Ethernet flow points require an IOS XR renderer")
    if any(
        setting["profile"] != platform
        for row in args[1]
        if (setting := row["config"].get("ios-bpdu-guard"))
    ):
        raise ConfigError("BPDU guard requires its source IOS switching profile")
    if any(
        setting["profile"] != platform
        for row in args[1]
        for key in ("stp-guard", "stp-bpdu-filter", "stp-edge-mode")
        if (setting := row["config"].get(key))
    ) or (platform != "nxos" and any("nxos-bpdu-guard" in row["config"] for row in args[1])):
        raise ConfigError("STP guard requires its source switching profile")
    if platform != "eos" and (
        "eos-spanning-tree" in args[0]
        or "eos-track" in args[0]
        or any({"eos-portfast", "eos-bpdu-guard"} & row["config"].keys() for row in args[1])
    ):
        raise ConfigError("EOS spanning tree settings require EOS")
    if "bfd" in args[3]:
        bfd.validate(args[3]["bfd"], platform)
    if platform != "eos" and any("eos-static-nat" in row["config"] for row in args[1]):
        raise ConfigError("Static interface NAT requires EOS")
    translation = device.get("nat44")
    if (translation and translation["profile"] != platform) or any(
        role["profile"] != platform for row in args[1] if (role := row["config"].get("nat44-role"))
    ):
        raise ConfigError("NAT44 requires the original profile")
    template_data = args[3].get("bgp", {}).get("peer-templates")
    if template_data and template_data["profile"] != platform:
        raise ConfigError("BGP templates require the original platform")
    voice_cli = voice.render(platform, device["voice"]) if "voice" in device else ""
    if platform != "sonic" and device.get("sonic-services"):
        raise ConfigError("Cannot drop SONiC device metadata or services")
    if platform != "sonic" and any(
        "sonic-options" in route or "outgoing-interface" in route
        for kind in ("static-route", "vrf-static-route")
        for route in args[3].get(kind, [])
    ):
        raise ConfigError("Cannot drop SONiC route settings or the egress interface")
    monitor = args[3].get("bmp")
    if monitor and monitor["profile"] != platform:
        raise ConfigError("BGP monitoring requires the original profile")
    for route in device.get("routing", {}).get("static-route", []):
        if route.get("profile") and route["profile"] != platform:
            raise ConfigError("Static-route options require their source profile")
        hop = route["next-hop"]
        if (hop in {"blackhole", "reject"} and platform != "vyos") or (
            hop == "Null0" and platform in {"vyos", "sonic"}
        ):
            raise ConfigError("Target discard behavior requires an explicit mapping")
    if platform != "vyos" and (
        {"vyos-lldp-service", "vyos-lldp-cdp"} & args[0].keys()
        or any("vyos-proxy-arp-pvlan" in row["config"] for row in args[1])
    ):
        raise ConfigError("VyOS discovery and local proxy ARP require their source profile")
    if platform != "vyos" and any("vyos-macsec" in row["config"] for row in args[1]):
        raise ConfigError("A logical VyOS MACsec device requires the VyOS target")
    if platform != "vyos" and any(
        {"vyos-bridge", "vyos-anycast"}.intersection(row["config"]) for row in args[1]
    ):
        raise ConfigError("VyOS bridge configuration requires a VyOS renderer")
    if platform != "vyos" and any("vyos-bonding" in row["config"] for row in args[1]):
        raise ConfigError("VyOS bonding requires the VyOS target")
    if any(proc["profile"] != platform for proc in args[3].get("eigrp-process", [])):
        raise ConfigError("EIGRP requires its source platform")
    if platform != "nxos" and any("nxos-eigrp" in entry["config"] for entry in args[1]):
        raise ConfigError("NX-OS EIGRP interface binding requires NX-OS")
    if "sonic-frr" in args[3] and platform != "sonic":
        raise ConfigError("FRR management rows require the SONiC renderer")
    if "sonic-pfc-watchdog" in device and platform != "sonic":
        raise ConfigError("PFC_WD requires the SONiC renderer")
    if "sonic-qos" in device and platform != "sonic":
        raise ConfigError("QoS maps require the SONiC renderer")
    if "sonic-buffers" in device and platform != "sonic":
        raise ConfigError("SONiC buffer configuration requires the SONiC renderer")
    if platform != "sonic" and any("sonic-mtu" in row["config"] for row in args[2]):
        raise ConfigError("A SONiC VLAN MTU requires the SONiC renderer")
    if platform != "sonic" and any("sonic-learn-mode" in row["config"] for row in args[1]):
        raise ConfigError("SONiC port learn mode requires the SONiC renderer")
    if platform != "sonic" and any("sonic-portchannel" in row["config"] for row in args[1]):
        raise ConfigError("Explicit SONiC aggregation properties need the SONiC renderer")
    if "sonic-feature" in device and platform != "sonic":
        raise ConfigError("Service startup policies require the SONiC target")
    if "sonic-techsupport" in device and platform != "sonic":
        raise ConfigError("Diagnostics controls require the SONiC target")
    if "sonic-macsec-profile" in device and platform != "sonic":
        raise ConfigError("Redacted MACSEC_PROFILE templates require the SONiC renderer")
    if platform != "sonic" and any(
        {"sonic-proxy-arp", "sonic-grat-arp"} & row["config"].keys()
        for row in device.get("interfaces", {}).get("interface", [])
    ):
        raise ConfigError("SONiC ARP controls require the SONiC renderer")
    if platform != "sonic" and any(
        "sonic-ra" in row["config"] for row in device.get("interfaces", {}).get("interface", [])
    ):
        raise ConfigError("SONiC router-advertisement options require the SONiC renderer")
    if "sonic-mirroring" in device and platform != "sonic":
        raise ConfigError("Mirror sessions require the SONiC renderer")
    if platform != "iosxe_sdwan" and any("sdwan-tunnel" in row["config"] for row in args[1]):
        raise ConfigError("Transport tunnels require the managed SD-WAN profile")
    if "sd-wan" in device and platform != "iosxe_sdwan":
        raise ConfigError("SD-WAN data requires the managed IOS XE target")
    protection = device.get("l2-protection")
    if protection and protection["profile"] != platform:
        raise ConfigError("Layer 2 protection requires its source profile")
    policies = device.get("macsec", {}).get("policy", [])
    eos_security = device.get("macsec", {}).get("eos-global")
    if eos_security and platform != "eos":
        raise ConfigError("Switch-wide MAC security settings require EOS")
    if policies and platform in {"vyos", "sonic"}:
        raise ConfigError("Target requires separate MACsec key provisioning")
    filters = device.get("packet-filters")
    if filters and platform not in {"sonic", "vyos"}:
        raise ConfigError("Native packet filters require their source platform")
    lists = device.get("access-lists", {}).get("cli-acl", [])
    if lists and platform not in acl.PROFILES:
        raise ConfigError("Access lists require the source platform")
    if "nvgre" in device.get("overlays", {}) and platform != "sonic":
        raise ConfigError("NVGRE requires SONiC")
    if device.get("overlays", {}).get("vxlan") and platform != "sonic":
        raise ConfigError("VXLAN overlay is supported only by the SONiC renderer")
    rules = device.get("routing-policy", {})
    relay = device.get("dhcp-relay")
    if relay:
        relay = {
            **relay,
            "relay": [
                {**row, "family": 4 if row["family"] == "ipv4" else 6}
                for row in relay.get("relay", [])
            ],
        }
    vrfs = device.get("network-instances", {}).get("network-instance", [])
    if platform != "eos" and any(
        {"ipv4-routing", "ipv6-unicast-routing"} & row["config"].keys() for row in vrfs
    ):
        raise ConfigError("Explicit per-VRF forwarding requires an EOS target")
    if platform != "sonic" and any("vni" in row["config"] for row in vrfs):
        raise ConfigError("VRF VNI is supported only by the SONiC renderer")
    if platform == "sonic":
        result = _sonic(
            *args,
            vrfs,
            device.get("vlans", {}).get("member", []),
            rules,
            filters,
            device.get("overlays", {}),
            device.get("sonic-qos", {}),
            device.get("sonic-pfc-watchdog", {}),
            device.get("sonic-buffers", {}),
            device.get("sonic-services", {}),
            device.get("sonic-feature", []),
            device.get("sonic-techsupport", {}),
            device.get("sonic-macsec-profile", []),
            device.get("sonic-mirroring", {}),
        )
    elif platform == "vyos":
        result = "".join(
            line + "\n"
            for line in instances("vyos", vrfs)
            + policy.render("vyos", rules)
            + route_map.render("vyos", rules)
            + (bmp.render(monitor) if monitor else [])
            + (filter_native.render("vyos", filters) if filters else [])
        ) + _vyos(*args)
        if urpf.VYOS_GLOBAL in device:
            result += "".join(
                line + "\n" for line in urpf.vyos_global_lines(device[urpf.VYOS_GLOBAL])
            )
        if "vyos-empty-protocols" in device:
            result += "set protocols\n"
        if vyos_mac_learning.KEY in device:
            result += "".join(
                line + "\n"
                for line in vyos_mac_learning.lines(platform, device[vyos_mac_learning.KEY])
            )
    else:
        result = _cli(
            platform,
            *args,
            device.get("sd-wan", {}),
            vrfs,
            policies,
            rules,
            lists,
            protection,
            device.get("mpls"),
            device.get("mac-acl"),
            device.get("sflow"),
            profiles.embedded(platform, device),
            managed_ip=device.get(managed_lan.KEY),
            inspection=device.get("arp-inspection"),
            flow_settings=device.get("flowspec"),
            firewall=device.get("cisco-zones"),
            eos_security=eos_security,
            deferred_interfaces={
                row["name"] for row in device.get("xe-appnav", {}).get("wan-interface", [])
            },
            xr_sr=xr_sid.scoped_commands(device.get("xr-segment")),
            xr_repairs={
                (row["process"], row["area"], row["interface"])
                for row in device.get("xr-te", {}).get("lfa", [])
            },
        )
    if archives := device.get("config-archive"):
        result += "".join(line + "\n" for line in archive.lines(platform, archives)) + "!\n"
    if applets := device.get("eem-applet"):
        result += "".join(line + "\n" for line in eem.lines(platform, applets))
    if files := device.get("file-services"):
        result += "".join(line + "\n" for line in file_services.lines(platform, files))
    if vy_files := device.get("vyos-files"):
        if platform != "vyos":
            raise ConfigError("VyOS file services require the VyOS profile")
        result += "".join(line + "\n" for line in vyos_files.lines(vy_files))
    if management_apis := device.get("management-apis"):
        api_cli = netconf.render(platform, management_apis)
        if platform == "iosxe_sdwan" and result.startswith("system\n"):
            # Keep accounting inside the existing Manager system section.
            result = result.replace("system\n", "system\n" + api_cli.splitlines()[1] + "\n", 1)
        else:
            result += api_cli
    if device.get(managed_nat.KEY):
        result += "".join(line + "\n" for line in managed_nat.global_lines(device[managed_nat.KEY]))
    if device.get(managed_lan.KEY):
        result += "".join(line + "\n" for line in managed_lan.global_lines(device[managed_lan.KEY]))
    if translation:
        if platform == "sonic":
            result = (
                json.dumps(
                    {**json.loads(result), **nat44.config_db(translation)},
                    indent=2,
                    ensure_ascii=False,
                )
                + "\n"
            )
        else:
            result += "".join(line + "\n" for line in nat44.lines(translation))
    if access := device.get("local-access"):
        result = local_access.render(platform, access) + result
    if aaa := device.get("aaa-servers"):
        aaa_native = aaa_servers.render(platform, aaa)
        if platform == "sonic":
            current = json.loads(result)
            additions = json.loads(aaa_native)
            for table, rows in additions.items():
                if table in current and set(current[table]) & set(rows):
                    raise ConfigError("SONiC AAA row conflicts with existing table data")
                current.setdefault(table, {}).update(rows)
            result = json.dumps(current, indent=2, ensure_ascii=False) + "\n"
        elif platform == "nxos" and "tacacs+" in args[0].get("nxos-feature", []):
            # A declared feature must be active before its endpoint commands.
            marker = re.search(r"^feature tacacs\+\n", result, re.MULTILINE)
            if not marker:
                raise ConfigError("Missing explicit NX-OS feature activation")
            result = result[: marker.end()] + aaa_native + result[marker.end() :]
        else:
            result = aaa_native + result
    if relay:
        relay_native = dhcp_relay.render(platform, relay)
        if platform == "nxos" and "dhcp" in args[0].get("nxos-feature", []):
            relay_native = relay_native.replace("feature dhcp\n", "", 1)
        if platform == "sonic":
            current = json.loads(result)
            relay_db = json.loads(relay_native)
            for table, rows in relay_db.items():
                if table in current:
                    overlap = set(current[table]) & set(rows)
                    if overlap:
                        raise ConfigError("SONiC DHCP relay row conflicts with existing table data")
                    current[table].update(rows)
                else:
                    current[table] = rows
            result = json.dumps(current, indent=2, ensure_ascii=False) + "\n"
        elif relay_native:
            result = _merge_relay_cli(result, relay_native)
    if dhcpv6_config := device.get("dhcpv6"):
        dhcpv6_native = dhcpv6.render(platform, dhcpv6_config)
        if platform == "sonic":
            current = json.loads(result)
            additions = json.loads(dhcpv6_native)
            for table, rows in additions.items():
                overlap = set(current.get(table, {})) & set(rows)
                if overlap:
                    raise ConfigError("SONiC DHCPv6 relay row conflicts with existing table data")
                current.setdefault(table, {}).update(rows)
            result = json.dumps(current, indent=2, ensure_ascii=False) + "\n"
        elif platform in dhcpv6.CLI_PROFILES | {"iosxe_sdwan"}:
            result = _merge_relay_cli(result, dhcpv6_native)
        else:
            result += dhcpv6_native

    result = profiles.render(platform, device, voice_cli + result)
    if platform == "nxos" and (service := device.get("nxos-l2vpn")):
        result = nxos_l2vpn.preserve_efp_interface_spelling(result, service, args[1])
    if chassis := device.get("eos-chassis"):
        result += eos_chassis.render(platform, chassis)
    if fdb := device.get("static-fdb"):
        result += static_fdb.render(
            fdb,
            profile=platform,
            vlan_rows=device.get("vlans", {}).get("vlan", []),
            interface_rows=device.get("interfaces", {}).get("interface", []),
        )
    # Native monitor commands do not carry the module identity. Preserve the
    # validated scope of the candidate for the independent read-after-render.
    scope = device.get("mirroring", {}).get("platform")
    if normalized(parse(platform, result, mirror_platform=scope)) != normalized(candidate):
        raise ConfigError("Target cannot represent this candidate without information loss")
    return result
