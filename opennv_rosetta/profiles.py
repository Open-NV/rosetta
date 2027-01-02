"""Profile-bound subtrees with independent statement handlers and renderers."""

import json

from . import (
    active_probes,
    chassis_control,
    cisco_app_hosting,
    cisco_boot,
    cisco_carrier,
    cisco_dhcp,
    cisco_l2vpn,
    cisco_licensing,
    cisco_nve,
    cisco_provisioning,
    cisco_ptp,
    cisco_trustsec,
    console,
    control_plane_rates,
    dc_queues,
    dhcp_scopes,
    dns,
    edge_queues,
    eos_boot,
    eos_counters,
    eos_dcbx,
    eos_directflow,
    eos_environment,
    eos_file_systems,
    eos_interconnect,
    eos_l2_forwarding,
    eos_packages,
    eos_ptp,
    eos_roles,
    eos_segment,
    eos_synce,
    eos_vlan_controls,
    eos_vxlan,
    ethernet_breakout,
    ethernet_oam,
    ethernet_services,
    event_registration,
    flexvpn,
    flow_export,
    flowspec,
    interface_logging,
    ios_campus,
    ios_cgn,
    ios_instant_access,
    ios_nat64,
    ios_te,
    iosxe_srv6,
    iox,
    ipsec_policy,
    ipv6_fhs,
    lisp_itr,
    mac_acl,
    mac_aging,
    mac_learning,
    managed_ha,
    managed_services,
    managed_sig,
    managed_waas,
    mirroring,
    mpls,
    multicast,
    multichassis,
    nx_te,
    nxos_fex,
    nxos_geneve,
    nxos_l2vpn,
    nxos_otv,
    nxos_segment,
    pbr_policy,
    pfc,
    private_vlan,
    qos,
    resource_controls,
    rip,
    rmon,
    rpki,
    sdwan_l2vpn,
    sdwan_ptp,
    sflow,
    snmp_notifications,
    snmp_views,
    sonic_access,
    sonic_bgp,
    sonic_chassis,
    sonic_dhcp,
    sonic_dialout,
    sonic_fabric,
    sonic_fine_grained_ecmp,
    sonic_flex,
    sonic_hft,
    sonic_mac,
    sonic_management,
    sonic_mux,
    sonic_ops,
    sonic_prefix_sets,
    sonic_redistribution,
    sonic_storm,
    sonic_switching,
    stack_members,
    stackwise_ports,
    telemetry,
    trust_profiles,
    utd_policy,
    vyos_bgp_policy,
    vyos_bridge_filter,
    vyos_eapol,
    vyos_edge_services,
    vyos_firewall_base,
    vyos_ipoe,
    vyos_ipsec,
    vyos_management,
    vyos_monitoring,
    vyos_nat,
    vyos_offload,
    vyos_openvpn,
    vyos_platform,
    vyos_qos,
    vyos_segment,
    vyos_vpn,
    vyos_vxlan,
    vyos_wireguard,
    xe_appnav,
    xe_otv,
    xe_sd_routing,
    xe_utd,
    xr_bootz,
    xr_config_groups,
    xr_evpn,
    xr_iccp,
    xr_ike,
    xr_ipoe,
    xr_linux_protection,
    xr_lisp,
    xr_mab,
    xr_mirror,
    xr_mstp,
    xr_nat64,
    xr_reactions,
    xr_rsvp,
    xr_satellite,
    xr_segment,
    xr_services,
    xr_snoop,
    xr_storm,
    xr_te,
    xr_trustsec,
    zones,
)
from .model import ConfigError

