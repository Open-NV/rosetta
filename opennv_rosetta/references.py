"""Opt-in closed-world checks for references between modeled objects."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from ipaddress import IPv4Address, IPv4Interface, ip_interface
from typing import Any

from . import (
    cisco_provisioning,
    eos_l2_forwarding,
    ios_campus,
    lacp,
    managed_appqoe,
    sonic,
    vyos_ntp,
    vyos_offload,
    xe_appnav,
    xr_sid,
)
from .model import ROOT, ConfigError
from .model import validate as validate_model
from .sdwan import is_service_vpn


@dataclass(frozen=True, order=True)
class ReferenceIssue:
    """A safe unresolved-reference result with no supplied name or value."""

    code: str
    item: int


def check_references(
    candidate: dict[str, Any], *, implicit_vrfs: tuple[str, ...] = ()
) -> tuple[ReferenceIssue, ...]:
    """Validate a candidate and return unresolved references in the closed world.

    Only definitions present in this candidate count as resolved. Callers that
    intentionally rely on definitions in other files should use ordinary
    ``model.validate`` instead, or combine those files before calling here.
    Results and errors contain static categories and one-based item positions,
    never configuration names, addresses, or other supplied values.
    """
    device = validate_model(candidate)[ROOT]
    if not isinstance(implicit_vrfs, tuple) or not all(
        isinstance(v, str) and v for v in implicit_vrfs
    ):
        raise ConfigError("Invalid implicit VRF names")
    issues: set[ReferenceIssue] = set()

    def ref(code: str, position: int, exists: bool) -> None:
        if not exists:
            issues.add(ReferenceIssue(code, position))

    instances = device.get("network-instances", {}).get("network-instance", [])
    routing = device.get("routing", {})
    vrfs = {row["config"]["name"] for row in instances} | set(implicit_vrfs)
    if device.get("sonic-management", {}).get("management-vrf", {}).get("enabled") is True:
        vrfs.add("mgmt")
    if any(row.get("profile") == "nxos" for row in routing.get("vrf-static-route", [])):
        # NX-OS provides the management VRF intrinsically; it need not be
        # redeclared in a fragment for its scoped route to resolve.
        vrfs.add("management")
    if app := device.get("managed-services", {}).get("appqoe"):
        managed_appqoe.references(app, vrfs, ref)
    monitoring = routing.get("bmp", {})
    if monitoring.get("profile") == "eos":
        ref("bmp-station", 1, bool(monitoring.get("bmp-target")))
        for i, target in enumerate(monitoring.get("bmp-target", []), 1):
            if "eos-vrf" in target:
                ref("bmp-station-vrf", i, target["eos-vrf"] in vrfs)
    if ipsec := device.get("ipsec"):
        proposals = {row["name"] for row in ipsec.get("ike-proposal", [])}
        ike_profiles = {row["name"] for row in ipsec.get("ike-profile", [])}
        transforms = {row["name"] for row in ipsec.get("transform-set", [])}
        trust = device.get("trust-profiles", {})
        trustpoints = (
            {row["name"] for row in trust.get("trustpoint", [])}
            if trust.get("profile") == ipsec["profile"]
            else set()
        )
        for index, row in enumerate(ipsec.get("ike-policy", []), 1):
            for name in row["proposal"]:
                ref("ipsec-ike-proposal", index, name in proposals)
            if "match-fvrf" in row:
                ref("ipsec-policy-fvrf", index, row["match-fvrf"] in vrfs | {"any", "default"})
        for index, row in enumerate(ipsec.get("ike-profile", []), 1):
            if "match-fvrf" in row:
                ref("ipsec-profile-fvrf", index, row["match-fvrf"] in vrfs | {"any", "default"})
            if "keyring-local" in row:
                ref("ipsec-external-ike-keyring", index, False)
            if "pre-share" in {row.get("authentication-local"), row.get("authentication-remote")}:
                ref("ipsec-external-ike-authentication-material", index, False)
            if "trustpoint" in row:
                ref("ipsec-ike-trustpoint", index, row["trustpoint"] in trustpoints)
            if row.get("remote-identity", {}).get("kind") == "certificate":
                ref("ipsec-ike-certificate-map", index, False)
        for index, row in enumerate(ipsec.get("ipsec-profile", []), 1):
            for name in row.get("transform", []):
                ref("ipsec-transform-set", index, name in transforms)
            if "ike-profile" in row:
                ref("ipsec-ike-profile", index, row["ike-profile"] in ike_profiles)
        eos_ike = {row["name"] for row in ipsec.get("eos-ike-policy", [])}
        eos_sa = {row["name"] for row in ipsec.get("eos-sa-policy", [])}
        for index, row in enumerate(ipsec.get("eos-ipsec-profile", []), 1):
            if "ike-policy" in row:
                ref("eos-ipsec-ike-policy", index, row["ike-policy"] in eos_ike)
            if "sa-policy" in row:
                ref("eos-ipsec-sa-policy", index, row["sa-policy"] in eos_sa)
            ref("eos-ipsec-external-authentication-material", index, False)
    interfaces = device.get("interfaces", {}).get("interface", [])
    interface_names = {row["name"] for row in interfaces}
    vyos_ntp.references(device.get("system", {}).get("config", {}), interfaces, vrfs, ref)
    if sdr := device.get("xe-sd-routing"):
        if port := sdr.get("enrollment", {}).get("wan-interface"):
            ref("sd-routing-wan-interface", 1, port in interface_names)
        if signer := sdr.get("ssl-proxy", {}).get("ca-tp-label"):
            trust = device.get("trust-profiles", {})
            ref(
                "sd-routing-tls-signing-trustpoint",
                1,
                trust.get("profile") == "iosxe"
                and any(row["name"] == signer for row in trust.get("trustpoint", [])),
            )
    for index, acl in enumerate(device.get("packet-filters", {}).get("access-list", []), 1):
        redirects = [rule["sonic-redirect"] for rule in acl["rule"] if "sonic-redirect" in rule]
        if not redirects:
            continue
        for port in acl["ports"]:
            ref("sonic-acl-redirect-ingress", index, port in interface_names)
        for redirect in redirects:
            if "port" in redirect:
                ref("sonic-acl-redirect-port", index, redirect["port"] in interface_names)
            for hop in redirect.get("redirect-next-hop", []):
                if "outgoing-interface" in hop:
                    ref(
                        "sonic-acl-redirect-egress",
                        index,
                        hop["outgoing-interface"] in interface_names,
                    )
    if waas := device.get("managed-waas"):
        controllers = {row["name"] for row in waas.get("controller-group", [])}
        groups = {row["name"] for row in waas.get("node-group", [])}
        for i, group in enumerate(waas.get("controller-group", []), 1):
            ref("managed-waas-vrf", i, all(row["vrf"] in vrfs for row in group["controller"]))
        contexts = waas.get("waas-context", [])
        for i, ctx in enumerate(contexts, 1):
            if "controller-group" in ctx or ctx.get("enabled"):
                ref("managed-waas-controller", i, ctx.get("controller-group") in controllers)
            if "node-group" in ctx or ctx.get("enabled"):
                ref(
                    "managed-waas-nodes",
                    i,
                    bool(ctx.get("node-group")) and set(ctx["node-group"]) <= groups,
                )
            # The qualified guide references a policy by name. Neither an
            # AppQoE object nor an autonomous policy proves it exists here.
            if "service-policy" in ctx or ctx.get("enabled"):
                ref("managed-waas-external-policy", i, False)
        for i, port in enumerate(waas.get("intercept", []), 1):
            ref("managed-waas-interface", i, port["interface"] in interface_names)
            if port["enabled"]:
                ref("managed-waas-context", i, any(row.get("enabled") for row in contexts))
    wan = device.get("sd-wan", {})
    local = wan.get("managed-policy", {})
    lists = {
        ("ipv4" if kind == "access-list" else "ipv6", acl["name"])
        for kind in ("access-list", "ipv6-access-list")
        for acl in local.get(kind, [])
    }
    prefixes = {(row["kind"], row["name"]) for row in wan.get("prefix-object", [])}
    for index, port in enumerate(wan.get("transport", []), 1):
        if "local-access-group" in port:
            ref("sdwan-local-acl-interface", index, port["name"] in interface_names)
        for binding in port.get("local-access-group", []):
            family, direction = binding["family"], binding["direction"]
            ref(f"sdwan-local-{family}-acl-{direction}", index, (family, binding["name"]) in lists)
    for family, key, kind in (
        ("ipv4", "access-list", "data-prefix-list"),
        ("ipv6", "ipv6-access-list", "data-ipv6-prefix-list"),
    ):
        for index, sequence in enumerate(
            (seq for acl in local.get(key, []) for seq in acl["policy-sequence"]), 1
        ):
            for side in ("source", "destination"):
                if name := sequence["match"].get(side + "-data-prefix-list"):
                    ref(f"sdwan-local-{family}-{side}-prefix-list", index, (kind, name) in prefixes)
                if side + "-tag-instance" in sequence["match"]:
                    # Tag-instance definitions live on the SD-WAN Controller,
                    # outside the device's local policy namespace.
                    ref(f"sdwan-local-{family}-{side}-tag-instance", index, False)
    controls = device.get("sonic-non-bgp-ops", {})
    groups = {row["name"] for row in controls.get("copp-group", [])}
    for index, row in enumerate(controls.get("copp-trap", []), 1):
        if "trap-group" in row:
            ref("sonic-copp-trap-group", index, row["trap-group"] in groups)
    for index, row in enumerate(device.get("sonic-pfc-watchdog", {}).get("row", []), 1):
        if row["interface"] != "GLOBAL":
            ref("sonic-pfc-watchdog-port", index, row["interface"] in interface_names)
    for index, row in enumerate(device.get("vyos-eapol", {}).get("ethernet-eapol", []), 1):
        ref("vyos-eapol-ethernet-interface", index, row["interface"] in interface_names)
        # Key material and PKI trust stores are intentionally external.
        if "ca-certificate" in row:
            ref("vyos-eapol-external-ca", index, False)
        if "certificate" in row:
            ref("vyos-eapol-external-certificate-and-key", index, False)
    for index, row in enumerate(device.get("xe-otv", {}).get("overlay-interface", []), 1):
        if "join-interface" in row:
            ref(
                "xe-otv-join-interface",
                index,
                row["join-interface"].replace(" ", "").casefold()
                in {s.casefold() for s in interface_names},
            )
    wg_interfaces = device.get("vyos-wireguard", {}).get("interface", [])
    for index, tunnel in enumerate(device.get("vyos-openvpn", {}).get("interface", []), 1):
        tls = tunnel.get("tls", {})
        for key in ("ca-certificate", "certificate", "dh-params", "auth-key", "crypt-key"):
            if key in tls:
                ref("vyos-openvpn-external-" + key, index, False)
    wg_peers = 0
    for index, link in enumerate(wg_interfaces, 1):
        ref("vyos-wireguard-external-private-key", index, False)
        if "vrf" in link:
            ref("vyos-wireguard-vrf", index, link["vrf"] in vrfs)
        for peer in link.get("wireguard-peer", []):
            wg_peers += 1
            ref("vyos-wireguard-external-peer-key", wg_peers, False)
            if "preshared-key-reference" in peer:
                ref("vyos-wireguard-external-preshared-key", wg_peers, False)
    vyos_offload.references(device, interface_names | {link["name"] for link in wg_interfaces}, ref)
    cli_interfaces = {name.casefold() for name in interface_names}
    for index, port in enumerate(device.get("vyos-ipoe", {}).get("interface", []), 1):
        ref("vyos-ipoe-interface", index, port["name"] in interface_names)
    cisco_provisioning.references(device.get("cisco-provisioning", {}), cli_interfaces, ref)
    xr_sid.references(device.get("xr-segment", {}), interfaces, ref)
    for target, settings in device.get("eos-file-systems", {}).get("nfs", {}).items():
        ref("eos-nfs-" + target + "-directory", 1, "directory" in settings)
        ref("eos-nfs-" + target + "-external-export", 1, False)
    for index, binding in enumerate(device.get("vyos-qos", {}).get("vyos-qos-binding", []), 1):
        ref("vyos-qos-interface", index, binding["interface"] in interface_names)
    if forwarding := device.get("eos-l2-forwarding"):
        ref("eos-l2-protocol-external-tcam-profile", 1, False)
        for index, attachment in enumerate(eos_l2_forwarding.attachments(forwarding), 1):
            ref("eos-l2-protocol-interface", index, attachment["interface"] in interface_names)
    events = device.get("event-registration", {})
    for index, _ in enumerate(events.get("eem-policy", []), 1):
        ref("iosxr-eem-external-policy-file", index, False)
        ref("iosxr-eem-external-user-authorization", index, False)
    for index, handler in enumerate(events.get("event-handler", []), 1):
        if "interface" in handler:
            ref(
                "eos-event-handler-ethernet",
                index,
                f"ethernet{handler['interface']}" in cli_interfaces,
            )
    if hosting := device.get("cisco-app-hosting"):
        for index, bridge in enumerate(hosting.get("host-bridge", []), 1):
            if "vrf" in bridge:
                ref("nxos-hosting-bridge-vrf", index, bridge["vrf"] in vrfs)
        if hosting["profile"] == "iosxe":
            ref("iosxe-hosting-iox-service", 1, "iox" in device)
        if hosting.get("peer"):
            configured = [
                ip_interface(address).network
                for p in interfaces
                for address in p["config"].get("address", [])
            ]
            active = ip_interface(hosting["peer"]["active"]).network
            ref(
                "iosxr-appmgr-peer-network-available",
                1,
                not any(net.overlaps(active) for net in configured if net.version == 4),
            )
    if ike := device.get("xr-ike"):
        local4 = {
            addr.partition("/")[0]
            for port in interfaces
            for addr in port["config"].get("address", [])
        }
        for index, policy in enumerate(ike["ikev2-policy"], 1):
            ref("xr-ike-local-address", index, policy["local-address"] in local4)
    if interconnect := device.get("eos-interconnect"):
        if mvpn := interconnect.get("vpn-multicast"):
            ref("eos-mvpn-vrf", 1, mvpn["vrf"]["name"] in vrfs)
            for index, peer in enumerate(mvpn["peer"], 1):
                ref("eos-mvpn-update-source", index, peer["update-source"] in interface_names)
        if dci := interconnect.get("evpn-dci"):
            for index, tenant in enumerate(dci["dci-vrf"], 1):
                ref("eos-dci-vrf", index, tenant["name"] in vrfs)
            for index, neighbor in enumerate(dci["dci-neighbor"], 1):
                ref(
                    "eos-dci-external-bgp-neighbor-or-group",
                    index,
                    neighbor.get("peer-group") is True,
                )
    if edge := device.get("vyos-edge-services"):
        local = {
            address.partition("/")[0]
            for item in interfaces
            for address in item["config"].get("address", [])
        }
        for index, listener in enumerate(edge.get("webproxy", {}).get("listen-address", []), 1):
            ref("vyos-webproxy-local-address", index, listener["address"] in local)
        ipsec_groups = device.get("vyos-ipsec", {})
        ikev2 = {
            item["name"]
            for item in ipsec_groups.get("ike-group", [])
            if item.get("key-exchange") == "ikev2"
        }
        esp = {item["name"] for item in ipsec_groups.get("esp-group", [])}
        for index, connection in enumerate(
            edge.get("ipsec-remote-access", {}).get("connection", []), 1
        ):
            ref("vyos-remote-access-local-address", index, connection["local-address"] in local)
            ref("vyos-remote-access-ikev2-group", index, connection["ike-group"] in ikev2)
            ref("vyos-remote-access-esp-group", index, connection["esp-group"] in esp)
            ref("vyos-remote-access-external-ca", index, False)
            ref("vyos-remote-access-external-certificate", index, False)
    if utd := device.get("utd-threat-inspection"):
        definitions = {row["name"] for row in utd.get("inspection-profile", [])}
        for index, policy in enumerate(utd.get("unified-policy", []), 1):
            ref("utd-inspection-profile", index, policy["threat-inspection-profile"] in definitions)
    if te := device.get("nx-te"):
        # The TE feature and tunnel statements don't define their source loopbacks.
        numbered = {
            row["name"].casefold()
            for row in interfaces
            if any(":" not in addr for addr in row["config"].get("address", []))
        }
        routed = {row["name"].casefold() for row in interfaces if row["config"].get("routed")}
        for index, link in enumerate(te["te-interface"], 1):
            ref("nx-te-routed-ethernet", index, link["interface"].casefold() in routed & numbered)
        for index, process in enumerate(te["ospf-te"], 1):
            ref("nx-te-router-id-loopback", index, process["router-id"].casefold() in numbered)
        for index, tunnel in enumerate(te["te-dynamic-tunnel"], 1):
            ref(
                "nx-te-unnumbered-loopback",
                index,
                tunnel["unnumbered"].casefold() in numbered,
            )
            ref("nx-te-underlay-igp", index, bool(te["ospf-te"]))
            ref("nx-te-reservable-ethernet", index, bool(te["te-interface"]))
    for index, template in enumerate(device.get("xr-ipoe", {}).get("template", []), 1):
        if "ipv4-unnumbered" in template:
            ref("xr-ipoe-loopback", index, template["ipv4-unnumbered"].casefold() in cli_interfaces)
        if "accounting" in template:
            ref("xr-ipoe-subscriber-accounting-list", index, False)
    for index, proc in enumerate(device.get("routing", {}).get("isis-process", []), 1):
        if proc.get("profile") == "eos":
            for port in proc.get("passive-interface", []):
                ref("eos-isis-passive-logical-interface", index, port.casefold() in cli_interfaces)
        if "nxos-overload-wait-for-bgp-as" in proc:
            local_as = device.get("routing", {}).get("bgp", {}).get("config", {}).get("local-as")
            ref(
                "isis-overload-bgp-process",
                index,
                proc["nxos-overload-wait-for-bgp-as"] == local_as,
            )
        if proc.get("profile") in {"nxos", "eos"}:
            for interface in proc.get("interface", []):
                ref("isis-interface", index, interface["name"].casefold() in cli_interfaces)
                for level in ("level-1", "level-2"):
                    if "hello-auth-key-chain-" + level in interface:
                        # Keychain definition and key material are outside this candidate.
                        ref("isis-external-hello-key-chain", index, False)
                if "multi-topology-family" in interface or "ipv6-metric" in interface:
                    versions = {
                        ip_interface(value).version
                        for p in interfaces
                        if p["name"].casefold() == interface["name"].casefold()
                        for value in p["config"].get("address", [])
                    }
                    if "multi-topology-family" in interface:
                        ref("eos-isis-dual-stack-port", index, versions == {4, 6})
                    elif "ipv6-metric" in interface:
                        ref("eos-isis-ipv6-cost-port", index, 6 in versions)
        if proc.get("profile") == "vyos" and (
            "vyos-segment" in device or proc.get("vyos-distribute-link-state")
        ):
            ref("vyos-isis-routing-interface", index, bool(proc.get("interface")))
    te = device.get("ios-te", {})
    for index, tunnel in enumerate(te.get("tunnel", []), 1):
        if "unnumbered" in tunnel:
            ref("ios-te-unnumbered-source", index, tunnel["unnumbered"] in interface_names)
        options = {opt["kind"] for opt in tunnel.get("path-option", [])}
        if options & {"dynamic", "explicit"}:
            ref("ios-te-rsvp-activation", index, bool(te.get("rsvp-te-enabled")))
        if options & {"dynamic-sr", "explicit-sr"}:
            ref("ios-te-sr-activation", index, bool(te.get("sr-mpls-enabled")))
    for index, process in enumerate(device.get("routing", {}).get("ospfv2-process", []), 1):
        if process.get("iosxe-sr-mpls"):
            ref("ios-te-ospf-sr-activation", index, bool(te.get("sr-mpls-enabled")))
    xr_te = device.get("xr-te", {})
    interface_by_name = {row["name"]: row for row in interfaces}
    for index, tunnel in enumerate(xr_te.get("rsvp-tunnel", []), 1):
        if tunnel["kind"] != "numbered":
            continue
        source = interface_by_name.get(tunnel["unnumbered"])
        addresses = source.get("config", {}).get("address", []) if source else []
        has_ipv4 = any("/" in address and "." in address for address in addresses)
        ref("xr-te-unnumbered-source", index, has_ipv4)
    telemetry = device.get("telemetry", {})
    if telemetry.get("profile") == "iosxe":
        trust = device.get("trust-profiles", {})
        points = {
            row["name"] for row in trust.get("trustpoint", []) if trust.get("profile") == "iosxe"
        }
        if point := telemetry.get("gnmi", {}).get("secure-trustpoint"):
            ref("iosxe-gnxi-trustpoint", 1, point in points)
        profiles = telemetry.get("grpc-profile", [])
        profile_names = {row["name"] for row in profiles}
        for index, entry in enumerate(profiles, 1):
            for field in ("ca-trustpoint", "id-trustpoint"):
                if field in entry:
                    ref("iosxe-grpc-" + field, index, entry[field] in points)
        receivers = telemetry.get("protocol-receiver", [])
        names = {row["name"] for row in receivers}
        for index, entry in enumerate(receivers, 1):
            if "grpc-profile" in entry:
                ref("iosxe-telemetry-grpc-profile", index, entry["grpc-profile"] in profile_names)
        for index, sub in enumerate(telemetry.get("subscription", []), 1):
            if "receiver-name" in sub:
                ref("iosxe-telemetry-receiver", index, sub["receiver-name"] in names)
            if vrf := sub.get("source-vrf"):
                ref("iosxe-telemetry-source-vrf", index, vrf in vrfs or vrf == "default")
    for index, sub in enumerate(telemetry.get("mdt-subscription", []), 1):
        if "source-interface" in sub:
            ref(
                "telemetry-source-interface",
                index,
                sub["source-interface"].casefold() in cli_interfaces,
            )
    if inventory := device.get("stack-members"):
        members = {m["number"]: m["model"] for m in inventory["stack-member"]}
        for index, name in enumerate(sorted(interface_names), 1):
            # Only physical member/slot/port names carry this reference.
            # Fixed chassis ports such as Gi0/0 have no stack member ID.
            match = re.fullmatch(
                r"(?i)(?:[a-z]*Ethernet|Gi|Te|Fo|Twe|Hu|TenGigE|HundredGigE)([1-9][0-9]*)/([0-9]+)/([0-9]+)",
                name,
            )
            if match:
                member, slot, port = (int(n) for n in match.groups())
                ref("stack-provisioned-member", index, member in members)
                if member in members and slot == 0:
                    ports = re.search(r"-(12|24|48)", members[member])
                    if ports:
                        ref("stack-downlink-port", index, 1 <= port <= int(ports[1]))
    if stack := device.get("stackwise-ports"):
        ref("stackwise-virtual-domain", 1, "stackwise-domain" in device.get("chassis-control", {}))
        for index, row in enumerate(stack["interface"], 1):
            ref("stackwise-physical-interface", index, row["name"] in interface_names)
    managed_ha = device.get("managed-ha", {})
    for index, row in enumerate(managed_ha.get("group", []), 1):
        if control := row.get("control"):
            ref("sdwan-ha-control-interface", index, control["interface"] in interface_names)
        if "data-interface" in row:
            ref("sdwan-ha-data-interface", index, row["data-interface"] in interface_names)
        for port in row.get("asymmetric-routing-interface", []):
            ref("sdwan-ha-asymmetric-interface", index, port in interface_names)
        for vpn in row.get("vpn", []):
            ref("sdwan-ha-service-vpn", index, str(vpn) in vrfs)
    for index, row in enumerate(managed_ha.get("rii", []), 1):
        ref("sdwan-ha-rii-interface", index, row["interface"] in interface_names)
    zones = device.get("cisco-zones", {})
    declared = {row["name"] for row in zones.get("zone", [])}
    for index, row in enumerate(interfaces, 1):
        if member := row["config"].get("zone-member"):
            ref("zone-member-declaration", index, member["zone"] in declared)
    for index, row in enumerate(zones.get("zone", []), 1):
        if row.get("vpn"):
            ref("managed-zone-service-vpn", index, str(row["vpn"]) in vrfs)
    if rmon := device.get("rmon"):
        events = {e["index"] for e in rmon.get("event", [])}
        for index, row in enumerate(rmon.get("alarm", []), 1):
            for field in ("rising-event", "falling-event"):
                if field in row:
                    ref("rmon-" + field, index, row[field] in events)
    if monitoring := device.get("vyos-monitoring"):
        for index, kind in enumerate(("node-exporter", "frr-exporter", "vpp-exporter"), 1):
            if "vrf" in monitoring.get(kind, {}):
                ref("vyos-exporter-vrf", index, monitoring[kind]["vrf"] in vrfs)
    if reactions := device.get("xr-reactions"):
        probes = device.get("active-probes", {})
        operations = {
            row["id"] for row in probes.get("operation", []) if probes.get("profile") == "iosxr"
        }
        sources = {row["source-operation"] for row in reactions.get("trigger", [])}
        for index, row in enumerate(reactions["operation"], 1):
            ref("xr-reaction-operation", index, row["id"] in operations)
            if any("trigger" in rec["action"] for rec in row["reaction"]):
                ref("xr-reaction-trigger", index, row["id"] in sources)
        for index, row in enumerate(reactions.get("trigger", []), 1):
            ref("xr-reaction-target-operation", index, row["target-operation"] in operations)
    managed_sig = device.get("managed-sig", {})
    if managed_sig:
        families = {row["name"]: row["config"].get("address-family", []) for row in instances}
        for kind in ("sig-route", "sig-service"):
            for index, row in enumerate(managed_sig.get(kind, []), 1):
                vrf = row["vrf"]
                if vrf != "global":
                    ref(f"managed-{kind}-vrf", index, vrf in vrfs)
                if kind == "sig-route" and families.get(vrf):
                    ref("managed-sig-route-ipv4-family", index, "ipv4" in families[vrf])
    managed_nat = device.get("iosxe-sdwan-nat", {})
    mapped_vpns = {row["vrf"] for row in managed_nat.get("nat64-mapping", [])}
    for index, port in enumerate(interfaces, 1):
        cfg = port["config"]
        if cfg.get("iosxe-sdwan-nat-interface", {}).get("enabled"):
            ref("managed-nat64-interface-mapping", index, cfg.get("vrf") in mapped_vpns)
    for index, row in enumerate(managed_nat.get("nat64-mapping", []), 1):
        ref("managed-nat64-vrf", index, row["vrf"] in vrfs)
    for index, row in enumerate(managed_nat.get("nat66-prefix", []), 1):
        ref("managed-nat66-vrf", index, row["vrf"] in vrfs)
    for index, row in enumerate(managed_nat.get("nat66-route", []), 1):
        ref("managed-nat66-route-vrf", index, row["vrf"] in vrfs)
    settings = device.get("system", {}).get("config", {})
    firsthop = device.get("ipv6-first-hop-security", {})
    firsthop_policies = {row["name"] for row in firsthop.get("ra-policy", [])}
    for index, binding in enumerate(firsthop.get("ra-binding", []), start=1):
        ref("ipv6-ra-policy", index, binding["policy"] in firsthop_policies)
        ref("ipv6-ra-interface", index, binding["interface"] in interface_names)
    for index, locking in enumerate(firsthop.get("address-locking", []), start=1):
        ref("ipv6-locking-interface", index, locking["interface"] in interface_names)
    for index, vpn in enumerate(device.get("vyos-vpn", {}).get("vpn-family", []), 1):
        ref("vpn-bgp-vrf", index, vpn["vrf"] in vrfs)
    for index, vpn in enumerate(routing.get("bgp", {}).get("vpn-instance", []), 1):
        ref("vpn-bgp-vrf", index, vpn["vrf"] in vrfs)
    for index, rp in enumerate(
        device.get("iosxe-sdwan-lan-ip", {}).get("rp-candidate", []), start=1
    ):
        ref("managed-rp-candidate-interface", index, rp["interface"] in interface_names)
        ref("managed-rp-candidate-vrf", index, rp["vrf"] in vrfs)
    for index, group in enumerate(settings.get("vrrp-group", []), start=1):
        ref("vrrp-group-interface", index, group["interface"] in interface_names)
        for tracked in group.get("track-interface", []):
            ref("vrrp-track-interface", index, tracked in interface_names)
    object_names = {row["name"] for row in settings.get("eos-track", [])}
    for index, track in enumerate(settings.get("eos-track", []), start=1):
        ref("eos-track-interface", index, track["interface"] in interface_names)
    for index, probe in enumerate(device.get("active-probes", {}).get("operation", []), start=1):
        if "source-interface" in probe:
            ref("probe-source-interface", index, probe["source-interface"] in interface_names)
        if "vrf" in probe:
            ref("probe-vrf", index, probe["vrf"] in vrfs)
    for index, limit in enumerate(
        device.get("sonic-storm-control", {}).get("storm-limit", []), start=1
    ):
        ref("sonic-storm-port", index, limit["interface"] in interface_names)
    for index, port in enumerate(device.get("sonic-switching", {}).get("port", []), start=1):
        ref("sonic-stp-port", index, port["interface"] in interface_names)
    switching = device.get("sonic-switching", {})
    mclag_domains = {row["domain-id"] for row in switching.get("mclag-domain", [])}
    member_links = Counter(
        row["config"]["aggregate-id"] for row in interfaces if "aggregate-id" in row["config"]
    )
    for index, domain in enumerate(switching.get("mclag-domain", []), start=1):
        ref("sonic-mclag-peer-link", index, domain["peer-link"] in interface_names)
        if domain["peer-link"].startswith("PortChannel"):
            ref("sonic-mclag-peer-member-links", index, domain["peer-link"] in member_links)
    for index, member in enumerate(switching.get("mclag-member", []), start=1):
        ref("sonic-mclag-domain", index, member["domain-id"] in mclag_domains)
        ref("sonic-mclag-portchannel", index, member["interface"] in interface_names)
        ref("sonic-mclag-member-links", index, member["interface"] in member_links)
    fg = device.get("sonic-fg-ecmp", {})
    for index, member in enumerate(fg.get("next-hop-member", []), start=1):
        ref(
            "sonic-fg-ecmp-link", index, not member.get("link") or member["link"] in interface_names
        )
    vlan_ids = {row["vlan-id"] for row in device.get("vlans", {}).get("vlan", [])}
    if switching.get("vlan-stp") or switching.get("vlan-port-stp"):
        active_vlans = {v["vlan-id"] for v in switching.get("vlan-stp", [])}
        stp_ports = {p["interface"] for p in switching.get("port", [])}
        members = {
            (r["vlan-id"], r["interface"]) for r in device.get("vlans", {}).get("member", [])
        }
        for index, row in enumerate(switching.get("vlan-stp", []), 1):
            ref("sonic-stp-vlan", index, row["vlan-id"] in vlan_ids)
        for index, row in enumerate(switching.get("vlan-port-stp", []), 1):
            vlan, port = row["vlan-id"], row["interface"]
            ref("sonic-stp-vlan-port-instance", index, vlan in active_vlans)
            ref("sonic-stp-vlan-port-interface", index, port in stp_ports)
            ref("sonic-stp-vlan-port-membership", index, (vlan, port) in members)
    for index, row in enumerate(device.get("mac-learning", {}).get("vlan", []), 1):
        ref("mac-learning-vlan", index, row["vlan-id"] in vlan_ids)
    for index, timer in enumerate(device.get("mac-aging", {}).get("vlan-timer", []), 1):
        ref("mac-aging-vlan", index, timer["vlan"] in vlan_ids)
    if controls := device.get("eos-vlan-controls"):
        groups = controls.get("vlan-trunk-groups", [])
        names = {r["name"] for r in groups}
        for index, row in enumerate(groups, 1):
            ref("eos-trunk-group-vlan", index, row["vlan-id"] in vlan_ids)
        for index, row in enumerate(controls.get("interface-trunk-groups", []), 1):
            ref("eos-trunk-group-interface", index, row["interface"] in interface_names)
            ref("eos-trunk-group-name", index, row["name"] in names)
        for index, vid in enumerate(controls.get("autostate-disabled", []), 1):
            ref("eos-autostate-vlan", index, vid in vlan_ids)
            ref("eos-autostate-svi", index, f"Vlan{vid}" in interface_names)
        for index, vid in enumerate(controls.get("stp-disabled-vlans", []), 1):
            ref("eos-spanning-tree-vlan", index, vid in vlan_ids)
    for index, port in enumerate(device.get("interfaces", {}).get("interface", []), 1):
        cfg = port["config"]
        if cfg.get("mode") == "dot1q-tunnel" and "access-vlan" in cfg:
            ref("qinq-access-service-vlan", index, cfg["access-vlan"] in vlan_ids)
        if cfg.get("vlan-mapping"):
            ref(
                "qinq-mapped-service-vlan",
                index,
                all(item["service-vlan"] in vlan_ids for item in cfg["vlan-mapping"]),
            )
    for index, interface in enumerate(interfaces, start=1):
        if "sonic-ra" in interface["config"] and interface["name"].startswith("Vlan"):
            ref("sonic-ra-vlan", index, int(interface["name"][4:]) in vlan_ids)
    for index, group in enumerate(device.get("xr-storm", {}).get("bridge-group", []), start=1):
        for domain in group["bridge-domain"]:
            for attachment in domain["attachment-circuit"]:
                ref("storm-attachment-circuit", index, attachment["interface"] in interface_names)
    # Mirror sonic.write_interface. Address-only and aggregate-member rows
    # identify an interface but do not declare a CONFIG_DB PORT record.
    physical_ports = {
        row["name"]
        for row in interfaces
        if row["name"].startswith("Ethernet")
        and (
            len(row["config"]) == 1 or not set(row["config"]).isdisjoint(sonic.PORT_FIELDS.values())
        )
    }
    schedulers = {
        item["key"]
        for item in device.get("sonic-buffers", {}).get("entry", [])
        if item["kind"] == "scheduler"
    }
    for index, binding in enumerate(device.get("sonic-qos", {}).get("qos-binding", []), start=1):
        if binding["port"] != "global":
            ref("sonic-qos-port", index, binding["port"] in physical_ports)
        if "scheduler" in binding:
            ref("sonic-qos-scheduler", index, binding["scheduler"] in schedulers)
    for index, cable in enumerate(device.get("sonic-mux", {}).get("cable", []), start=1):
        ref("sonic-mux-port", index, cable["interface"] in interface_names)
    for index, port in enumerate(device.get("sonic-access", {}).get("pac-port", []), start=1):
        ref("sonic-pac-port", index, port["interface"] in interface_names)
    for index, acl_binding in enumerate(device.get("mac-acl", {}).get("mac-binding", []), start=1):
        ref("mac-acl-binding-interface", index, acl_binding["interface"] in interface_names)
    for index, table in enumerate(device.get("sonic-mac", {}).get("table", []), start=1):
        ref("sonic-mac-binding", index, set(table["ports"]) <= interface_names)
    for index, cfg in enumerate(interfaces, start=1):
        members = cfg["config"].get("vyos-bridge", {}).get("bridge-member", [])
        ref(
            "bridge-member-interface",
            index,
            all(member["interface"] in interface_names for member in members),
        )
    bridge_rules = (
        rule
        for chain in device.get("vyos-bridge-filter", {}).get("filter-set", [])
        for rule in chain["bridge-rule"]
    )
    for index, rule in enumerate(bridge_rules, 1):
        for key in ("inbound-interface", "outbound-interface"):
            if key in rule:
                ref("bridge-filter-" + key, index, rule[key] in interface_names)
    flows = device.get("flow-export", {})
    if flows.get("profile") == "nxos":
        ref("flow-netflow-feature", 1, flows.get("enabled") is True)
    flow_names = {
        key: {row["flow-name"] for row in flows.get("flow-" + key, [])}
        for key in ("monitor", "sampler", "record", "exporter", "tracker")
    }
    for index, entry in enumerate(flows.get("flow-monitor", []), 1):
        for key in ("record", "exporter"):
            if key in entry and not (key == "record" and flows["profile"] == "iosxr"):
                ref("flow-monitor-" + key, index, entry[key] in flow_names[key])
    for index, entry in enumerate(flows.get("flow-interface", []), 1):
        ref("flow-interface", index, entry["flow-name"] in interface_names)
        for key in ("monitor", "sampler", "tracker"):
            if key in entry.get("attachment", {}):
                ref("flow-interface-" + key, index, entry["attachment"][key] in flow_names[key])
    if flows.get("profile") == "vyos":
        if "vrf" in flows:
            ref("flow-export-vrf", 1, flows["vrf"] in vrfs)
        local_flow_interfaces = {
            row["name"]
            for row in interfaces
            if "vrf" not in flows or row["config"].get("vrf") == flows["vrf"]
        }
        local_flow_addresses = {
            str(ip_interface(prefix).ip)
            for row in interfaces
            if row["name"] in local_flow_interfaces
            for prefix in row["config"].get("address", [])
            if "/" in prefix
        }
        for index, entry in enumerate(flows.get("flow-collector", []), 1):
            if "source-interface" in entry:
                source = entry["source-interface"]
                ref("flow-collector-source", index, source in interface_names)
                if source in interface_names and "vrf" in flows:
                    ref("flow-collector-source-vrf", index, source in local_flow_interfaces)
            if "source-address" in entry:
                ref(
                    "flow-collector-local-address",
                    index,
                    entry["source-address"] in local_flow_addresses,
                )
    for index, entry in enumerate(flows.get("flow-exporter", []), 1):
        if "source-interface" in entry:
            ref("flow-exporter-source", index, entry["source-interface"] in interface_names)
    for index, entry in enumerate(flows.get("flow-tracker", []), 1):
        if "exporter-name" in entry:
            ref("flow-tracker-exporter", index, entry["exporter-name"] in flow_names["exporter"])
    sampling = device.get("sflow", {})
    collectors = {row["id"] for row in sampling.get("collector", [])}
    for index, port in enumerate(sampling.get("interface", []), start=1):
        ref("sflow-interface", index, port["name"] in interface_names)
        for direction in ("input", "output", "counter-sampling"):
            if direction in port:
                ref(
                    "sflow-" + direction + "-collector",
                    index,
                    port[direction]["collector-id"] in collectors,
                )
    for index, port in enumerate(sampling.get("sonic-session", []), start=1):
        if port["port"] != "all":
            ref("sflow-session-port", index, port["port"] in interface_names)
    for index, source in enumerate(sampling.get("data-source", []), start=1):
        name = "Ethernet" + source.split()[1]
        ref("sflow-data-source", index, name in interface_names)
    if collector := sampling.get("nxos-collector"):
        ref("sflow-collector-vrf", 1, collector["vrf"] in vrfs | {"default", "management"})
    if exporter := sampling.get("exporter"):
        ref("sflow-exporter-source", 1, exporter["source-interface"] in interface_names)
    agent = sampling.get("agent-interface") or sampling.get("sonic-global", {}).get("agent-id")
    if agent:
        ref("sflow-agent-interface", 1, agent in interface_names)
    from . import eos_carrier, eos_segment

    eos_carrier.references(device, ref)
    eos_segment.references(device, ref)
    circuits = device.get("cisco-l2vpn", {})
    service_instances = {
        (r["interface"].casefold(), r["id"])
        for r in device.get("ethernet-services", {}).get("service-instance", [])
    }
    for index, domain in enumerate(circuits.get("bridge-attachment", []), 1):
        ref(
            "cisco-vpls-service-instance",
            index,
            all(
                (member["interface"].casefold(), member["service-instance"]) in service_instances
                for member in domain.get("members", [])
            ),
        )
    subinterfaces = {
        row["name"]
        for row in device.get("interfaces", {}).get("interface", [])
        if "dot1q" in row["config"]
    }
    for index, connection in enumerate(circuits.get("xconnect", []), 1):
        if "." in connection["interface"]:
            ref("cisco-xconnect-encapsulation", index, connection["interface"] in subinterfaces)
    labels = device.get("mpls", {})
    for index, link in enumerate(labels.get("interface", []), start=1):
        ref("mpls-interface", index, link["name"] in interface_names)
    for index, vrf in enumerate(labels.get("ldp-vrf", []), start=1):
        ref("mpls-vrf", index, vrf["name"] in vrfs)
    if labels.get("profile") in {"ios", "iosxe", "nxos"} and "router-id" in labels:
        ref(
            "ldp-router-id-interface",
            1,
            labels["router-id"].lower() in {i.lower() for i in interface_names},
        )
    policy = device.get("routing-policy", {})

    route_maps = {row["name"] for row in policy.get("route-map", [])}
    route_policies = {row["name"] for row in policy.get("route-policy", [])}
    prefix_lists = {(row["family"], row["name"]) for row in policy.get("prefix-list", [])}

    def bgp_prefix_lists(peer, family, index):
        controls = peer.get("config", {}).get("peer-controls", {})
        for direction in ("in", "out"):
            if name := controls.get("prefix-list-" + direction):
                ref("bgp-prefix-list-" + direction, index, (family, name) in prefix_lists)

    if "sonic-bgp" in device:
        from . import sonic_bgp

        sonic_bgp.references(device, ref, vrfs)
    prefix_sets = {row["name"] for row in policy.get("prefix-set", [])}
    bgp_filters = {(row["kind"], row["name"]) for row in policy.get("bgp-filter", [])}
    acl_definitions = {
        (row["platform"], row["family"], row["name"])
        for row in device.get("access-lists", {}).get("cli-acl", [])
    }
    if "xe-appnav" in device:
        xe_appnav.references(device, vrfs, acl_definitions, ref)
    acl_rows = {
        (row["platform"], row["family"], row["name"]): row
        for row in device.get("access-lists", {}).get("cli-acl", [])
    }
    match_index = 0
    for cls in zones.get("inspect-class", []):
        for entry in cls.get("match-entry", []):
            if "acl-name" in entry or "acl-number" in entry:
                match_index += 1
                name = entry.get("acl-name") or str(entry["acl-number"])
                ref(
                    "zone-firewall-ipv4-acl",
                    match_index,
                    (zones["profile"], "ipv4", name) in acl_definitions,
                )
    for index, interface in enumerate(interfaces, 1):
        for mapping in interface["config"].get("eos-static-nat", []):
            if "access-list" in mapping:
                ref(
                    "nat-access-list",
                    index,
                    ("eos", "ipv4", mapping["access-list"]) in acl_definitions,
                )
        source = interface.get("config", {}).get("urpf", {})
        for family in ("ipv4", "ipv6"):
            if acl := source.get(family, {}).get("access-list"):
                ref(
                    f"urpf-{family}-exception-acl",
                    index,
                    (source["profile"], family, acl) in acl_definitions,
                )
    if nat64 := device.get("ios-nat64"):
        prefix = nat64.get("stateful-prefix", {})
        if "vrf" in prefix:
            ref("ios-nat64-prefix-vrf", 1, prefix["vrf"] in vrfs)
        for index, row in enumerate(nat64.get("dynamic-mapping", []), 1):
            ref("ios-nat64-ipv6-list", index, (nat64["profile"], "ipv6", row["acl"]) in acl_rows)
            if "vrf" in row:
                ref("ios-nat64-mapping-vrf", index, row["vrf"] in vrfs)
    xr_services = device.get("xr-nat64", {}).get("cgn-service", [])
    service_ports = {}
    if xr_services:
        service_ports = {
            row["name"]: row["config"] for row in interfaces if row["name"].startswith("ServiceApp")
        }
    for family in ("ipv4", "ipv6"):
        position = 0
        for service in xr_services:
            for instance in service["nat64-stateful"]:
                for number in instance.get("serviceapp-" + family, []):
                    position += 1
                    config = service_ports.get(f"ServiceApp{number}")
                    ref("xr-nat64-serviceapp-" + family, position, config is not None)
                    if config is not None:
                        ref(
                            "xr-nat64-serviceapp-address-" + family,
                            position,
                            any(
                                ip_interface(address).version == int(family[-1])
                                for address in config.get("address", [])
                            ),
                        )
    for index, row in enumerate(managed_nat.get("nat64-mapping", []), 1):
        ref("managed-nat64-ipv6-list", index, ("iosxe_sdwan", "ipv6", row["list"]) in acl_rows)
    nxos_features = set(device.get("system", {}).get("config", {}).get("nxos-feature", []))
    if "analytics-enabled" in device.get("nxos-geneve", {}):
        ref("nxos-geneve-analytics-feature", 1, "analytics" in nxos_features)
    if campus := device.get("ios-campus-vxlan"):
        ios_campus.references(campus, interfaces, vrfs, ref)
    if lisp := device.get("xr-lisp"):
        sets = {row["name"] for row in lisp.get("lisp-locator-set", [])}
        for index, table in enumerate(lisp.get("lisp-eid-table", []), 1):
            if table["table"] != "default":
                ref("xr-lisp-vrf", index, table["table"] in vrfs)
            for name in (
                table.get("source-locator-set"),
                table.get("modify-discovered", {}).get("locator-set"),
            ):
                if name:
                    ref("xr-lisp-locator-set", index, name in sets)
    if device.get("lisp-itr", {}).get("profile") == "nxos":
        ref("nxos-lisp-feature", 1, "lisp" in nxos_features)
    if otv := device.get("nxos-otv"):
        ref("nxos-otv-feature", 1, "otv" in nxos_features)
        if "site-vlan" in otv:
            ref("nxos-otv-site-vlan", 1, otv["site-vlan"] in vlan_ids)
        ports = {name.replace(" ", "") for name in cli_interfaces}
        for index, overlay in enumerate(otv.get("overlay-interface", []), 1):
            ref(
                "nxos-otv-join-interface",
                index,
                overlay["join-interface"].casefold().replace(" ", "") in ports,
            )
            ref("nxos-otv-extended-vlans", index, set(overlay.get("extend-vlan", [])) <= vlan_ids)

    system = device.get("system", {}).get("config", {})
    if source := system.get("nxos-ssh-source-interface"):
        ref("nxos-ssh-source-interface", 1, source.casefold() in cli_interfaces)
    for index, source in enumerate(system.get("nxos-ssh-vrf-source", []), 1):
        ref(
            "nxos-ssh-vrf-interface", index, source["source-interface"].casefold() in cli_interfaces
        )
        ref("nxos-ssh-source-vrf", index, source["vrf"] in vrfs | {"default", "management"})
    oam = device.get("ethernet-oam", {})
    for index, row in enumerate(oam.get("oam-port", []), 1):
        ref("oam-interface", index, row["name"] in interface_names)
    forwarding = device.get("pbr-policy", {})
    for index, row in enumerate(forwarding.get("interface", []), 1):
        ref("pbr-interface", index, row["name"] in interface_names)
    for index, row in enumerate(forwarding.get("route", []), 1):
        for name in row["interface"]:
            ref("pbr-interface", index, name in interface_names)
    probes = device.get("active-probes", {})
    ops = {op["id"] for op in probes.get("operation", [])}
    tracks = set()
    for index, track in enumerate(probes.get("track", []), 1):
        tracks.add(track["id"])
        ref("tracked-sla-operation", index, track["operation-id"] in ops)
    for index, row in enumerate(system.get("interface-track", []), 1):
        tracks.add(row["id"])
        ref("tracked-interface", index, row["interface"].casefold() in cli_interfaces)
    for index, row in enumerate(system.get("route-track", []), 1):
        tracks.add(row["id"])
        if "vrf" in row:
            ref("tracked-prefix-vrf", index, row["vrf"] in vrfs)
    tracks.update(system.get("service-track", []))
    tracks.update(row["id"] for row in system.get("track-list", []))
    for index, row in enumerate(system.get("track-list", []), 1):
        ref("track-list-member", index, all(m["id"] in tracks for m in row["track-member"]))
    # SONiC ifname and nexthop-vrf are positional ECMP columns. Check
    # every path in its own list even when the destination VRF resolves.
    interface_vrfs = {i["name"]: i["config"].get("vrf") for i in interfaces}
    for kind in ("static-route", "vrf-static-route"):
        for index, path in enumerate(routing.get(kind, []), 1):
            lookup = path.get("sonic-options", {}).get("next-hop-vrf")
            if lookup:
                ref(f"{kind}-next-hop-vrf", index, lookup in vrfs)
            if path.get("outgoing-interface"):
                port = path["outgoing-interface"]
                ref(f"{kind}-interface", index, port in interface_names)
                # Missing interface VRF data on a fragment does not identify a
                # conflict. Compare only when both table names are explicit.
                table = lookup or path.get("vrf")
                declared = interface_vrfs.get(port)
                if declared is not None and table is not None:
                    ref(f"{kind}-interface-vrf", index, declared == table)

    for index, route in enumerate(routing.get("static-route", []), 1):
        if "track" in route:
            ref("static-route-track", index, route["track"] in tracks)
        if "exit-interface" in route:
            ref("static-route-exit-interface", index, route["exit-interface"] in interface_names)
    for index, interface in enumerate(device.get("interfaces", {}).get("interface", []), 1):
        for binding in interface["config"].get("pbr-attachment", []):
            ref("pbr-route-map", index, binding["route-map"] in route_maps)
            if binding["profile"] == "nxos":
                ref("pbr-nxos-feature", index, "pbr" in nxos_features)
                if interface["name"].startswith("Vlan"):
                    ref("pbr-svi-feature", index, "interface-vlan" in nxos_features)
    if vrf := device.get("management-apis", {}).get("eos-netconf-ssh", {}).get("vrf"):
        ref("netconf-ssh-vrf", 1, vrf in vrfs or vrf == "default")
    https = device.get("management-apis", {}).get("eos-restconf-https")
    for label, transports in (
        ("eos-gnmi", device.get("telemetry", {}).get("eos-gnmi", {}).get("grpc-transport", [])),
        ("eos-restconf", [https] if https else []),
    ):
        for index, transport in enumerate(transports, 1):
            if vrf := transport.get("vrf"):
                ref(label + "-vrf", index, vrf in vrfs or vrf == "default")
            if acl := transport.get("ip-access-group"):
                row = acl_rows.get(("eos", "ipv4", acl))
                ref(label + "-standard-acl", index, row is not None and row["type"] == "standard")
            if "ssl-profile" in transport:
                # A name alone cannot establish an installed EOS SSL profile.
                ref(label + "-ssl-profile", index, False)
    if vrf := device.get("management-apis", {}).get("xr-netconf-vrf"):
        ref("netconf-ssh-vrf", 1, vrf in vrfs)
    if "ios-netconf" in system:
        ref("ios-netconf-ssh-version", 1, system.get("ssh-version") == 2)
        service = system["ios-netconf"]
        if "access-list" in service:
            ref(
                "ios-netconf-acl",
                1,
                any(
                    row["platform"] == "ios"
                    and row["type"] == "standard"
                    and row.get("numbered")
                    and row["name"] == str(service["access-list"])
                    for row in device.get("access-lists", {}).get("cli-acl", [])
                ),
            )

    access = device.get("local-access", {})
    if access.get("profile") == "eos":
        roles = {"network-admin", "network-operator"}
        roles.update(row["name"] for row in device.get("eos-roles", {}).get("role", []))
        for index, account in enumerate(access.get("account-privilege", []), 1):
            ref("eos-account-role", index, account["role"] in roles)
    groups = {r["name"] for r in access.get("operator-group", [])}
    for index, user in enumerate(access.get("operator-membership", []), 1):
        ref("operator-group", index, set(user["group"]) <= groups)

    if source := device.get("file-services", {}).get("tftp-client-source-interface"):
        ref("tftp-source-interface", 1, source in interface_names)
    tftp = device.get("vyos-files", {}).get("tftp-server", {})
    for index, listener in enumerate(tftp.get("tftp-listener", []), 1):
        if "vrf" in listener:
            ref("tftp-vrf", index, listener["vrf"] in vrfs)

    from .ospfv3 import referenced_process

    v3_processes = routing.get("ospfv3-process", [])
    v3_ids = {row["id"] for row in v3_processes}
    bfd = routing.get("bfd", {}).get("setting", [])
    profiles = {r["name"] for r in bfd if r["kind"] == "named-profile"}
    for kind in ("static-route", "vrf-static-route", "vyos-interface-route"):
        for index, route in enumerate(routing.get(kind, []), 1):
            if kind == "vyos-interface-route":
                data = route
                if route["table"] != "default":
                    ref("vyos-interface-route-vrf", index, route["table"] in vrfs)
            else:
                data = route.get("vyos-options", {})
            if "interface" in data:
                ref(f"{kind}-interface", index, data["interface"] in interface_names)
            if "next-hop-vrf" in data and data["next-hop-vrf"] != "default":
                ref(f"{kind}-next-hop-vrf", index, data["next-hop-vrf"] in vrfs)
            if "profile-name" in data.get("bfd", {}):
                ref(f"{kind}-bfd-profile", index, data["bfd"]["profile-name"] in profiles)
    for index, row in enumerate(bfd, 1):
        if "profile-name" in row:
            ref("bfd-profile", index, row["profile-name"] in profiles)
        if "source-interface" in row:
            ref("bfd-source-interface", index, row["source-interface"] in interface_names)
        if "vrf" in row:
            ref("bfd-vrf", index, row["vrf"] in vrfs)

    for process in v3_processes:
        for index, link in enumerate(process.get("ospfv3-link", []), 1):
            if "bfd-profile" in link:
                ref("ospfv3-bfd-profile", index, link["bfd-profile"] in profiles)

    translation = device.get("nat44", {})
    pools = {r["name"] for r in translation.get("address-pool", [])}
    for index, mapping in enumerate(translation.get("static-mapping", []), 1):
        if "vrf" in mapping:
            ref("nat-vrf", index, mapping["vrf"] in vrfs)
        if "global-interface" in mapping:
            ref(
                "nat-static-interface",
                index,
                mapping["global-interface"].casefold() in cli_interfaces,
            )
    for index, mapping in enumerate(translation.get("dynamic-mapping", []), 1):
        if "route-map" in mapping:
            ref("nat-route-map", index, mapping["route-map"] in route_maps)
        else:
            ref(
                "nat-access-list",
                index,
                (translation["profile"], "ipv4", mapping["access-list"]) in acl_definitions,
            )
        if "vrf" in mapping:
            ref("nat-vrf", index, mapping["vrf"] in vrfs)
        if "pool" in mapping:
            ref("nat-address-pool", index, mapping["pool"] in pools)
        if "interface" in mapping:
            ref("nat-egress-interface", index, mapping["interface"].casefold() in cli_interfaces)
    for index, binding in enumerate(translation.get("binding", []), 1):
        ref("nat-address-pool", index, binding["pool"] in pools)
    for index, rule in enumerate(translation.get("translation-rule", []), 1):
        for key in ("inbound-interface", "outbound-interface"):
            if key in rule:
                ref("nat-interface", index, rule[key] in interface_names)
    for index, service in enumerate(translation.get("cgn-service", []), 1):
        for mapping in service["vrf-map"]:
            for key in ("inside-vrf", "outside-vrf"):
                if key in mapping:
                    ref("nat-" + key, index, mapping[key] in vrfs)

    from . import large_community as large

    def large_refs(row, index):
        for field in sorted(large.SELECT & row.keys()):
            for name in large.references(row[field]):
                ref("large-community-list", index, (large.KIND, name) in bgp_filters)

    position = 0
    for route_map in policy.get("route-map", []):
        for statement in route_map.get("statement", []):
            position += 1
            if match := statement.get("nat-match"):
                ref(
                    "nat-match-access-list",
                    position,
                    (translation["profile"], "ipv4", match["access-list"]) in acl_definitions,
                )
                if "interface" in match:
                    ref(
                        "nat-match-interface",
                        position,
                        match["interface"].casefold() in cli_interfaces,
                    )
            if clause := statement.get("pbr"):
                ref(
                    "pbr-acl",
                    position,
                    (clause["profile"], clause["family"], clause["access-list"]) in acl_definitions,
                )
                for hop in clause.get("pbr-hop", []):
                    if "track" in hop:
                        ref("pbr-track", position, hop["track"] in tracks)
            for field, family in (
                ("match-ipv4-prefix-list", "ipv4"),
                ("match-ipv6-prefix-list", "ipv6"),
            ):
                if field in statement:
                    ref(
                        "route-map-prefix-list",
                        position,
                        (family, statement[field]) in prefix_lists,
                    )
            large_refs(statement, position)
            for field, kind in (("match-community", "community"), ("match-as-path", "as-path")):
                if field in statement:
                    ref("route-map-bgp-filter", position, (kind, statement[field]) in bgp_filters)

    for index, row in enumerate(policy.get("route-policy", []), start=1):
        large_refs(row, index)
        if "prefix-set-ref" in row:
            ref("route-policy-prefix-set", index, row["prefix-set-ref"] in prefix_sets)
        for branch in row.get("destination-filter", {}).get("destination-branch", []):
            ref("route-policy-prefix-set", index, branch["prefix-set-ref"] in prefix_sets)

    bgp = routing.get("bgp", {})
    for index, neighbor in enumerate(device.get("vyos-bgp-policy", {}).get("neighbor", []), 1):
        for binding in neighbor.get("vyos-af-policy", []):
            family = "ipv4" if binding["family"] == "ipv4-unicast" else "ipv6"
            definitions = (
                route_maps
                if binding["kind"] == "route-map"
                else {name for defined_family, name in prefix_lists if defined_family == family}
            )
            ref("vyos-bgp-" + binding["kind"], index, binding["name"] in definitions)
    for key in ("ospfv2-process", "isis-process"):
        for index, process in enumerate(routing.get(key, []), 1):
            for position, row in enumerate(process.get("nxos-ospf-area-filter", []), 1):
                ref("ospfv2-route-map", position, row["route-map"] in route_maps)
            for position, row in enumerate(process.get("vyos-ospf-interface", []), 1):
                ref("ospfv2-interface", position, row["name"] in interface_names)
            for row in process.get("igp-redistribution", {}).get("source-protocol", []):
                for kind, definitions in (
                    ("route-map", route_maps),
                    ("route-policy", route_policies),
                ):
                    if kind in row:
                        ref(f"{key}-{kind}", index, row[kind] in definitions)
    for index, cache in enumerate(device.get("rpki", {}).get("cache", []), 1):
        if "vrf" in cache:
            ref("rpki-cache-vrf", index, cache["vrf"] in vrfs | {"default", "management"})
        if "bind-source" in cache:
            ref("rpki-source-interface", index, cache["bind-source"].casefold() in cli_interfaces)
    dhcp = device.get("cisco-dhcp", {})
    for index, scope in enumerate(dhcp.get("pool", []) + dhcp.get("daps-pool", []), 1):
        if "vrf" in scope:
            ref("dhcp-server-vrf", index, scope["vrf"] in vrfs | {"default"})
    exports = device.get("sonic-redistribution", {})
    definitions = {r["name"] for r in exports.get("route-map-set", [])}
    rules = {r["name"] for r in exports.get("route-map-statement", [])}
    sonic_sets = {
        group["name"]: group.get("mode", "IPv4")
        for group in device.get("sonic-prefix-sets", {}).get("prefix-set", [])
        if group.get("sequenced-prefix") or group.get("unsequenced-prefix")
    }
    for index, rule in enumerate(exports.get("route-map-statement", []), 1):
        if "match-prefix-set" in rule:
            ref("sonic-route-map-prefix-set", index, rule["match-prefix-set"] in sonic_sets)
        if "match-ipv6-prefix-set" in rule:
            ref(
                "sonic-route-map-ipv6-prefix-set",
                index,
                sonic_sets.get(rule["match-ipv6-prefix-set"]) == "IPv6",
            )
    for index, rule in enumerate(exports.get("redistribution", []), 1):
        ref("redistribution-vrf", index, rule["vrf"] in vrfs | {"default"})
        if "route-map" in rule:
            ref("redistribution-map-set", index, rule["route-map"] in definitions)
            ref("redistribution-map-statement", index, rule["route-map"] in rules)
    for index, row in enumerate(bgp.get("peer-templates", {}).get("definition", []), start=1):
        config = row["config"]
        for field in ("route-map-in", "route-map-out"):
            if field in config:
                ref("bgp-template-route-map", index, config[field] in route_maps)
        if "update-source" in config:
            ref("bgp-template-source-interface", index, config["update-source"] in interface_names)
    neighbors = {peer["address"] for peer in bgp.get("neighbor", [])}
    for index, row in enumerate(device.get("flowspec", {}).get("address-family", []), 1):
        if row["neighbor"] != "global":
            ref("flowspec-neighbor", index, row["neighbor"] in neighbors)
    for index, neighbor in enumerate(
        device.get("vyos-bgp-policy", {}).get("neighbor", []), start=1
    ):
        ref("vyos-bgp-policy-neighbor", index, neighbor["address"] in neighbors)
    for index, peer in enumerate(bgp.get("neighbor", []), 1):
        if source := peer["config"].get("update-source"):
            ref("bgp-source-interface", index, source["interface"].casefold() in cli_interfaces)
    for index, peer in enumerate(bgp.get("evpn", {}).get("evpn-peer", []), 1):
        ref("evpn-peer", index, peer["address"] in neighbors)
        for kind, definitions in (("route-map", route_maps), ("route-policy", route_policies)):
            for direction in ("in", "out"):
                if name := peer.get(f"{kind}-{direction}"):
                    ref("evpn-" + kind, index, name in definitions)
    # A process in a service VRF cannot supply the global BGP table.
    global_ospf = {row["id"] for row in routing.get("ospfv2-process", []) if "vrf" not in row}
    for index, family in enumerate(bgp.get("afi-safi", []), start=1):
        for position, binding in enumerate(family.get("eos-network-policy", []), start=1):
            ref("bgp-network-route-map", position, binding["route-map"] in route_maps)
        for position, _ in enumerate(family.get("peer-group-limit", []), start=1):
            # This profile does not model creation of a peer group. Never
            # resolve a name against a direct peer, policy or Manager object.
            ref("bgp-external-peer-group", position, False)
        if selection := family.get("path-selection", {}).get("selection-policy"):
            ref("bgp-add-path-policy", index, selection in route_policies)
        if "redistribute-omp-route-map" in family:
            ref("bgp-route-map", index, family["redistribute-omp-route-map"] in route_maps)
        for position, source in enumerate(family.get("redistribute-ospf", []), start=1):
            ref(
                "bgp-ospf-redistribution-process",
                position,
                str(source["process-id"]) in global_ospf,
            )
            if "route-map" in source:
                ref("bgp-route-map", position, source["route-map"] in route_maps)
            if "route-policy" in source:
                ref("bgp-route-policy", position, source["route-policy"] in route_policies)
        if family.get("profile") == "vyos":
            for source in ("connected", "static"):
                field = "redistribute-" + source + "-route-map"
                if field in family:
                    ref("bgp-route-map", index, family[field] in route_maps)
        for peer in family.get("peer", []):
            bgp_prefix_lists(peer, family["name"].split("-")[0], index)
            for field in ("route-map-in", "route-map-out"):
                if field in peer.get("config", {}):
                    ref("bgp-route-map", index, peer["config"][field] in route_maps)
    for index, instance in enumerate(bgp.get("vpn-instance", []), 1):
        for peer in instance.get("neighbor", []):
            if source := peer["config"].get("update-source"):
                ref(
                    "bgp-source-interface"
                    if instance["profile"] == "nxos"
                    else "iosxr-vpn-customer-source-interface",
                    index,
                    source.casefold() in cli_interfaces,
                )
            for family in peer["neighbor-afi-safi"]:
                for field in ("route-map-in", "route-map-out"):
                    if name := family["config"].get(field):
                        ref("bgp-route-map", index, name in route_maps)
                for field in ("route-policy-in", "route-policy-out"):
                    if name := family["config"].get(field):
                        ref("iosxr-vpn-customer-route-policy", index, name in route_policies)
    for index, family in enumerate(bgp.get("vrf-afi-safi", []), start=1):
        ref("bgp-vrf", index, family["vrf"] in vrfs)
        for field in (
            "redistribute-omp-route-map",
            "redistribute-connected-route-map",
            "redistribute-static-route-map",
        ):
            if field in family:
                ref("bgp-route-map", index, family[field] in route_maps)
        for peer in family.get("neighbor", []):
            bgp_prefix_lists(peer, family["name"].split("-")[0], index)
            for field in ("route-map-in", "route-map-out"):
                if field in peer.get("config", {}):
                    ref("bgp-route-map", index, peer["config"][field] in route_maps)
    for index, peer in enumerate(bgp.get("neighbor", []), start=1):
        bgp_prefix_lists(peer, "ipv4", index)
        controls = peer["config"].get("peer-controls", {})
        for field in ("route-map-in", "route-map-out", "default-originate-route-map"):
            if field in controls:
                ref("bgp-neighbor-route-map", index, controls[field] in route_maps)
        for family in peer.get("neighbor-afi-safi", []):
            config = family.get("config", {})
            if family["profile"] == "iosxr":
                for field in ("route-policy-in", "route-policy-out"):
                    if field in config:
                        ref("bgp-route-policy", index, config[field] in route_policies)
            else:
                for field in ("route-map-in", "route-map-out"):
                    if field in config:
                        ref("bgp-route-map", index, config[field] in route_maps)

    aaa = device.get("aaa-servers", {})
    guest = device.get("iox", {})
    if guest.get("profile") == "ios":
        if name := guest.get("authentication-list"):
            ref("ios-iox-aaa-new-model", 1, aaa.get("enabled") is True)
            ref(
                "ios-iox-login-list",
                1,
                any(
                    row["profile"] == "ios"
                    and row["kind"] == "authentication-login"
                    and row["name"] == name
                    for row in aaa.get("method-list", [])
                ),
            )
        if port := guest.get("client-interface"):
            cfg = next((p["config"] for p in interfaces if p["name"] == port), None)
            ref("ios-iox-client-interface", 1, cfg is not None)
            if cfg is not None:
                client = cfg.get("address-client", {})
                ref("ios-iox-client-port-active", 1, cfg.get("enabled") is not False)
                ref(
                    "ios-iox-client-ipv6",
                    1,
                    bool(
                        client.get("ipv6-enable")
                        or client.get("autoconfig")
                        or client.get("ipv6")
                        or any(":" in address for address in cfg.get("address", []))
                    ),
                )
    endpoints = [*aaa.get("server", []), *aaa.get("eos-endpoints", {}).get("eos-host", [])]
    configured = {
        server["protocol"]
        for server in endpoints
        if not server.get("disabled") and server.get("auth-port") != 0
    }
    # Wired lists are separate from login/EXEC lists. A named definition alone
    # is not a binding to a switchport. Match only the same profile's default.
    vlan_names = {}
    for vlan in device.get("vlans", {}).get("vlan", []):
        if label := vlan.get("config", {}).get("name"):
            vlan_names.setdefault(label, []).append(vlan["vlan-id"])
    for index, interface in enumerate(interfaces, 1):
        cfg = interface["config"]
        voice = cfg.get("catalyst-voice-vlan", {})
        if "vlan-id" in voice:
            ref("catalyst-voice-vlan", index, voice["vlan-id"] in vlan_ids)
        if "vlan-name" in voice:
            ref("catalyst-voice-vlan", index, len(vlan_names.get(voice["vlan-name"], [])) == 1)
        auth = cfg.get("dot1x")
        if not auth:
            continue
        if auth["profile"] in {"ios", "iosxe"}:
            for code, vid in (
                ("dot1x-restricted-vlan", auth.get("failure", {}).get("vlan-id")),
                ("dot1x-guest-vlan", auth.get("no-response-vlan")),
                ("dot1x-critical-vlan", auth.get("server-dead", {}).get("vlan-id")),
            ):
                if vid is not None:
                    ref(code, index, vid in vlan_ids)
            if "server-dead-voice" in auth:
                ref(
                    "dot1x-critical-voice-assignment",
                    index,
                    "vlan-id" in voice or "vlan-name" in voice,
                )
            ref(
                "dot1x-default-authentication",
                index,
                any(
                    row["profile"] == auth["profile"]
                    and row["name"] == "default"
                    and row["kind"] == "authentication-dot1x"
                    for row in aaa.get("method-list", [])
                ),
            )
        elif auth["profile"] == "eos":
            ref("dot1x-radius-server", index, "radius" in configured)
    xr_radius = aaa.get("xr-radius", {})
    if any(host.get("auth-port") != 0 for host in xr_radius.get("radius-host", [])):
        configured.add("radius")
    xr_accounting_only = set()
    for i, group in enumerate(xr_radius.get("radius-group", []), 1):
        if all(member.get("auth-port") == 0 for member in group["radius-member"]):
            xr_accounting_only.add("group " + group["name"])
        if "vrf" in group:
            ref("aaa-xr-radius-group-vrf", i, group["vrf"] in vrfs)
    if aaa.get("xe-tacacs", {}).get("named-server"):
        configured.add("tacacs-plus")
    # A managed group-private endpoint cannot satisfy the global TACACS+ method.
    for index, host in enumerate(aaa.get("eos-endpoints", {}).get("eos-host", []), 1):
        if "vrf" in host:
            ref("aaa-eos-host-vrf", index, host["vrf"] in vrfs)
    login = aaa.get("vyos-login", {})
    for i, proto in enumerate(("radius", "tacacs"), 1):
        if target := login.get(proto + "-vrf"):
            ref("aaa-vyos-login-vrf", i, target in vrfs)
    for i, (proto, src) in enumerate(
        (
            ("radius", aaa.get("source-address")),
            ("radius", login.get("radius-additional-source")),
            ("tacacs", login.get("tacacs-source-address")),
        ),
        1,
    ):
        if src:
            vrf = login.get(proto + "-vrf")
            ref(
                "aaa-vyos-source-address",
                i,
                any(
                    cfg.get("vrf") == vrf
                    and any(address.split("/")[0] == src for address in cfg.get("address", []))
                    for cfg in (row["config"] for row in interfaces)
                ),
            )
    if "xr-mab" in device:
        ref("xr-mab-radius-server", 1, "radius" in configured)
        for index, policy in enumerate(device["xr-mab"]["dot1x-profile"], 1):
            ref("xr-mab-interface", index, set(policy["interface"]) <= interface_names)
    for index, instance in enumerate(device.get("xr-mstp", {}).get("xr-mstp-instance", []), 1):
        for port in instance["xr-mstp-port"]:
            ref("xr-mstp-interface", index, port["interface-name"] in interface_names)
    methods = [*aaa.get("method-list", []), *aaa.get("command-method-list", [])]
    for index, row in enumerate(methods, 1):
        if row["profile"] in {"ios", "iosxe"}:
            ref("aaa-new-model", index, aaa.get("enabled") is True)
        for method in row.get("method", []):
            if method in xr_accounting_only and row["kind"] == "authentication-login":
                ref("aaa-xr-radius-login-disabled", index, False)
            if method in {"group radius", "radius"}:
                ref("aaa-radius-servers", index, "radius" in configured)
            if method == "group tacacs+":
                ref("aaa-tacacs-servers", index, "tacacs-plus" in configured)
            if method == "ldap":
                ref("aaa-ldap-servers", index, False)
    for section in ("server", "group"):
        for index, row in enumerate(device.get("aaa-servers", {}).get(section, []), start=1):
            if "vrf" in row:
                ref(
                    "aaa-" + section + "-vrf",
                    index,
                    row["vrf"] in vrfs
                    or (
                        row["vrf"] == "management"
                        and "tacacs+"
                        in device.get("system", {}).get("config", {}).get("nxos-feature", [])
                    ),
                )

    vlans = {r["vlan-id"] for r in device.get("vlans", {}).get("vlan", [])}
    for index, row in enumerate(switching.get("mclag-unique-ip", []), 1):
        ref("sonic-mclag-unique-ip-vlan", index, row["vlan-id"] in vlans)
    for index, session in enumerate(device.get("eos-chassis", {}).get("cpu-mirror-session", []), 1):
        for src in session["source"]:
            ref("mirror-source-interface", index, src["interface"].casefold() in cli_interfaces)
    if xr_mirrors := device.get("xr-mirroring"):
        tunnels = {
            r["name"]
            for r in interfaces
            if r["config"].get("ip-tunnel", {}).get("mode") in {"gre-ipv4", "gre-ipv6"}
        }
        for index, session in enumerate(xr_mirrors["session"], 1):
            if "destination" in session:
                ref("mirror-destination-gre-tunnel", index, session["destination"] in tunnels)
            for src in session["source"]:
                ref("mirror-source-interface", index, src["interface"] in interface_names)
    for index, binding in enumerate(device.get("mirroring", {}).get("port-mirror", []), 1):
        ref("mirror-source-interface", index, binding["interface"] in interface_names)
        ref("mirror-destination-interface", index, binding["destination"] in interface_names)
    for index, session in enumerate(device.get("mirroring", {}).get("mirror-session", []), 1):
        for src in session["mirror-source"]:
            if "vlan" in src:
                ref("mirror-source-vlan", index, src["vlan"] in vlans)
            if "interface" in src:
                ref("mirror-source-interface", index, src["interface"].casefold() in cli_interfaces)
            if "access-list" in src:
                ref(
                    "mirror-source-acl",
                    index,
                    ("eos", "ipv4", src["access-list"]) in acl_definitions,
                )
        dst = session["destination"]
        if dst["kind"] == "interface":
            ref(
                "mirror-destination-interface", index, dst["interface"].casefold() in cli_interfaces
            )
    if nexus_l2vpn := device.get("nxos-l2vpn"):
        xconnects = nexus_l2vpn.get("nx-l2vpn-xconnect", [])
        vfis = nexus_l2vpn.get("nx-l2vpn-vfi", [])
        vlan_bindings = nexus_l2vpn.get("nx-vpls-vlan", [])
        bridge_bindings = nexus_l2vpn.get("nx-vpls-bridge-domain", [])
        efps = {
            (row["interface"], row["service-instance"])
            for row in nexus_l2vpn.get("nx-l2vpn-efp", [])
        }
        pws = {row["id"] for row in nexus_l2vpn.get("nx-l2vpn-pw", [])}
        vfi_names = {row["name"] for row in vfis}
        bound_vfis = {row["vfi"] for row in vlan_bindings + bridge_bindings}
        mpls = device.get("mpls", {})
        ref(
            "nx-l2vpn-mpls-feature-set",
            1,
            mpls.get("profile") == "nxos" and mpls.get("nxos-feature-set-enabled") is True,
        )
        if xconnects or pws or vfis or vlan_bindings or bridge_bindings:
            ref("nx-l2vpn-feature", 1, nexus_l2vpn.get("l2vpn-enabled") is True)
        if pws or vfis or any("inline-pw" in row for row in xconnects):
            ref(
                "nx-l2vpn-mpls-ldp",
                1,
                mpls.get("profile") == "nxos" and mpls.get("ldp-enabled") is True,
            )
        if (
            efps
            or bridge_bindings
            or vlan_bindings
            or any("service-instance" in row.get("attachment", {}) for row in xconnects)
        ):
            ref("nx-l2vpn-evc-feature", 1, "evc-command" in nexus_l2vpn)
        for index, row in enumerate(xconnects, 1):
            attachment = row.get("attachment")
            ref("nx-l2vpn-xconnect-attachment", index, attachment is not None)
            ref(
                "nx-l2vpn-xconnect-pseudowire",
                index,
                row.get("pw-id") in pws or "inline-pw" in row,
            )
            if attachment:
                interface = attachment["interface"]
                ref("nx-l2vpn-attachment-interface", index, interface.casefold() in cli_interfaces)
                if "." not in interface and "service-instance" in attachment:
                    key = (interface, attachment["service-instance"])
                    ref("nx-l2vpn-attachment-efp", index, key in efps)
        for index, row in enumerate(vfis, 1):
            ref("nx-vpls-vfi-access-binding", index, row["name"] in bound_vfis)
            for pw_id in row.get("pw-id", []):
                ref("nx-vpls-vfi-pseudowire", index, pw_id in pws)
        for index, row in enumerate(vlan_bindings, 1):
            ref("nx-vpls-vlan", index, row["vlan-id"] in vlan_ids)
            ref("nx-vpls-vlan-vfi", index, row["vfi"] in vfi_names)
        for index, row in enumerate(bridge_bindings, 1):
            ref("nx-vpls-bridge-vfi", index, row["vfi"] in vfi_names)
            ref("nx-vpls-bridge-reservation", index, "bridge-domain-range" in nexus_l2vpn)
            members = row.get("nx-vpls-bridge-member", [])
            ref("nx-vpls-bridge-attachment", index, bool(members))
            for member in members:
                key = (member["interface"], member["service-instance"])
                ref(
                    "nx-vpls-bridge-attachment-interface",
                    index,
                    member["interface"].casefold() in cli_interfaces,
                )
                ref("nx-vpls-bridge-attachment-efp", index, key in efps)
    xr_services = device.get("xr-services", {})
    pw_classes = {row["name"] for row in xr_services.get("xr-pw-class", [])}
    for index, row in enumerate(xr_services.get("ethernet-service", []), 1):
        ref("xr-l2vpn-attachment-interface", index, row["interface"] in interface_names)
        if "pw-class" in row:
            ref("xr-l2vpn-pw-class", index, row["pw-class"] in pw_classes)
    for index, row in enumerate(xr_services.get("vpls-access-pw", []), 1):
        if "pw-class" in row:
            ref("xr-vpls-access-pw-class", index, row["pw-class"] in pw_classes)
    for index, row in enumerate(xr_services.get("vpls-vfi", []), 1):
        for peer in row["vpls-pw"]:
            if "pw-class" in peer:
                ref("xr-vpls-vfi-pw-class", index, peer["pw-class"] in pw_classes)
    for index, gateway in enumerate(routing.get("xr-gateway", []), 1):
        ref("xr-gateway-interface", index, gateway["interface"].casefold() in cli_interfaces)
        for track in gateway.get("xr-track", []):
            ref(
                "xr-gateway-track-interface", index, track["interface"].casefold() in cli_interfaces
            )

    from . import xr_bundle

    if context := device.get("xr-bootz", {}).get("context"):
        ref("xr-bootz-vrf", 1, context["vrf"] in vrfs)
        ref("xr-bootz-interface", 1, context["interface"] in interface_names)
        for port in interfaces:
            if port["name"] == context["interface"]:
                ref("xr-bootz-interface-vrf", 1, port["config"].get("vrf") == context["vrf"])
    groups = device.get("xr-config-groups", {})
    definitions = groups.get("xr-group-definition", [])
    defined = {row["name"] for row in definitions}
    for index, name in enumerate(groups.get("apply-groups", []), 1):
        ref("xr-apply-group-definition", index, name in defined)
    targets = (port for row in definitions for port in row["xr-group-interface"])
    for index, port in enumerate(targets, 1):
        ref("xr-group-interface", index, port["name"] in interface_names)
    if "lacp" in system or any("lacp" in row["config"] for row in interfaces):
        bundles = {lacp.aggregate_id(port) for port in interface_names}
        members = lacp.dynamic_members(interfaces)
        need_feature = system.get("lacp", {}).get("profile") == "nxos"
        for index, entry in enumerate(interfaces, 1):
            cfg = entry["config"]
            if not (settings := cfg.get("lacp")):
                continue
            need_feature |= settings["profile"] == "nxos"
            number = lacp.aggregate_id(entry["name"])
            if number is None:
                group = cfg.get("channel-group")
                ref("lacp-member-channel-group", index, group is not None)
                if group:
                    ref("lacp-port-channel", index, group["id"] in bundles)
            else:
                ref("lacp-aggregate-members", index, members[number] > 0)
                if threshold := settings.get("min-links"):
                    ref("lacp-minimum-members", index, members[number] >= threshold)
        if need_feature:
            ref("nxos-lacp-feature", 1, "lacp" in system.get("nxos-feature", []))
    iccp = device.get("xr-iccp", {}).get("iccp-group", [])
    group_ids = {row["id"] for row in iccp}
    for index, row in enumerate(iccp, 1):
        ref("xr-iccp-member-neighbor", index, "member-neighbor" in row)
        for interface in row.get("backbone-interface", []):
            ref("xr-iccp-backbone-interface", index, interface in interface_names)

    # Keep sparse snippets representable. Closed-world checks can only count
    # locally declared membership, never partner selection or carrier state.
    xr_member_counts = Counter(
        f"Bundle-Ether{membership['id']}"
        for port in interfaces
        if (membership := port["config"].get("channel-group")) and xr_bundle.is_member(port["name"])
    )
    for index, entry in enumerate(interfaces, 1):
        name, cfg = entry["name"], entry["config"]
        if "min-links" in cfg:
            ref("sonic-portchannel-minimum-members", index, member_links[name] >= cfg["min-links"])
        bond = cfg.get("vyos-bonding", {})
        if "min-links" in bond:
            ref(
                "vyos-bond-minimum-members",
                index,
                len(bond.get("bond-member", ())) >= bond["min-links"],
            )
        xr_parent = cfg.get("iosxr-bundle", {})
        if "minimum-active-links" in xr_parent:
            ref(
                "xr-bundle-minimum-members",
                index,
                xr_member_counts[name] >= xr_parent["minimum-active-links"],
            )
        if group := cfg.get("channel-group"):
            if xr_bundle.is_member(name):
                ref("xr-bundle-parent", index, f"Bundle-Ether{group['id']}" in interface_names)
        if "mlacp-iccp-group" in cfg.get("iosxr-bundle", {}):
            ref("xr-mlacp-iccp-group", index, cfg["iosxr-bundle"]["mlacp-iccp-group"] in group_ids)
        if "iosxr-bundle-member" in cfg:
            ref("xr-bundle-lacp-membership", index, "channel-group" in cfg)
        if name.startswith("Bundle-Ether") and "." in name:
            ref("xr-bundle-subinterface-parent", index, name.split(".")[0] in interface_names)
    xr_interfaces = {row["name"]: row["config"] for row in interfaces}
    snooped = device.get("xr-snoop", {}).get("bridge-group", [])
    ports = (
        entry["interface"]
        for group in snooped
        for domain in group["bridge-domain"]
        for entry in domain["attachment-circuit"]
    )
    for index, name in enumerate(ports, 1):
        ref(
            "xr-snoop-ethernet-l2transport",
            index,
            xr_interfaces.get(name, {}).get("xr-l2transport") is True,
        )
    xr_domains = {
        (row["group"], row["name"])
        for row in xr_services.get("ethernet-service", [])
        if row["kind"] == "bridge"
    }
    xr_domains.update(
        (row["group"], row["bridge-domain"])
        for collection in ("vpls-access-pw", "vpls-vfi")
        for row in xr_services.get(collection, [])
    )
    for group in device.get("xr-storm", {}).get("bridge-group", []):
        xr_domains.update(
            (group["name"], row["name"])
            for row in group["bridge-domain"]
            if row.get("attachment-circuit")
        )
    for index, row in enumerate(xr_services.get("xr-bridge-settings", []), 1):
        if name := row.get("routed-interface"):
            ref("xr-irb-routed-interface", index, name in xr_interfaces)
            if name in xr_interfaces:
                ref("xr-irb-bvi-address", index, bool(xr_interfaces[name].get("address")))
            ref(
                "xr-irb-bridge-attachment",
                index,
                (row["group"], row["bridge-domain"]) in xr_domains,
            )
    xr = device.get("xr-evpn", {})
    evis = {item["id"] for item in xr.get("evi", [])}
    bound_evis = {
        (row["group"], row["bridge-domain"]): row["evi"]
        for row in xr.get("bridge-association", [])
        if "evi" in row
    }
    attached_evis = set(bound_evis.values())
    for index, row in enumerate(xr.get("evi", []), 1):
        if "etree-role" in row:
            ref("xr-etree-evi-bridge", index, row["id"] in attached_evis)
    for index, row in enumerate(xr_services.get("ethernet-service", []), 1):
        if "etree-role" in row:
            ref("xr-etree-attachment-evi", index, (row["group"], row["name"]) in bound_evis)
    for index, row in enumerate(xr.get("bridge-association", []), 1):
        if "etree-role" in row:
            ref(
                "xr-etree-bridge-attachment",
                index,
                (row["group"], row["bridge-domain"]) in xr_domains,
            )
        if "evi" in row:
            ref("evpn-bridge-evi", index, row["evi"] in evis)
    for index, row in enumerate(xr.get("ethernet-segment", []), 1):
        ref("evpn-segment-bundle", index, row["interface"] in interface_names)
    eos = device.get("eos-vxlan", {})
    for index, vtep in enumerate(eos.get("vxlan-interface", []), 1):
        ref("vxlan-source-interface", index, vtep["source-interface"] in interface_names)
        for pos, mapping in enumerate(vtep.get("vlan-map", []), 1):
            ref("vxlan-vlan", pos, mapping["vlan"] in vlans)
    for index, row in enumerate(eos.get("bgp-vlan", []), 1):
        ref("evpn-vlan", index, row["vlan"] in vlans)
        ref(
            "evpn-vlan-vni",
            index,
            any(
                item["vlan"] == row["vlan"]
                for vtep in eos.get("vxlan-interface", [])
                for item in vtep.get("vlan-map", [])
            ),
        )
    for index, vtep in enumerate(xr.get("nve-interface", []), 1):
        ref("xr-nve-source-interface", index, vtep["source-interface"].casefold() in cli_interfaces)
    nve = device.get("cisco-nve", {})
    by_vlan = {row["vlan"]: row["vni"] for row in nve.get("cisco-vlan-vni", [])}
    for index, svi in enumerate(nve.get("cisco-anycast-interface", []), 1):
        ref("anycast-gateway-mac", index, "anycast-gateway-mac" in nve)
        ref("anycast-gateway-vni", index, int(svi[4:]) in by_vlan)
    for index, vtep in enumerate(nve.get("nve-interface", []), 1):
        if vtep.get("host-reachability") == "bgp":
            ref("nve-bgp-evpn", index, "evpn" in bgp)
        if nve.get("profile") == "nxos":
            ref(
                "nve-vlan-mapping",
                index,
                all(member["vni"] in by_vlan.values() for member in vtep["member-vni"]),
            )
        ref("nve-source-interface", index, vtep["source-interface"].casefold() in cli_interfaces)
        if bgw := vtep.get("multisite-border-gateway-interface"):
            ref(
                "nve-multisite-loopback",
                index,
                bgw.casefold() in cli_interfaces
                and bgw.casefold() != vtep["source-interface"].casefold(),
            )
    vyos = device.get("vyos-vxlan", {})
    vxlan_devices = {vtep["name"] for vtep in vyos.get("vxlan", [])}
    for index, bridge in enumerate(vyos.get("bridge", []), 1):
        ref("vxlan-bridge-member", index, set(bridge["member"]) <= vxlan_devices)
    if "evpn" in vyos:
        ref("evpn-bgp-process", 1, bool(bgp.get("config", {}).get("local-as")))
    for index, vtep in enumerate(vyos.get("vxlan", []), 1):
        if source := vtep.get("source-interface"):
            ref("vxlan-source-interface", index, source in interface_names)
    for index, mapping in enumerate(
        device.get("overlays", {}).get("nvgre", {}).get("nvgre-map", []), 1
    ):
        ref("nvgre-vlan", index, mapping["vlan-id"] in vlans)
    local_addresses = (
        {
            str(ip_interface(prefix).ip)
            for row in interfaces
            if "vyos-ethernet-tunnel" not in row["config"]
            for prefix in row["config"].get("address", [])
        }
        if any("vyos-ethernet-tunnel" in row["config"] for row in interfaces)
        else set()
    )
    if any("iosxe-eogre" in row["config"] for row in interfaces):
        from .iosxe_eogre import source_findings, source_index

        eogre_index = source_index(row["config"] for row in interfaces)
    policies = {r["name"] for r in device.get("macsec", {}).get("policy", [])}
    policies.update(r["name"] for r in device.get("sonic-macsec-profile", []))
    for index, interface in enumerate(interfaces, start=1):
        config = interface["config"]
        if group := config.get("ethernet", {}).get("tracking-group"):
            ref(
                "eos-link-tracking-group",
                index,
                group in settings.get("ethernet", {}).get("tracking-group", []),
            )
        for gateway in config.get("gateway-group", []):
            if gateway.get("profile") == "eos":
                for track in gateway.get("priority-track", []) + gateway.get("shutdown-track", []):
                    ref("eos-gateway-track", index, track["object"] in object_names)
            elif gateway.get("profile") in {"ios", "iosxe", "iosxe_sdwan", "nxos"}:
                for track in gateway.get("priority-track", []) + gateway.get("shutdown-track", []):
                    ref("gateway-track", index, int(track["object"]) in tracks)
        if source := config.get("vyos-ethernet-tunnel", {}).get("source-address"):
            ref("gretap-local-source", index, source in local_addresses)
        if eogre := config.get("iosxe-eogre"):
            for issue in sorted(source_findings(eogre, eogre_index)):
                if issue in {"iosxe-eogre-source-missing", "iosxe-eogre-source-ambiguous"}:
                    ref(issue, index, False)
        if source := config.get("ip-tunnel", {}).get("source-interface"):
            ref("gre-source-interface", index, source in interface_names)
        if "managed-macsec" in config and "." in interface["name"]:
            ref(
                "managed-macsec-parent-interface",
                index,
                interface["name"].split(".")[0] in interface_names,
            )
        if "policy" in config.get("managed-macsec", {}):
            ref("managed-macsec-policy", index, config["managed-macsec"]["policy"] in policies)
        if "policy" in config.get("macsec", {}):
            ref("interface-macsec-policy", index, config["macsec"]["policy"] in policies)
        if "vyos-macsec" in config:
            ref(
                "macsec-source-interface",
                index,
                config["vyos-macsec"]["source-interface"] in interface_names,
            )
        if "vrf" in config:
            ref("interface-vrf", index, config["vrf"] in vrfs)
        if qinq := config.get("vyos-qinq"):
            for service in qinq.get("service-vlan", []):
                if "vrf" in service.get("outer", {}):
                    ref("vyos-qinq-outer-vrf", index, service["outer"]["vrf"] in vrfs)
                for child in service.get("customer-vlan", []):
                    if "vrf" in child.get("config", {}):
                        ref("vyos-qinq-customer-vrf", index, child["config"]["vrf"] in vrfs)
        for access_group in config.get("access-group", []):
            ref(
                "interface-acl",
                index,
                (access_group["platform"], access_group["family"], access_group["name"])
                in acl_definitions,
            )
        if "ospfv2" in config and "process" in config["ospfv2"]:
            process_ids = {row["id"] for row in routing.get("ospfv2-process", [])}
            ref("interface-ospfv2-process", index, config["ospfv2"]["process"] in process_ids)
        if "ospfv3" in config and (pid := referenced_process(config["ospfv3"])):
            ref("interface-ospfv3-process", index, pid in v3_ids)
        if "ipsec-esp" in config.get("ospfv3", {}):
            ref("nxos-esp-imp-feature", index, "imp" in nxos_features)
            ref("nxos-esp-ospfv3-feature", index, "ospfv3" in nxos_features)
            ref("nxos-esp-ospfv3-attachment", index, "process" in config["ospfv3"])

    tracked_route_vrfs = {}
    endpoint_trackers = {
        tracker["name"]
        for tracker in device.get("sd-wan", {}).get("endpoint-tracker", [])
        if tracker.get("tracked") is True
    }
    for index, row in enumerate(routing.get("vrf-static-route", []), start=1):
        ref("static-route-vrf", index, row["vrf"] in vrfs)
        if "exit-interface" in row:
            ref("vrf-static-route-exit-interface", index, row["exit-interface"] in interface_names)
        if "track" in row:
            ref("vrf-static-route-track", index, row["track"] in tracks)
        if row.get("profile") == "iosxe_sdwan" and row.get("tracker"):
            tracker = row["tracker"]
            ref("static-route-endpoint-tracker", index, tracker in endpoint_trackers)
            prior_vrf = tracked_route_vrfs.setdefault(tracker, row["vrf"])
            if prior_vrf != row["vrf"]:
                issues.add(ReferenceIssue("static-route-tracker-cross-vrf", index))

    http_api = device.get("trust-profiles", {}).get("http-commands", {})
    for index, row in enumerate(http_api.get("vrf", []), 1):
        ref("eos-http-api-vrf", index, row["name"] in vrfs | {"default"})
        for family in ("ipv4", "ipv6"):
            if name := row.get(family + "-access-list"):
                ref(
                    "eos-http-api-" + family + "-acl",
                    index,
                    ("eos", family, name) in acl_definitions,
                )
    if "nxapi" in device.get("trust-profiles", {}):
        ref("nxapi-feature", 1, "nxapi" in nxos_features)
    for index, _ in enumerate(device.get("trust-profiles", {}).get("remote-syslog", []), 1):
        ref("syslog-external-ca-certificate", index, False)
    pools = device.get("dhcp-scopes", {})
    if pools.get("profile") == "vyos":
        local = {}
        for link in interfaces:
            cfg = link["config"]
            if (
                cfg.get("enabled") is False
                or cfg.get("vrf")
                or link["name"].startswith(("lo", "dum"))
            ):
                continue
            for address in cfg.get("address", []):
                if ":" not in address:
                    owner = IPv4Interface(address)
                    local.setdefault(str(owner.network), set()).add(owner.ip)
        subnets = (subnet for group in pools["shared-network"] for subnet in group["subnet"])
        for index, subnet in enumerate(subnets, 1):
            addresses = local.get(subnet["prefix"], set())
            ref("dhcp-serving-interface", index, bool(addresses))
            reserved = {IPv4Address(host["address"]) for host in subnet.get("host", [])}
            excluded = {IPv4Address(ip) for ip in subnet.get("exclude", [])}
            conflict = any(
                IPv4Address(pool["start"]) <= address <= IPv4Address(pool["stop"])
                for pool in subnet.get("range", [])
                for address in addresses - excluded
            )
            ref(
                "dhcp-interface-address-conflict",
                index,
                not conflict and addresses.isdisjoint(reserved),
            )
    server_data = device.get("sonic-dhcp", {})
    servers = {row["name"] for row in server_data.get("vlan-server", [])}
    options = {row["name"] for row in server_data.get("custom-option", [])}
    ranges = {row["name"] for row in server_data.get("range", [])}
    matches = {row["name"] for row in server_data.get("match-condition", [])}
    for index, row in enumerate(server_data.get("vlan-server", []), 1):
        ref("dhcp-server-vlan", index, int(row["name"][4:]) in vlans)
        ref("dhcp-server-option", index, set(row.get("customized-options", [])) <= options)
    if server_data.get("match-condition"):
        circuit_ids = Counter(
            row["config"].get("alias", row["name"])
            if row["name"].startswith("Ethernet")
            else row["name"]
            for row in interfaces
            if row["name"].startswith(("Ethernet", "PortChannel")) and "." not in row["name"]
        )
        for index, row in enumerate(server_data["match-condition"], 1):
            if row["type"] == "circuit_id":
                ref("dhcp-binding-circuit-id", index, circuit_ids[row["value"]] == 1)
    for binding in ("port-binding", "match-binding"):
        for index, row in enumerate(server_data.get(binding, []), 1):
            ref("dhcp-binding-server", index, row["name"] in servers)
            ref("dhcp-binding-range", index, set(row.get("ranges", [])) <= ranges)
            ref("dhcp-binding-condition", index, set(row.get("matches", [])) <= matches)
            if "port" in row:
                ref("dhcp-binding-port", index, row["port"] in interface_names)
    protection = device.get("l2-protection", {})
    for index, binding in enumerate(protection.get("source-binding", []), start=1):
        ref("static-source-binding-vlan", index, binding["vlan"] in vlans)
        ref("static-source-binding-port", index, binding["interface"] in interface_names)
    for index, vlan in enumerate(protection.get("guard-excluded-vlan", []), start=1):
        ref("source-guard-excluded-vlan", index, vlan in vlans)
    for index, vlan in enumerate(protection.get("dai-vlan", []), start=1):
        if vlan not in protection.get("dhcp-vlan", []):
            ref("static-inspection-vlan", index, vlan in vlans)
    for index, vlan in enumerate(protection.get("dhcp-vlan", []), start=1):
        ref("snooping-vlan", index, vlan in vlans)
    dhcpv6 = device.get("dhcpv6", {})
    if "nxos-source-interface" in dhcpv6 or any(
        "source-interface" in row for row in dhcpv6.get("relay", [])
    ):
        # A global default can be inspected separately from a working relay.
        # Preserve missing prerequisites as findings rather than enabling DHCP.
        ref("dhcpv6-source-feature", 1, "dhcp" in nxos_features)
        nx_sources = {name.lower() for name in interface_names}
        if "nxos-source-interface" in dhcpv6:
            ref(
                "dhcpv6-global-source-interface",
                1,
                dhcpv6["nxos-source-interface"].lower() in nx_sources,
            )
    for index, row in enumerate(dhcpv6.get("relay", []), start=1):
        if "source-interface" in row:
            ref("dhcpv6-source-interface", index, row["source-interface"].lower() in nx_sources)
        if row["profile"] not in {"sonic", "vyos"}:
            ref("dhcpv6-relay-interface", index, row["interface"] in interface_names)
        if row["profile"] == "vyos":
            for interface in row.get("listen-interface", []):
                ref("dhcpv6-listen-interface", index, interface in interface_names)
        if "server-vrf" in row:
            ref("dhcpv6-server-vrf", index, row["server-vrf"] in vrfs)
        if "outgoing-interface" in row:
            ref("dhcpv6-outgoing-interface", index, row["outgoing-interface"] in interface_names)
        for item in row.get("upstream", []):
            ref("dhcpv6-upstream-interface", index, item["interface"] in interface_names)
    for index, pool in enumerate(device.get("dhcpv6", {}).get("server-pool", []), start=1):
        for interface in pool.get("interfaces", []):
            ref("dhcpv6-server-pool-interface", index, interface in interface_names)

    relay = device.get("dhcp-relay", {}).get("relay", [])
    for index, row in enumerate(relay, start=1):
        for helper in row.get("helpers", []):
            ref(
                "dhcp-relay-vrf",
                index,
                helper["server-vrf"] == "default" or helper["server-vrf"] in vrfs,
            )
        if row.get("interface") != "service":
            ref("dhcp-relay-interface", index, row.get("interface") in interface_names)
        for field, code in (
            ("interface-vrf", "dhcp-relay-vrf"),
            ("server-vrf", "dhcp-relay-vrf"),
        ):
            if field in row:
                ref(code, index, row[field] in vrfs)
        for field, code in (
            ("source-interface", "dhcp-relay-source-interface"),
            ("listen-interface", "dhcp-relay-listen-interface"),
            ("upstream-interface", "dhcp-relay-upstream-interface"),
        ):
            values = (
                row.get(field, [])
                if isinstance(row.get(field), list)
                else [row[field]]
                if field in row
                else []
            )
            for value in values:
                ref(code, index, value in interface_names)

    for index, row in enumerate(
        device.get("system", {}).get("config", {}).get("scoped-resolver", []), start=1
    ):
        ref("resolver-vrf", index, row["vrf"] in vrfs)
    resolver_cfg = device.get("system", {}).get("config", {})
    for index, row in enumerate(resolver_cfg.get("ios-vrf-search", []), 1):
        ref("ios-dns-search-vrf", index, row["vrf"] in vrfs)
    for index, row in enumerate(device.get("dns", {}).get("lookup-source", []), 1):
        ref("eos-dns-source-interface", index, row["interface"] in interface_names)
        ref("eos-dns-source-vrf", index, row["vrf"] in vrfs | {"default"})
        if row["interface"] in interface_names:
            owner = next(
                i["config"].get("vrf", "default")
                for i in interfaces
                if i["name"] == row["interface"]
            )
            ref("eos-dns-source-vrf-membership", index, owner == row["vrf"])
    clients = [resolver_cfg] + [
        r["config"]["nxos-dns"] for r in instances if "nxos-dns" in r["config"]
    ]
    resolver_vrfs = vrfs | {"default", "management"}
    fallback = []
    sources = []
    for client in clients:
        fallback.extend(r["vrf"] for r in client.get("nxos-name-server", []))
        if "nxos-domain-vrf" in client:
            fallback.append(client["nxos-domain-vrf"])
        fallback.extend(r["vrf"] for r in client.get("nxos-search-vrf", []))
        sources.extend(r["source-interface"] for r in client.get("nxos-dns-source", []))
    for index, name in enumerate(fallback, 1):
        ref("nxos-dns-fallback-vrf", index, name in resolver_vrfs)
    for index, name in enumerate(sources, 1):
        ref("nxos-dns-source-interface", index, name in interface_names)
    for index, row in enumerate(resolver_cfg.get("log-server", []), 1):
        if "severity" in row and "vrf" in row:
            ref("nxos-log-server-vrf", index, row["vrf"] in vrfs | {"default", "management"})

    console = device.get("console", {})
    for index, row in enumerate(console.get("line", []), start=1):
        if "access-class" in row:
            ref(
                "console-access-class",
                index,
                (console["profile"], "ipv4", row["access-class"]) in acl_definitions,
            )

        for family in ("ipv4", "ipv6"):
            if name := row.get("ssh-" + family + "-access-list"):
                ref("eos-ssh-" + family + "-acl", index, ("eos", family, name) in acl_definitions)

    if mc := device.get("multi-chassis"):
        if "vrf" in mc.get("heartbeat", {}):
            ref("mlag-heartbeat-vrf", 1, mc["heartbeat"]["vrf"] in vrfs)
        if mc["profile"] == "nxos":
            ref("vpc-feature", 1, "vpc" in nxos_features)
            if ka := mc.get("keepalive"):
                ref("vpc-keepalive-vrf", 1, ka["vrf"] == "management" or ka["vrf"] in vrfs)
        for key in ("peer-link", "local-interface"):
            if key in mc:
                ref("multichassis-" + key, 1, mc[key] in interface_names)
        for index, link in enumerate(mc.get("mc-member", []), 1):
            ref("multichassis-member", index, link["interface"] in interface_names)
    rip = device.get("rip", {})
    for index, process in enumerate(rip.get("rip-process", []), start=1):
        if rip.get("profile") == "nxos":
            ref("rip-nxos-feature", index, "rip" in nxos_features)
        if process["vrf"] != "default":
            ref("rip-vrf", index, process["vrf"] in vrfs)
        for vpn in process.get("service-vpn", []):
            ref("ripng-service-vpn", index, str(vpn) in vrfs)
        if "route-map" in process.get("default-originate", {}):
            ref(
                "rip-default-route-map",
                index,
                process["default-originate"]["route-map"] in route_maps,
            )
        for scope in [process, *process.get("rip-interface", [])]:
            for direction in ("in", "out"):
                if target := scope.get("route-policy-" + direction):
                    ref("rip-route-policy-" + direction, index, target in route_policies)
                if target := scope.get("distribute-route-map-" + direction):
                    ref("rip-route-map-" + direction, index, target in route_maps)
            for key in ("offset-in", "offset-out"):
                if key in scope and (acl := scope[key]["access-list"]) != "0":
                    definition = acl_rows.get((rip["profile"], "ipv4", acl))
                    ref(
                        "rip-offset-standard-acl",
                        index,
                        definition is not None and definition["type"] == "standard",
                    )
        for direction in ("in", "out"):
            if policy_name := process.get("distribute-list-" + direction):
                ref("rip-prefix-list", index, ("ipv4", policy_name) in prefix_lists)
        for interface in process.get("rip-interface", []):
            if "authentication-key-chain" in interface:
                # Key provisioning and key material are outside the candidate.
                ref("rip-external-key-chain", index, False)
            ref("rip-interface", index, interface["name"] in interface_names)
            for direction in ("in", "out"):
                if binding := interface.get("route-filter-" + direction):
                    kind, name = next(iter(binding.items()))
                    if kind == "prefix-list":
                        ref(
                            "rip-route-filter-prefix-list",
                            index,
                            (process["family"], name) in prefix_lists,
                        )
                    else:
                        ref("rip-route-filter-route-map", index, name in route_maps)
                field = "distribute-list-" + direction
                if field in interface:
                    ref("rip-prefix-list", index, ("ipv4", interface[field]) in prefix_lists)
        for interface in process.get("rip-passive-interface", []):
            if interface["name"] != "default":
                ref("rip-interface", index, interface["name"] in interface_names)
        for key in ("redistribute-static-map", "redistribute-direct-map"):
            if key in process:
                ref("rip-route-map", index, process[key] in route_maps)

    multicast = device.get("multicast", {})
    multicast_profile = multicast.get("profile")
    managed_vpns = device.get("sd-wan", {}).get("multicast-vpn", [])
    service_routing = set()
    service_pim = set()
    if multicast_profile == "iosxe_sdwan":
        service_routing = {
            row["vrf"]
            for row in multicast.get("multicast-instance", [])
            if row.get("routing") == "distributed"
        }
        interface_vrfs = {row["name"]: row["config"].get("vrf") for row in interfaces}
        for index, instance in enumerate(multicast.get("multicast-instance", []), 1):
            for link in instance.get("multicast-link", []):
                vrf = interface_vrfs.get(link["interface"])
                ref("sdwan-multicast-interface-vrf", index, is_service_vpn(vrf) and vrf in vrfs)
                ref("sdwan-multicast-interface-routing", index, vrf in service_routing)
                if link.get("pim-mode") == "sparse-mode" and is_service_vpn(vrf):
                    service_pim.add(vrf)
    for index, row in enumerate(managed_vpns, 1):
        vrf = row["vrf"]
        ref("sdwan-multicast-vrf", index, vrf in vrfs)
        ref("sdwan-multicast-routing", index, vrf in service_routing)
        if row.get("msdp-interworking"):
            ref("sdwan-msdp-spt-only", index, row.get("spt-only") is True)
            ref("sdwan-msdp-service-pim", index, vrf in service_pim)
    for index, instance in enumerate(multicast.get("multicast-instance", []), start=1):
        if multicast_profile == "nxos" and (
            "routing" in instance
            or instance.get("static-rp")
            or "candidate-rp" in instance
            or instance.get("multicast-link")
        ):
            ref("multicast-nxos-feature", index, "pim" in nxos_features)
        if instance["vrf"] != "default":
            ref("multicast-vrf", index, instance["vrf"] in vrfs)
        for link in instance.get("multicast-link", []):
            ref("multicast-interface", index, link["interface"] in interface_names)
        for key in ("mdt-source",):
            if key in instance:
                ref("multicast-interface", index, instance[key] in interface_names)
        if "ssm-list" in instance:
            acl = acl_rows.get((multicast_profile, "ipv4", instance["ssm-list"]))
            expected_acl_type = "extended" if multicast_profile == "iosxr" else "standard"
            ref(
                "multicast-group-acl",
                index,
                acl is not None and acl["type"] == expected_acl_type,
            )
        rp_rows = list(instance.get("static-rp", []))
        if "candidate-rp" in instance:
            rp_rows.append(instance["candidate-rp"])
        for rp in rp_rows:
            if "group-list" in rp:
                acl = acl_rows.get((multicast_profile, "ipv4", rp["group-list"]))
                expected_acl_type = "extended" if multicast_profile == "iosxr" else "standard"
                ref(
                    "multicast-group-acl",
                    index,
                    acl is not None and acl["type"] == expected_acl_type,
                )
    msdp = multicast.get("msdp", {})
    if multicast_profile == "nxos" and msdp:
        ref("msdp-nxos-feature", 1, "msdp" in nxos_features)
    if "originator-id" in msdp:
        ref("multicast-interface", 1, msdp["originator-id"] in interface_names)
    for index, peer in enumerate(msdp.get("msdp-peer", []), start=1):
        if "connect-source" in peer:
            ref("multicast-interface", index, peer["connect-source"] in interface_names)
    for index, route in enumerate(multicast.get("multicast-route", []), start=1):
        if route["via"] == "interface":
            ref("multicast-interface", index, route["next-hop"] in interface_names)
    for index, binding in enumerate(multicast.get("snooping-binding", []), start=1):
        profile_names = {row["name"] for row in multicast.get("snooping-profile", [])}
        ref(
            "snooping-profile",
            index,
            binding["snooping-profile-name"] in profile_names,
        )
    for index, row in enumerate(multicast.get("snooping-bridge", []), start=1):
        for name in row.get("member-interface", []):
            ref("snooping-bridge-interface", index, name in interface_names)
    for index, row in enumerate(multicast.get("proxy-interface", []), start=1):
        ref("multicast-interface", index, row["interface"] in interface_names)
    for index, row in enumerate(multicast.get("snooping-vlan", []), start=1):
        ref("snooping-vlan", index, row["vlan-id"] in vlans)

    qos = device.get("qos", {})
    qos_profile = qos.get("profile")
    qos_classes = {row["name"]: row for row in qos.get("qos-class-map", [])}
    qos_policies = {row["name"]: row for row in qos.get("qos-policy-map", [])}
    services = device.get("ethernet-services", {})
    evcs = set(services.get("evc", []))
    for index, service in enumerate(services.get("service-instance", []), start=1):
        if "evc-name" in service:
            ref("ethernet-service-evc", index, service["evc-name"] in evcs)
        for direction in ("input", "output"):
            if policy_name := service.get("policy-" + direction):
                policy = qos_policies.get(policy_name)
                ref(
                    "ethernet-service-policy-" + direction,
                    index,
                    qos_profile == "iosxe"
                    and policy is not None
                    and policy["policy-type"] == "class-based",
                )
    match_position = 0
    for class_map in qos.get("qos-class-map", []):
        for match in class_map.get("qos-match", []):
            match_position += 1
            if match["kind"] != "access-group":
                continue
            acl = acl_rows.get((qos_profile, "ipv4", match["value"]))
            exists = acl is not None
            if exists and "named" in match:
                exists = bool(match["named"]) == (not bool(acl.get("numbered")))
            ref("qos-class-acl", match_position, exists)
    class_position = 0
    for policy_map in qos.get("qos-policy-map", []):
        for policy_class in policy_map.get("qos-policy-class", []):
            class_position += 1
            if policy_class["name"] == "class-default":
                continue
            class_map = qos_classes.get(policy_class["name"])
            exists = class_map is not None
            if exists and qos_profile == "nxos":
                exists = class_map["map-type"] == policy_class.get("class-type")
            ref("qos-policy-class-map", class_position, exists)
    for index, binding in enumerate(qos.get("qos-service-policy-binding", []), start=1):
        policy = qos_policies.get(binding["policy-name"])
        ref("qos-service-policy", index, policy is not None)
        if policy is not None and "policy-type" in binding:
            ref(
                "qos-service-policy-type",
                index,
                policy["policy-type"] == binding["policy-type"],
            )
        if binding["target-kind"] in {"interface", "interface-control-plane"}:
            ref("qos-interface", index, binding["target"] in interface_names)
    for index, setting in enumerate(qos.get("qos-interface-setting", []), start=1):
        ref("qos-interface", index, setting["interface"] in interface_names)

    return tuple(sorted(issues))


def require_resolved(
    candidate: dict[str, Any], *, implicit_vrfs: tuple[str, ...] = ()
) -> dict[str, Any]:
    """Return a normally validated candidate or raise a value-free reference error."""
    issues = check_references(candidate, implicit_vrfs=implicit_vrfs)
    if issues:
        codes = ", ".join(sorted({issue.code for issue in issues}))
        raise ConfigError(f"Unresolved local references: {codes}") from None
    return validate_model(candidate)