FEATURES = {
    "xr-lisp": xr_lisp,
    "resource-controls": resource_controls,
    "rmon": rmon,
    "eos-interconnect": eos_interconnect,
    "eos-counters": eos_counters,
    "eos-dcbx": eos_dcbx,
    "eos-directflow": eos_directflow,
    "cisco-zones": zones,
    "ios-cgn": ios_cgn,
    "ios-nat64": ios_nat64,
    "iosxe-srv6": iosxe_srv6,
    "xr-nat64": xr_nat64,
    "xr-config-groups": xr_config_groups,
    "xr-bootz": xr_bootz,
    "xr-linux-protection": xr_linux_protection,
    "cisco-app-hosting": cisco_app_hosting,
    "cisco-boot": cisco_boot,
    "cisco-carrier": cisco_carrier,
    "cisco-provisioning": cisco_provisioning,
    "event-registration": event_registration,
    "eos-file-systems": eos_file_systems,
    "eos-roles": eos_roles,
    "eos-l2-forwarding": eos_l2_forwarding,
    "cisco-licensing": cisco_licensing,
    "vyos-platform": vyos_platform,
    "eos-boot": eos_boot,
    "eos-environment": eos_environment,
    "eos-packages": eos_packages,
    "chassis-control": chassis_control,
    "stack-members": stack_members,
    "stackwise-ports": stackwise_ports,
    "iox": iox,
    "ios-campus-vxlan": ios_campus,
    "lisp-itr": lisp_itr,
    "control-plane-rates": control_plane_rates,
    "managed-ha": managed_ha,
    "managed-waas": managed_waas,
    "managed-services": managed_services,
    "managed-sig": managed_sig,
    "xr-iccp": xr_iccp,
    "cisco-l2vpn": cisco_l2vpn,
    "trust-profiles": trust_profiles,
    "utd-threat-inspection": utd_policy,
    xe_sd_routing.ROOT: xe_sd_routing,
    xe_utd.ROOT: xe_utd,
    "flexvpn": flexvpn,
    "ipsec": ipsec_policy,
    "nx-te": nx_te,
    "xe-appnav": xe_appnav,
    "ios-te": ios_te,
    "mirroring": mirroring,
    "sdwan-l2vpn": sdwan_l2vpn,
    "rpki": rpki,
    "cisco-dhcp": cisco_dhcp,
    "xr-snoop": xr_snoop,
    "dhcp-scopes": dhcp_scopes,
    "dns": dns,
    "cisco-nve": cisco_nve,
    "cisco-trustsec": cisco_trustsec,
    "cisco-ptp": cisco_ptp,
    "eos-vlan-controls": eos_vlan_controls,
    "eos-vxlan": eos_vxlan,
    "eos-ptp": eos_ptp,
    "eos-synce": eos_synce,
    "xr-trustsec": xr_trustsec,
    "sdwan-ptp": sdwan_ptp,
    "eos-segment": eos_segment,
    "vyos-vxlan": vyos_vxlan,
    "vyos-bgp-policy": vyos_bgp_policy,
    "pfc": pfc,
    "private-vlan": private_vlan,
    "snmp-notifications": snmp_notifications,
    "snmp-views": snmp_views,
    "sonic-bgp": sonic_bgp,
    "sonic-management": sonic_management,
    "sonic-dialout": sonic_dialout,
    "sonic-hft": sonic_hft,
    "sonic-mux": sonic_mux,
    "sonic-chassis": sonic_chassis,
    "sonic-dhcp": sonic_dhcp,
    "sonic-redistribution": sonic_redistribution,
    "sonic-fabric": sonic_fabric,
    "sonic-access": sonic_access,
    "sonic-mac": sonic_mac,
    "sonic-storm-control": sonic_storm,
    "sonic-switching": sonic_switching,
    "sonic-fg-ecmp": sonic_fine_grained_ecmp,
    "sonic-non-bgp-ops": sonic_ops,
    "sonic-prefix-sets": sonic_prefix_sets,
    "sonic-flex-counters": sonic_flex,
    "flow-export": flow_export,
    "flowspec": flowspec,
    "ethernet-breakout": ethernet_breakout,
    "ethernet-oam": ethernet_oam,
    "ethernet-services": ethernet_services,
    "pbr-policy": pbr_policy,
    "dc-queues": dc_queues,
    "qos": qos,
    "active-probes": active_probes,
    "xr-reactions": xr_reactions,
    "console": console,
    "rip": rip,
    "mac-acl": mac_acl,
    "mac-aging": mac_aging,
    "mac-learning": mac_learning,
    "sflow": sflow,
    "telemetry": telemetry,
    "mpls": mpls,
    # XR multicast consumes the shared L2VPN bridge hierarchy and resolves
    # pending headers before attachment-specific commands are dispatched.
    "multicast": multicast,
    "nxos-l2vpn": nxos_l2vpn,
    "nxos-segment": nxos_segment,
    "vyos-bridge-filter": vyos_bridge_filter,
    "vyos-edge-services": vyos_edge_services,
    "vyos-ipoe": vyos_ipoe,
    "vyos-ipsec": vyos_ipsec,
    "nxos-fex": nxos_fex,
    "ios-instant-access": ios_instant_access,
    "nxos-geneve": nxos_geneve,
    "nxos-otv": nxos_otv,
    "xe-otv": xe_otv,
    "vyos-eapol": vyos_eapol,
    "vyos-wireguard": vyos_wireguard,
    "vyos-offload": vyos_offload,
    "vyos-openvpn": vyos_openvpn,
    "vyos-firewall-base": vyos_firewall_base,
    "vyos-management": vyos_management,
    "vyos-monitoring": vyos_monitoring,
    "vyos-nat": vyos_nat,
    "vyos-qos": vyos_qos,
    "edge-queues": edge_queues,
    "vyos-segment": vyos_segment,
    "vyos-vpn": vyos_vpn,
    "xr-evpn": xr_evpn,
    "xr-mab": xr_mab,
    "xr-ike": xr_ike,
    "xr-ipoe": xr_ipoe,
    "xr-mirroring": xr_mirror,
    "xr-mstp": xr_mstp,
    "xr-services": xr_services,
    "xr-satellite": xr_satellite,
    "xr-segment": xr_segment,
    "xr-storm": xr_storm,
    "xr-rsvp": xr_rsvp,
    "xr-te": xr_te,
    "multi-chassis": multichassis,
    "interface-logging": interface_logging,
    "ipv6-first-hop-security": ipv6_fhs,
}


def projections(platform):
    return {
        key: module.Projection(platform)
        for key, module in FEATURES.items()
        if platform in module.PROFILES
    }


def validate(device):
    if "ios-campus-vxlan" in device and {"lisp-itr", "xr-lisp", "cisco-nve"} & device.keys():
        raise ConfigError("Campus LISP requires its own IOS fabric configuration")
    if (
        "iox" in device
        and "cisco-app-hosting" in device
        and (device["iox"]["profile"] != device["cisco-app-hosting"]["profile"])
    ):
        raise ConfigError("IOx and application declarations require the same Cisco profile")
    if "xr-rsvp" in device and device.get("xr-te", {}).get("rsvp"):
        raise ConfigError("Do not combine two owners of the XR RSVP interface hierarchy")
    if "stack-members" in device and (
        "stackwise-ports" in device
        or "ios-instant-access" in device
        or device.get("chassis-control", {}).keys() & {"virtual-switch", "stackwise-domain"}
    ):
        raise ConfigError("Physical StackWise member provisioning conflicts with virtual switching")
    eos_segment.validate_device(device)
    if "eos-interconnect" in device and (
        "bgp" in device.get("routing", {}) or "flowspec" in device
    ):
        raise ConfigError("EOS interconnect requires exclusive ownership of the BGP stanza")
    for key, module in FEATURES.items():
        if key in device:
            if key == "ios-cgn":
                ios_cgn.validate(device[key])
                ios_cgn.validate_mappings(device[key], device.get("nat44", {}))
                continue
            if key in {"flowspec", "mac-learning", "cisco-carrier"}:
                module.validate_device(device[key], device)
                continue
            if key in {"nxos-fex", "ios-instant-access", "xr-satellite"}:
                module.validate_device(device[key], device)
                continue
            if key == "xr-te":
                module.validate_device(device[key], device)
            if key == "xr-segment":
                module.validate_device(device[key], device)
            if key == "mirroring" and device[key].get("profile") == "eos":
                cpu = {
                    s["name"] for s in device.get("eos-chassis", {}).get("cpu-mirror-session", [])
                }
                if any(
                    s.get("id") in cpu or s.get("destination", {}).get("kind") == "cpu"
                    for s in device[key].get("mirror-session", [])
                ):
                    raise ConfigError("EOS CPU mirror sessions belong to the chassis profile")
            if key == "sonic-redistribution":
                sonic_redistribution.validate_ownership(device)
            if key == "sdwan-l2vpn":
                sdwan_l2vpn.validate(data := device[key])
                sdwan_l2vpn.validate_device(data, device.get("interfaces", {}).get("interface", []))
                continue
            if key == "ethernet-services":
                ethernet_services.validate_device(
                    device[key],
                    device.get("interfaces", {}).get("interface", []),
                )
                continue
            if key == "stackwise-ports":
                stackwise_ports.validate_device(device[key], device)
                continue
            if key == "private-vlan":
                private_vlan.validate_device(device[key], device)
            if key == "pfc":
                pfc.validate_pause_conflicts(
                    device[key], device.get("interfaces", {}).get("interface", [])
                )
            elif key == "pbr-policy":
                pbr_policy.validate(device[key], device.get("access-lists", {}))
            elif key in {"mpls", "nxos-l2vpn", "nxos-segment", "cisco-nve"}:
                module.validate(device[key])
                module.validate_device(device)
            elif key in {
                "ios-te",
                "nx-te",
                "cisco-l2vpn",
                "flexvpn",
                "xr-snoop",
                "ios-campus-vxlan",
            }:
                module.validate(device[key])
                module.validate_device(device[key], device)
            elif key == "vyos-bgp-policy":
                module.validate(device[key])
                module.validate_device(device)
            elif key == "vyos-segment":
                module.validate(device[key])
                module.validate_device(device[key], device)
            else:
                module.validate(device[key])
                if key == "sonic-bgp":
                    sonic_bgp.validate_ownership(device)
    app = device.get("managed-services", {}).get("appqoe", {})
    if attachments := app.get("service-interface"):
        names = {row["name"] for row in device.get("interfaces", {}).get("interface", [])}
        if any(row["name"] not in names for row in attachments):
            raise ConfigError("AppQoE service insertion requires a matching virtual port group")
    if xe_sd_routing.ROOT in device and device.keys() & {
        "sd-wan",
        "managed-services",
        "managed-sig",
        "managed-ha",
    }:
        raise ConfigError("SD-Routing and controller-mode settings cannot share a device")
    if "xe-appnav" in device:
        xe_appnav.validate_device(device)
    if "managed-waas" in device and (
        "xe-appnav" in device
        or xe_sd_routing.ROOT in device
        or "appqoe" in device.get("managed-services", {})
    ):
        raise ConfigError("Review WAAS and other service-insertion modes separately")
    xe_utd.validate_device(device)
    if "ethernet-services" in device and "qos" in device:
        ethernet_services.validate_policies(device["ethernet-services"], device["qos"])


# Definitions for these subtrees have to follow ACLs and precede the port
# stanzas. VyOS emits a flat command set through render() as usual.
EMBEDDED = (
    "ios-campus-vxlan",
    "stackwise-ports",
    "cisco-carrier",
    "managed-ha",
    "ios-te",
    "cisco-l2vpn",
    "ethernet-services",
    "sdwan-l2vpn",
    "private-vlan",
    "eos-dcbx",
    "pfc",
    "cisco-ptp",
    "eos-ptp",
    "eos-synce",
    "eos-l2-forwarding",
    "nxos-fex",
    "ios-instant-access",
    "xr-satellite",
    "eos-segment",
    "interface-logging",
    "ipv6-first-hop-security",
    "rpki",
    "ethernet-oam",
    "pbr-policy",
    "flow-export",
    "xr-mab",
    "xr-mirroring",
    "cisco-nve",
    "eos-vlan-controls",
    "eos-vxlan",
    "dc-queues",
)


def embedded(profile, device):
    # Define the class and policy maps before the first Ethernet flow point
    # that references them. Physical attachments keep their own port scope.
    if profile == "iosxe" and "ethernet-services" in device and "qos" in device:
        yield qos, device["qos"]
    if profile == "iosxe_sdwan":
        for key in ("qos", "cisco-trustsec", "managed-services"):
            if key in device:
                yield FEATURES[key], device[key]
    if profile == "eos" and "mac-learning" in device:
        yield mac_learning, device["mac-learning"]
    for key in EMBEDDED:
        if key in device:
            data = device[key]
            if data["profile"] != profile:
                raise ConfigError("Profile-bound configuration cannot change platforms")
            yield FEATURES[key], data


def render(profile, device, native):
    for key, module in FEATURES.items():
        if key not in device:
            continue
        data = device[key]
        if data["profile"] != profile:
            raise ConfigError("Profile-bound configuration cannot change platforms")
        if key == "qos" and profile == "iosxe" and "ethernet-services" in device:
            continue
        if key in {"qos", "cisco-trustsec"} and profile == "iosxe_sdwan":
            continue
        if profile == "iosxe" and key == "utd-threat-inspection" and xe_utd.ROOT in device:
            # Render together with the service, before enabling inspection on any port.
            continue
        if key == xe_utd.ROOT:
            definitions = module.render(profile, data)
            if policy := device.get("utd-threat-inspection"):
                definitions = utd_policy.render(profile, policy) + "!\n" + definitions
            native = definitions + native
            continue
        if key == "managed-services":
            services = module.render_definitions(profile, data)
            base = native.splitlines(keepends=True)
            if services.startswith("sdwan\n") and "sdwan\n" in base:
                # Only indented controls belong to the shared SD-WAN section.
                sections = services.splitlines(keepends=True)[1:]
                cut = next(
                    (i for i, line in enumerate(sections) if not line.startswith(" ")),
                    len(sections),
                )
                index = base.index("sdwan\n") + 1
                base[index:index] = sections[:cut]
                native = "".join(base + sections[cut:])
            else:
                native += services
            continue
        if (
            key == "active-probes"
            and data.get("track")
            and device.get("system", {}).get("config", {}).get("track-list")
        ):
            # IOS requires a tracked object before its inclusion in a list.
            native = module.render(profile, data) + native
            continue
        if key == "xr-reactions" and "active-probes" in device:
            # Both syntaxes own one XR IP SLA root. Keep the operation first.
            parent, separator, children = module.render(profile, data).partition("\n")
            if (
                parent != "ipsla"
                or not separator
                or not native.endswith("\n")
                or native.splitlines().count("ipsla") != 1
            ):
                raise ConfigError("Ambiguous IOS XR IP SLA root")
            native += children
            continue
        if key == "cisco-zones":
            # Already emitted after ACLs and before port membership in render._cli.
            continue
        if key == "stack-members" or (key == "chassis-control" and profile == "iosxe"):
            native = module.render(profile, data) + native
            continue
        if key in {"sdwan-l2vpn", "cisco-l2vpn"}:
            native += module.render_bridges(profile, data)
            continue
        if key == "xr-segment" and profile == "iosxr":
            native += module.render(profile, data, include_isis=False)
            continue
        if key == "cisco-dhcp" and profile == "iosxr" and "dhcp-relay" in device:
            # Both features own children of one XR DHCPv4 stanza. Pools
            # precede the server profiles and the relay interface bindings.
            lines = native.splitlines(keepends=True)
            server = module.render(profile, data).splitlines(keepends=True)
            if lines.count("dhcp ipv4\n") != 1 or server.count("dhcp ipv4\n") != 1:
                raise ConfigError("Ambiguous XR DHCPv4 parent")
            root = lines.index("dhcp ipv4\n")
            lines[root : root + 1] = server
            native = "".join(lines)
            continue
        if key == "xr-snoop" and "dhcp ipv4" in native.splitlines():
            # Keep snoop, relay and server profiles in one XR DHCPv4 parent.
            profiles, bindings = module.render(profile, data).split("\nl2vpn\n")
            lines = native.splitlines(keepends=True)
            if lines.count("dhcp ipv4\n") != 1:
                raise ConfigError("Ambiguous XR DHCPv4 parent")
            lines[lines.index("dhcp ipv4\n")] = profiles + "\n"
            native = "".join(lines) + "l2vpn\n" + bindings
            continue
        if key == "dhcp-scopes" and profile == "eos" and "dhcp server" in native.splitlines():
            # Both address families share one server parent. Keep global
            # options ahead of both families' per-subnet children.
            base = native.splitlines(keepends=True)
            i = base.index("dhcp server\n") + 1
            while i < len(base) and base[i].startswith("   dns server ipv6 "):
                i += 1
            base.insert(i, module.render(profile, data).removeprefix("dhcp server\n"))
            native = "".join(base)
            continue
        if key == "vyos-bgp-policy":
            native += "".join(line + "\n" for line in module.render(profile, data))
            continue
        if key == "flowspec":
            if profile == "vyos":
                native += "".join(module.vyos_lines(data))
            continue
        if key in EMBEDDED and profile != "vyos" and module is not ios_campus:
            # CLI policy definitions are emitted after the ACL, before the binding.
            continue
        if profile == "sonic":
            tables = json.loads(native)
            for table, rows in module.config_db(data).items():
                if key == "sonic-bgp" and table in sonic_bgp.SHARED:
                    if set(tables.get(table, {})) & rows.keys():
                        raise ConfigError(
                            "Duplicate BGP session or instance across SONiC projections"
                        )
                    tables.setdefault(table, {}).update(rows)
                    continue
                if key == "sonic-mac" and table in {"ACL_TABLE", "ACL_RULE"}:
                    if set(tables.get(table, {})) & set(rows):
                        raise ConfigError("Conflicting MAC and IP ACL rows")
                    tables.setdefault(table, {}).update(rows)
                    continue
                if key == "sonic-redistribution" and table == "ROUTE_MAP":
                    existing = tables.get(table, {})
                    claimed = {name.partition("|")[0] for name in existing}
                    if any(name.partition("|")[0] in claimed for name in rows):
                        raise ConfigError("Conflicting SONiC route-map ownership")
                    tables.setdefault(table, {}).update(rows)
                    continue
                if table in tables:
                    raise ConfigError("Duplicate SONiC table in profile renderers")
                tables[table] = rows
            native = json.dumps(tables, indent=2, ensure_ascii=False) + "\n"
        elif key in {"mac-acl", "sflow", "xr-iccp", "ios-cgn"} and profile != "vyos":
            # Definitions and the NAT mode precede referring interfaces and mappings.
            native = module.render(profile, data) + native
        elif key == "mpls" and profile in {"ios", "iosxe", "iosxe_sdwan"}:
            # Enable CEF and forwarding before attachments. Router ID selection
            # belongs after the source loopback declaration.
            commands = module.render(profile, data).splitlines(keepends=True)
            native = (
                "".join(line for line in commands if not line.startswith("mpls ldp router-id "))
                + native
                + "".join(line for line in commands if line.startswith("mpls ldp router-id "))
            )
        else:
            native += module.render(profile, data)
    if device.get("cisco-ptp", {}).get("explicit-commit"):
        if "commit" in native.splitlines():
            raise ConfigError("Cannot combine multiple XR timing transaction boundaries")
        native += "commit\n"
    return native
