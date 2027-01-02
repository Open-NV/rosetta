"""Produce an auditable gap list without inferring support from unrelated cases."""

from __future__ import annotations

import csv
import io
import json
from collections import Counter, defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
# Artifacts outside device-native parsing retain their separate evidence scope.
HOST_EXAMPLES = {
    ("sonic", "RADIUS"): ("radius-nss",),
    ("sonic", "Global IPv4 routing"): ("forwarding",),
    ("sonic", "Global IPv6 unicast routing"): ("forwarding-v6",),
    ("sonic", "ICMP and path discovery"): ("redirects",),
    ("sonic", "Zero-touch provisioning"): ("ztp-service",),
    ("iosxr", "Zero-touch provisioning"): ("ztp-ini",),
    ("eos", "Zero-touch provisioning"): (
        "usb-ztp",
        "usb-ztp-enrollment",
        "usb-ztp-dhcp",
        "flash-ztp-disabled",
        "flash-ztp-false",
    ),
    ("vyos", "Zero-touch provisioning"): (
        "cloud-init-user-data",
        "cloud-init-dual-stack",
        "cloud-init-ntp-replacement",
    ),
}
# Manager previews, distribution-specific CLI and standalone FRR files are
# discoverable alongside each plan, without contributing native support.
MANAGER_EXAMPLES = {
    "Configuration groups": tuple(
        f"fixtures/manager/{name}.json"
        for name in (
            "initial-configuration",
            "formatting-only",
            "empty-proposal",
            "deployment-diagnostic",
            "unsupported-feature",
            "unsupported-parcel",
            "unmodeled-existing",
            "unmodeled-proposal",
        )
    ),
    "Device identity and location": ("fixtures/manager/site-change.json",),
    "Service VPNs": ("fixtures/manager/service-vpn.json", "fixtures/manager/omitted-vpn.json"),
    "RIP and RIPng": (
        "fixtures/manager/rip-service-network.json",
        "fixtures/manager/rip-passive.json",
        "fixtures/manager/ripng-partner.json",
        "fixtures/manager/ripng-vpn-scope.json",
        "fixtures/manager/ripng-offset.json",
        "fixtures/manager/ripng-invalid-instance.json",
        "fixtures/manager/ripng-invalid-existing.json",
        "fixtures/manager/ripng-missing-mode.json",
    ),
    "Global IPv6 unicast routing": (
        "fixtures/manager/ipv6-forwarding-disable.json",
        "fixtures/manager/ipv6-forwarding-omitted.json",
    ),
    "ICMP and path discovery": (
        "fixtures/manager/icmp-redirect-disable.json",
        "fixtures/manager/icmp-redirect-omitted.json",
    ),
    "Templates": (
        "fixtures/manager/bgp-named-limit.json",
        "fixtures/manager/bgp-named-limit-outside-af.json",
    ),
    "Reverse path validation": (
        "fixtures/manager/urpf-cli-addon.json",
        "fixtures/manager/urpf-cli-omitted.json",
    ),
    "Localized policy": ("fixtures/manager/local-acl.json",),
    "OMP": ("fixtures/manager/omp-added.json",),
    "Transport VPN": ("fixtures/manager/transport-change.json",),
    "SPAN and ERSPAN": tuple(
        f"fixtures/manager-cybervision/{name}.json"
        for name in (
            "routed",
            "routed-bindings",
            "vlan",
            "example-shape",
            "dual-source",
            "context-ir1101",
            "context-ir8340",
            "context-ir1835",
        )
    ),
}
CONTROLLER_EXAMPLES = {
    "Application-aware routing": (
        "aar",
        "variants/applications",
        "scenarios/aar-voice-data",
        "scenarios/aar-path-preference",
        "scenarios/aar-dns-direction",
        "scenarios/aar-tags",
    ),
    "Central data policy": (
        "tags",
        "sig",
        "regional-sig",
        "variants/services",
        "variants/joint",
        "scenarios/central-data-voice-sig",
        "scenarios/central-sig-fallback",
        "scenarios/central-nat-transport",
        "scenarios/central-tags",
    ),
    "Cloud and security integration": (
        "sig",
        "regional-sig",
        "scenarios/central-data-voice-sig",
        "scenarios/central-sig-fallback",
    ),
    "Central control policy": ("omp", "variants/joint"),
}
FRR_EXAMPLES = {
    "IGP fast reroute": (
        "fixtures/supplements/sonic-frr-isis-lfa.json",
        "lab/sonic/split/lfa/red.cfg",
        "lab/sonic/split/lfa/blue.cfg",
        "lab/sonic/split/lfa/green.cfg",
    ),
    "EIGRP": (
        "fixtures/supplements/sonic-frr-eigrp.json",
        "lab/sonic/split/eigrp/red-frr.cfg",
        "lab/sonic/split/eigrp/blue-frr.cfg",
    ),
    "FlowSpec": ("lab/sonic/split/bgp/flowspec.cfg",),
    "Link state": ("lab/sonic/split/bgp/link-state.cfg", "lab/sonic/split/bgp/fabric.cfg"),
    "RPKI": ("lab/sonic/split/bgp/rpki.cfg",),
    "SR-MPLS": ("lab/sonic/segment/cases.json",),
    "RIP and RIPng": (
        "lab/sonic/rip/cases.json",
        "lab/sonic/rip/dual-stack-partner.cfg",
        "lab/sonic/rip/partner/partner-a.cfg",
        "lab/sonic/rip/partner/partner-b.cfg",
        "lab/sonic/rip/partner/partner-cross-a.cfg",
        "lab/sonic/rip/partner/partner-cross-b.cfg",
        "lab/sonic/rip/partner/partner-passive4.cfg",
        "lab/sonic/rip/partner/partner-passive6.cfg",
        "lab/sonic/rip/partner/partner-passive-both.cfg",
        "lab/sonic/rip/guard/ipv4.cfg",
        "lab/sonic/rip/guard/ipv6.cfg",
        "lab/sonic/rip/guard/both.cfg",
        "lab/sonic/rip/guard/range.cfg",
        "docs/examples/extranet-sonic/frr.conf",
        "docs/examples/extranet-sonic/frr-tagged.conf",
    ),
    "Policy-based routing": ("lab/sonic/split/cases.json", "lab/sonic/split/pbr/policy.cfg"),
    **{
        feature: (
            "lab/sonic/split/cases.json",
            "lab/sonic/split/interior/cases.json",
            f"lab/sonic/split/interior/{proto}-red.cfg",
            f"lab/sonic/split/interior/{proto}-blue.cfg",
        )
        for feature, proto in (("OSPFv3", "ospf6"), ("IS-IS", "isis"))
    },
}

# Native-only examples with a separate workflow or a deliberate rejection.
# Selection comes from the current classified rows below, so removed rows
# disappear and newly classified rows receive a cautious generic explanation.
NATIVE_ONLY_NOTES = {
    ("ios", "Packet capture"): (
        "Separate workflow",
        "Rosetta reads the capture setup. The target router still needs to run it.",
        "../docs/cisco-ethernet-capture.md",
    ),
    ("ios", "OTV"): (
        "Negative example",
        "The IOSv lab image excludes OTV. The IOS XE examples apply to a different system.",
        "hardware.md#ios-lab-iosv-otv-unsupported-command",
    ),
    ("iosxe", "Packet capture"): (
        "Separate workflow",
        "The 8000V counted nine matches and excluded twelve controls. One extra parameter remains unidentified.",
        "../docs/capture-plan.md",
    ),
    ("iosxe_sdwan", "Configuration transactions"): (
        "Separate workflow",
        "Rosetta tracks pending and committed changes. Manager and device results still need comparison.",
        "../tests/opennv/test_sdwan_session.py",
    ),
    ("iosxe_sdwan", "Packet capture"): (
        "Separate workflow",
        "Rosetta checks inline filters, service ports, ACLs and class maps. An onboarded router still needs to run them.",
        "../tests/opennv/test_capture_plan.py",
    ),
    ("iosxe_sdwan", "Reverse path validation"): (
        "Negative example",
        "This example reproduces a reported issue. We need an approved command and proof the edge keeps it.",
        "../docs/managed-urpf.md",
    ),
    ("iosxe_sdwan", "Central data policy"): (
        "Separate workflow",
        "Rosetta checks the Controller policy separately. We still need to verify its effect on the edge.",
        "../docs/controller-policy.md",
    ),
    ("nxos", "Configuration transactions"): (
        "Separate workflow",
        "Rosetta reads a checkpoint command and rejects the invalid name. Actual rollback remains unverified.",
        "../docs/change-marker.md#nx-os-checkpoint-creation",
    ),
    ("iosxr", "Configuration transactions"): (
        "Separate workflow",
        "Rosetta tracks an explicit commit. The router still needs to confirm what changed.",
        "../tests/opennv/test_session.py",
    ),
    ("eos", "Configuration transactions"): (
        "Separate workflow",
        "Virtual EOS showed how a stale session can erase another edit. We also tested timed rollback and confirmation.",
        "../docs/eos-session.md",
    ),
}


def native_only_section(rows):
    """Show what each native-only pair covers without crediting persistent settings."""
    examples = sorted(
        (r["platform"], r["feature"])
        for r in rows
        if r["primary_case"] == "native example" and r.get("lab_plan") not in {"N", "-"}
    )
    if not examples:
        return []
    lines = [
        "## Examples outside normal device configuration",
        "",
        "The Native only column includes commands that have their own checks and examples that "
        "record a limitation. Follow a feature link for the evidence.",
        "",
        "| Platform | Feature | Kind | What we know |",
        "|---|---|---|---|",
    ]
    for platform, feature in examples:
        kind, note, path = NATIVE_ONLY_NOTES.get(
            (platform, feature),
            (
                "Separate review",
                "Review the saved example before claiming support.",
                "case-review.csv",
            ),
        )
        lines.append(f"| {platform} | [{feature}]({path}) | {kind} | {note} |")
    return [*lines, ""]


def distribution_cases():
    """Load separate vendor SONiC CLI examples without promoting their evidence."""
    result = []
    identifiers = set()
    for path in sorted((BASE / "fixtures/distribution").glob("sonic-*.json")):
        # The filename can include a feature suffix for a second vendor profile.
        # Require the complete filename prefix for case IDs in either layout.
        vendor = path.stem.removeprefix("sonic-").partition("-")[0]
        cases = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(cases, list):
            raise ValueError(f"Invalid distribution fixture: {path.name}")
        for item in cases:
            required = ("id", "feature", "source", "scope", "verification", "assumption", "native")
            if not isinstance(item, dict) or any(
                not isinstance(item.get(field), str) or not item[field].strip()
                for field in required
            ):
                raise ValueError(f"Incomplete distribution case in {path.name}")
            if "vendor" in item or not vendor or not item["id"].startswith(path.stem + "-"):
                raise ValueError(f"Incorrect distribution identity in {path.name}")
            if item["id"] in identifiers:
                raise ValueError(f"Duplicate distribution case ID: {item['id']}")
            if not item["source"].startswith(("https://", "http://")):
                raise ValueError(f"Invalid distribution source for {item['id']}")
            identifiers.add(item["id"])
            result.append({**item, "vendor": vendor, "fixture": path.name})
    return result


PLANS = {
    "C": "Validate controller preview, attachment, readback and rollback",
    "H": "Check SKU, license and physical behavior",
    "P": "Test supported portions and identify remaining lab dependencies",
    "T": "Repeat the specific vendor test on the target release",
    "V": "Run isolated image checks on the target release",
    "X": "Use a different supported image or physical target",
    "?": "Resolve platform and release applicability",
    "N": "Recheck the documented platform limitation when releases change",
    "-": "Revisit only if the deployment uses this role",
}

# Separate procedures, proposal rejection cases and cross-feature examples.
# Files in this index never provide primary configuration or image credit.
SUPPLEMENT_FILES = {
    **{
        (profile, "FHRP VRRP"): (f"fixtures/portable/vrrp-v2/{profile}.{extension}",)
        for profile, extension in {
            "ios": "cfg",
            "iosxe": "cfg",
            "iosxe_sdwan": "cfg",
            "iosxr": "cfg",
            "nxos": "cfg",
            "eos": "cfg",
            "sonic": "json",
            "vyos": "set",
        }.items()
    },
    **{
        (profile, "DHCP relay"): ("fixtures/supplements/dhcp-address-selection.json",)
        for profile in ("ios", "iosxe", "iosxe_sdwan", "nxos", "eos")
    },
    ("nxos", "DHCPv6"): ("fixtures/supplements/dhcp-address-selection.json",),
    ("vyos", "Packet capture"): (
        "fixtures/supplements/vyos-monitor-traffic.json",
        "fixtures/supplements/vyos-monitor-ethernet.json",
    ),
    ("eos", "CDP"): ("fixtures/supplements/eos-vmtracer.json",),
    ("iosxe", "GRE and IP tunnels"): ("fixtures/supplements/iosxe-eogre.json",),
    ("iosxe", "SPAN and ERSPAN"): ("fixtures/supplements/iosxe-smx-span.json",),
    ("iosxe_sdwan", "Boot and upgrade"): ("fixtures/supplements/iosxe-sdwan-upgrade.json",),
    ("iosxe_sdwan", "DHCP snooping"): ("fixtures/supplements/iosxe-sdwan-cnim-snooping.json",),
    ("iosxe_sdwan", "Storm control"): ("fixtures/supplements/iosxe-sdwan-cnim-storm.json",),
    ("iosxe_sdwan", "Snooping"): ("fixtures/supplements/iosxe-sdwan-cnim-igmp.json",),
    ("ios", "Packet capture"): (
        "fixtures/operational/cisco-ethernet-capture-ios.txt",
        "fixtures/operational/cisco-ethernet-capture-ios.json",
    ),
    ("iosxe", "Packet capture"): (
        "fixtures/operational/cisco-ethernet-capture.txt",
        "fixtures/operational/cisco-ethernet-capture.json",
    ),
    ("sonic", "QinQ and EVC"): ("fixtures/proposals/sonic/vlan-stacking/cases.json",),
    **{
        ("vyos", feature): ("fixtures/supplements/vyos-ethernet-protection.json",)
        for feature in (
            "Bridging and FDB",
            "Port security",
            "Storm control",
            "DHCP snooping",
            "ARP inspection and IP source guard",
            "VyOS VPP",
            "MAC ACLs",
            "Firewall",
        )
    },
}

LAB_OBJECTIVES = {
    ("ios", "VXLAN"): (
        "On supported Catalyst 6500 hardware verify campus licensing, LISP registrations, "
        "resolution per instance, SGT policy and bidirectional VXLAN traffic. "
        "Check IPv6 endpoint prefixes over the IPv4 underlay separately."
    ),
    ("ios", "Cisco REP"): (
        "Compare trunk membership, administrative VLANs, link timers and both elected edges on a "
        "supported Catalyst ring. Verify blocked VLANs, interrupt one link and time recovery and preemption."
    ),
    ("iosxe", "Cisco REP"): (
        "Check elected ports and repeated block commands on an isolated ring. Compare link timers "
        "at both ends. Verify forwarding per VLAN, topology notices, loss and recovery after a single failure."
    ),
    ("iosxr", "Private VLAN"): (
        "Verify group 2 attachment isolation and unrestricted group 0 access in a single bridge. "
        "Test E-Tree leaf traffic between sites separately. Full private VLAN associations remain unverified."
    ),
    ("iosxe_sdwan", "Private VLAN"): (
        "Review Manager preview on a supported SM-X module. Test protected peers and an ordinary "
        "uplink in both directions. Check sticky learning separately. Full private VLAN roles remain open."
    ),
    ("sonic", "NETCONF"): (
        "Confirm the optional server is packaged, enabled and running. Compare the advertised "
        "capabilities and a filtered Ethernet read with CONFIG_DB. Test edit, lock, discard and "
        "rollback operations only for supported datastores on a disposable switch."
    ),
    ("ios", "Application hosting"): (
        "Use an isolated IR809 or IR829 with a matching IOS, hypervisor and guest bundle. "
        "Confirm the internal Ethernet port, IPv6 registration, CPU allocation and login policy. "
        "Check recovery settings offline. Enabling recovery can reinstall the guest."
    ),
    ("iosxe", "Service insertion"): (
        "Verify UTD traffic selection on routed Ethernet, the data interface and actual sensor "
        "status. Compare selected and unselected flows on an isolated router. Check behavior "
        "during engine failure and recovery for the configured release and service image."
    ),
    ("iosxe_sdwan", "Localized policy"): (
        "Compare both device views with the Manager preview. Check IPv4 and IPv6 lists, "
        "prefix references and direction on each Ethernet port. Test matching and unmatched "
        "traffic, counters, default drop and rollback."
    ),
    ("iosxe_sdwan", "Service insertion"): (
        "Check Manager ownership, service-chain policy, service reachability and return path. "
        "Verify both failure behavior and tenant isolation."
    ),
    ("eos", "DirectFlow"): (
        "Verify persistent entries and priority on a supported ASIC. Check TCAM programming, "
        "match and byte counters, expected rewrites, permitted and excluded packets, interaction "
        "with existing access lists and restoration after shutdown and reload."
    ),
    ("eos", "Local users and RBAC"): (
        "On a disposable console with an independent recovery path, test actual permit and "
        "deny decisions for the inserted role rule, then remove the assignment and verify "
        "the original access."
    ),
    ("eos", "AAA method lists"): (
        "Compare console and default behavior with a controlled local account, an "
        "unreachable remote group and an explicit rejection. An omitted default can differ "
        "from an explicit line."
    ),
    ("eos", "File services"): (
        "Check the release-specific NFS destination grammar against the crash directory "
        "diagnostic. Verify a disposable export and permissions independently before "
        "testing writes or cleanup."
    ),
    ("vyos", "Configuration transactions"): (
        "Compare discard with commit and confirmed rollback. Verify retained revision "
        "counts, restoration from a prior revision and reboot behavior on a disposable "
        "installation."
    ),
    ("vyos", "VyOS configuration tree"): (
        "Compare the retention value and structured configuration across save, archive, "
        "migration and restart. Test stale commits and confirm deleted settings stay "
        "absent."
    ),
    ("vyos", "SNMP"): (
        "Verify contact and location via authenticated read-only queries from an "
        "authorized test manager. Check negative access and service binding without "
        "retaining credentials."
    ),
    ("vyos", "SRv6"): (
        "Resolve the static next hop, inspect the installed route and use a synthetic IPv6 "
        "packet to check the actual SID order, MTU handling and loss of a required transit "
        "SID."
    ),
    ("vyos", "ACL bindings"): (
        "Check IPv4 and IPv6 input counters with matching and nonmatching synthetic "
        "sources. Test transit separately and confirm rule order after rollback."
    ),
    ("vyos", "Local users and RBAC"): (
        "Verify assigned and unassigned operator roles on an isolated console with a "
        "recovery path. Check allowed show operations and denied changes without archiving "
        "credentials."
    ),
    ("vyos", "WireGuard"): (
        "Confirm the key and peer prerequisites of a disabled declaration. Use guest- "
        "generated temporary material for an isolated peer test and verify teardown "
        "without exporting keys."
    ),
    ("vyos", "OpenVPN and SSTP"): (
        "Check certificate and CA prerequisites separately from server pool syntax. Verify "
        "tunnel establishment, address assignment, route withdrawal and negative trust "
        "controls with synthetic peers."
    ),
    ("vyos", "Remote access"): (
        "Check isolated identity, CA and route-policy dependencies before testing "
        "certificate-based IKEv2 admission, pool allocation, rejection and tunnel "
        "teardown."
    ),
    (
        "ios",
        "Reverse path validation",
    ): "On the target IOS train, verify both return paths, default-only routes, source MAC verification on an Ethernet adjacency, numbered IPv4 exceptions and named IPv6 ACL counters. Review the self-ping risk.",
    (
        "iosxe",
        "Reverse path validation",
    ): "Verify strict and loose on both families on autonomous XE. Check the named IPv6 exception, default-only behavior and per-interface counters against connected, asymmetric and unmatched paths.",
    (
        "iosxe_sdwan",
        "Reverse path validation",
    ): "Require a qualified Manager workflow. Compare preview, attachment result, SD-WAN and running views, then retest filtering and rollback. Check the known missing-command scenario.",
    (
        "nxos",
        "Reverse path validation",
    ): "Confirm the SKU, line card and global reload prerequisites. Check IPv4 and IPv6 coupling, explicit and default-only returns, strict and loose drops, and interface counters.",
    (
        "iosxr",
        "Reverse path validation",
    ): "Confirm the hardware profile and Ethernet port type. Compare IPv4 and IPv6 strict and loose treatment for VRF-scoped returns, default-only routes and equal-cost paths with per-card counters.",
    (
        "eos",
        "Reverse path validation",
    ): "Both local cEOS trials rejected the tested form. Check the selected physical platform and release, then verify strict and loose modes, ECMP limits and default behavior on a routed port.",
    (
        "sonic",
        "Reverse path validation",
    ): "Establish a released upstream model independently of AsterNOS. For a matching AsterNOS build, verify ECMP limits, neighbor reachability and strict versus loose outcomes before testing removal.",
    (
        "vyos",
        "Reverse path validation",
    ): "Repeat the dual-stack strict, loose, disable and restore sequence with a global policy. Compare missing and default-only returns, explicit disable precedence, tagged ports, VRFs and per-rule counters.",
    (
        "vyos",
        "Bridging and FDB",
    ): "Read back 10, 300 and zero aging. Check live timers and timed MAC learning, expiry and port isolation. Verify unknown flooding and STP behavior separately.",
    (
        "vyos",
        "VyOS VPP",
    ): "Validate hugepages, CPU isolation, boot and VPP activation first. Vary the global L2 MAC cap with bounded memory, read back resource use and verify learning and recovery at a small limit.",
    (
        "ios",
        "Packet capture",
    ): "Check bounded Ethernet capture filters on an isolated IOS image. Verify the explicit capture buffer and point association, packet limit, timer, stop and cleanup using synthetic endpoints.",
    (
        "iosxe",
        "Packet capture",
    ): "Identify the extra parameter on the second reverse read. Hold the port and traffic fixed while changing direction. Test timer expiry, buffer wrap and cleanup without retaining packet data.",
    ("ios", "BGP large communities"): (
        "Find explicit type 32 support for the classic IOS train. Check receive and export "
        "separately in IOSv. Ordinary and extended community commands alone are insufficient."
    ),
    ("iosxe", "BGP large communities"): (
        "Attach the named and numbered filters to isolated peers. Verify type 32 under "
        "the standard and both selectors, exact versus partial matches and selective deletion."
    ),
    ("iosxe_sdwan", "BGP large communities"): (
        "Require a qualified type 32 configuration, Manager preview and enrolled cEdge "
        "readback. Verify the service VPN, attribute delivery to the peer and rollback."
    ),
    ("nxos", "BGP large communities"): (
        "Verify sequenced standard and expanded lists at their field limits. Test outbound "
        "replacement and addition on separate IPv4 and IPv6 peers and check type 32."
    ),
    ("iosxr", "BGP large communities"): (
        "Check platform-specific export defaults, then compare RPL matches-any, "
        "matches-every and complement deletion on routes with several type 32 values."
    ),
    ("eos", "BGP large communities"): (
        "Repeat the seeded eBGP export checks with IPv6 and list operations. Verify type 32 "
        "after route refresh, peer restart and reload, including suppression and withdrawal."
    ),
    ("vyos", "BGP large communities"): (
        "Check regex acceptance, both replacement leaves, selective deletion and clear in "
        "the committed policy, generated FRR policy and a received type 32 attribute."
    ),
    ("iosxe", "PREF64 router advertisements"): (
        "Verify the Catalyst SKU and line card. On an eligible routed port or SVI, confirm "
        "option 38 in an RA received on Ethernet and check withdrawal with a second capture"
    ),
    ("eos", "PREF64 router advertisements"): (
        "Check the six RFC 8781 lengths and a rejected /72 on separate SVIs. Verify option "
        "38 in a client capture and compare advertised lifetime and withdrawal"
    ),
    ("vyos", "PREF64 router advertisements"): (
        "Commit multiple prefixes on one Ethernet interface. Compare explicit and implicit "
        "lifetimes with the options received by a client, including scaling and withdrawal"
    ),
    ("iosxe", "Endpoint tracking"): (
        "Named endpoint trackers belong to controller mode. For autonomous XE use the Active probes "
        "plan for IP SLA and object tracking."
    ),
    ("iosxe_sdwan", "Endpoint tracking"): (
        "Check the named tracker in Manager preview and enrolled cEdge readback. Confirm probe source, "
        "threshold, Boolean group membership and dependent route withdrawal and restoration."
    ),
    ("iosxe", "TLS inspection"): (
        "SD-Routing only. Verify Manager enrollment on C8000V or C8300, security policy "
        "preview, resources, authorized trust and exclusions. Check status without inspecting traffic."
    ),
    ("ios", "FlowSpec"): (
        "Confirm IOS 15S reflector capability. Use two iBGP clients and check family negotiation, "
        "route reflection and withdrawal separately from packet actions."
    ),
    ("eos", "Ethernet WAN"): (
        "Check both ends of the Ethernet handoff for matching VLANs, VRF isolation, IPv4 and "
        "IPv6 reachability, path MTU and recovery after a link interruption"
    ),
    ("eos", "Licensing"): (
        "For the exact EOS SKU and release, verify entitlement status, feature gates, "
        "registration behavior and operation during unavailable licensing service"
    ),
    ("eos", "MACsec forwarding"): (
        "On supported physical Ethernet peers, verify protection counters, replay drops, "
        "rekey and fallback, policy on peer loss, MTU and sustained throughput"
    ),
    ("eos", "MACsec policy"): (
        "Compare the physical or tagged binding, cipher, MKA priority, rekey period and "
        "receive window on each peer. Verify fallback and actual VLAN protection on hardware"
    ),
    ("eos", "Port security"): (
        "Check the initial learned address count. Compare new and existing sources at the "
        "limit, after increasing the limit and after removal. Verify logging and counters separately"
    ),
    ("eos", "RIP and RIPng"): (
        "Reproduce the cEOS interface filter mismatch. Compare global-only, combined and "
        "port-only policies against received and advertised prefixes before trusting the port "
        "filter"
    ),
    ("eos", "Zero-touch provisioning"): (
        "Verify DHCP discovery, boot file selection, download, failures and a second boot on a "
        "ZTP-capable image or switch. The cEOS flash readback only checks local settings"
    ),
    ("ios", "Ethernet WAN"): (
        "Check both ends of the Ethernet handoff for matching VLANs, VRF isolation, IPv4 and "
        "IPv6 reachability, path MTU and recovery after a link interruption"
    ),
    ("ios", "MACsec forwarding"): (
        "On supported physical Ethernet peers, verify protection counters, replay drops, "
        "rekey and fallback, policy on peer loss, MTU and sustained throughput"
    ),
    ("ios", "MACsec policy"): (
        "Check the LinkSec port policy and authentication dependency with an authorized "
        "supplicant on a supported switch. Compare required and optional protection"
    ),
    ("ios", "RIP and RIPng"): (
        "On Ethernet, verify RIPv2 passive defaults, the partner exception and exact inbound "
        "and outbound prefixes. Exercise RIPng separately with an IPv6 peer"
    ),
    ("iosxe", "Ethernet WAN"): (
        "Check both ends of the Ethernet handoff for matching VLANs, VRF isolation, IPv4 and "
        "IPv6 reachability, path MTU and recovery after a link interruption"
    ),
    ("iosxe", "MACsec forwarding"): (
        "On supported physical Ethernet peers, verify protection counters, replay drops, "
        "rekey and fallback, policy on peer loss, MTU and sustained throughput"
    ),
    ("iosxe", "MACsec policy"): (
        "Validate MKA cipher, key-server priority, attachment and replay settings on the "
        "target Ethernet port. Resolve key-chain references privately"
    ),
    ("iosxe", "RIP and RIPng"): (
        "Repeat RIPv2 prefix acceptance, rejection, withdrawal and restart checks on the "
        "Ethernet handoff. Verify effective link state even if no shutdown is omitted"
    ),
    ("iosxe_sdwan", "Boot and upgrade"): (
        "Verify Manager preview, timer presence or explicit removal, reboot diagnostics, "
        "confirmation, rollback and recovery on the exact cEdge and Manager releases"
    ),
    ("iosxe_sdwan", "Chassis and stacking"): (
        "Verify supported module inventory, slot state, redundancy role, restart behavior and "
        "recovery on the exact physical chassis"
    ),
    ("iosxe_sdwan", "Environmental alarms"): (
        "Use supported alarm simulation on an isolated chassis to verify fan, power and "
        "temperature events, clearance and logs"
    ),
    ("iosxe_sdwan", "Ethernet pause"): (
        "Check Manager preview and Gigabit Ethernet negotiation on both ends. Compare "
        "advertised pause capability, active send and receive settings and pause counters"
    ),
    ("iosxe_sdwan", "Ethernet WAN"): (
        "Preview and attach the intended transport or service VPN on the managed edge. Check "
        "VLAN tags, underlay MTU, route isolation, loss and rollback"
    ),
    ("iosxe_sdwan", "MACsec forwarding"): (
        "On supported physical Ethernet peers, verify protection counters, replay drops, "
        "rekey and fallback, policy on peer loss, MTU and sustained throughput"
    ),
    ("iosxe_sdwan", "MACsec policy"): (
        "Review Manager preview and delivery of interface policy, rekey timing, fallback "
        "references and tag visibility. Check running state and rollback"
    ),
    ("iosxe_sdwan", "Optics and PHY"): (
        "Check exact port and optic compatibility, DOM values, FEC negotiation, link "
        "transitions and error counters on the physical platform"
    ),
    ("iosxe_sdwan", "RESTCONF"): (
        "First verify the exact managed service and YANG paths. Manager APIs and working "
        "HTTPS alone cannot confirm general cEdge RESTCONF access"
    ),
    ("iosxe_sdwan", "RIP and RIPng"): (
        "Confirm Manager preview and attachment for the intended service VPN. Verify IPv4 "
        "partner prefixes in that VPN, isolation from other VPNs and rollback. For RIPng, "
        "check the sdwan instance, VRF mode, IPv6 summaries, received metrics and withdrawals"
    ),
    ("iosxe_sdwan", "SPAN and ERSPAN"): (
        "On supported physical hardware, verify source and destination roles, filters, "
        "encapsulation, counters and packet delivery with isolated traffic"
    ),
    ("iosxe_sdwan", "Vendor APIs"): (
        "Compare the documented Manager or device API operation with resulting device "
        "configuration, readback and authorization failures"
    ),
    ("iosxe_sdwan", "Zero-touch provisioning"): (
        "In an isolated cEdge lab, verify the Ethernet source and ordered WAN commits, "
        "bootstrap identity, Validator trust and port, Manager attachment and recovery"
    ),
    ("iosxe_sdwan", "Configuration transactions"): (
        "Compare pending changes with each explicit commit, the Manager preview and "
        "device readback. Verify discard, rollback and the order of Ethernet and tunnel commits"
    ),
    ("iosxr", "Boot and upgrade"): (
        "On the exact XR platform, verify install activation, rollback, configuration "
        "retention and recovery after a controlled restart. On hardware, check automatic "
        "firmware updates, power module inclusion and line card reload after upgrade"
    ),
    ("iosxr", "Chassis and stacking"): (
        "On qualified Cisco 8000 hardware, verify the power budget, feed redundancy, fabric "
        "monitor and card state. Compare the effective processor power mode after restart. "
        "Check ASR 9000 slice assignments separately in System Admin"
    ),
    ("sonic", "IPv6 first-hop security"): (
        "Verify static ingress filters on physical host, router and relay ports. Check VLAN scope, "
        "unicast and multicast advertisements, extension headers, fragments, neighbor discovery, "
        "DHCPv6 replies, counters, restart and removal. Test protocol-aware guards separately"
    ),
    ("iosxr", "IPv6 first-hop security"): (
        "On supported Cisco 8000 main Ethernet and bundle ports, confirm hardware ACL "
        "programming, permit statistics compatibility and rule order. Check incoming router "
        "advertisements, ordinary IPv6 and neighbor discovery in both directions"
    ),
    ("iosxr", "Firewall"): (
        "On an ASR 9000 VSM, check per-VRF NAT44 session counters and return traffic "
        "with each TCP sequence window and with or without remote port matching"
    ),
    ("iosxr", "Ethernet WAN"): (
        "Check both ends of the Ethernet handoff for matching VLANs, VRF isolation, IPv4 and "
        "IPv6 reachability, path MTU and recovery after a link interruption"
    ),
    ("iosxr", "MACsec forwarding"): (
        "On supported physical Ethernet peers, verify protection counters, replay drops, "
        "rekey and fallback, policy on peer loss, MTU and sustained throughput"
    ),
    ("iosxr", "MACsec policy"): (
        "Confirm line-card cipher support, MKA priority, fallback and replay window. Compare "
        "candidate, commit result and per-port operational state"
    ),
    ("iosxr", "Fabric extenders"): (
        "On an ASR 9000 with a qualified fifth-generation Ethernet line card, verify 8011 satellite "
        "identity, port mode, 100G fabric link and remote port ownership. Check loss and recovery "
        "in a disconnected rack. Nexus FEX commands do not apply"
    ),
    ("iosxr", "RESTCONF"): (
        "Check NCS 540, 5500 and 560 AAA limits and the DevNet sandbox exclusion. Confirm "
        "inbound server support on the target release before testing. YANG alone is insufficient"
    ),
    ("iosxr", "RIP and RIPng"): (
        "Review the RIPv2 candidate and commit result separately. Confirm send and receive "
        "versions, directional route policies, passive ports and rollback"
    ),
    ("nxos", "DHCP server"): (
        "Keep native pools unconfirmed. Test relay to an external server or, on documented "
        "hardware, localhost relay to a separate Guest Shell or host-mode Docker process"
    ),
    ("nxos", "Ethernet WAN"): (
        "Check both ends of the Ethernet handoff for matching VLANs, VRF isolation, IPv4 and "
        "IPv6 reachability, path MTU and recovery after a link interruption"
    ),
    ("nxos", "MACsec forwarding"): (
        "On supported physical Ethernet peers, verify protection counters, replay drops, "
        "rekey and fallback, policy on peer loss, MTU and sustained throughput"
    ),
    ("nxos", "MACsec policy"): (
        "Verify feature enablement, policy bindings, ordered peer cipher options, SCI and "
        "replay settings on the chosen port and release"
    ),
    ("nxos", "RIP and RIPng"): (
        "Check enabled named RIP instances, interface membership and directional filters. "
        "Verify image support for RIPng independently before testing IPv6"
    ),
    ("sonic", "DHCP snooping"): (
        "On the target SONiC image, verify supported CONFIG_DB schema, trusted-port and VLAN "
        "policy, binding creation and removal, persistence and packet enforcement"
    ),
    ("sonic", "Ethernet WAN"): (
        "Check both ends of the Ethernet handoff for matching VLANs, VRF isolation, IPv4 and "
        "IPv6 reachability, path MTU and recovery after a link interruption"
    ),
    ("sonic", "ICMP and path discovery"): (
        "Check IPv4 and IPv6 ping and trace behavior, source selection, hop limits and filtering. "
        "Verify the MTU and TTL traps and rate limits on hardware, then measure actual ICMP responses "
        "through a routed link with a lower path MTU"
    ),
    ("sonic", "BGP large communities"): (
        "Compare neighbor-family send_community in CONFIG_DB with FRR state and a peer UPDATE. "
        "Check type 32 separately from standard or extended communities."
    ),
    ("sonic", "IS-IS"): (
        "The split IS-IS file persisted, but isisd did not respond. Verify native startup "
        "and CONFIG_DB support, then test NET, levels, adjacency, learned routes and withdrawal"
    ),
    ("sonic", "MACsec forwarding"): (
        "On supported physical Ethernet peers, verify protection counters, replay drops, "
        "rekey and fallback, policy on peer loss, MTU and sustained throughput"
    ),
    ("sonic", "MACsec policy"): (
        "Verify PORT references, profile metadata and backend service state. CONFIG_DB "
        "readback alone cannot prove key provisioning or packet protection"
    ),
    ("sonic", "IGP fast reroute"): (
        "Verify native SONiC integration and persistence. Compare the calculated IS-IS "
        "backup, the installed repair and traffic during a link failure on target hardware"
    ),
    ("sonic", "CDP"): (
        "Verify which SONiC setting enables CDP, confirm persistence after service restart "
        "and check both versions with an Ethernet peer before and after removal"
    ),
    ("sonic", "EIGRP"): (
        "The split file persisted, but eigrpd did not respond. Verify native startup and "
        "CONFIG_DB support. Check neighbors and installed paths before and after removal"
    ),
    ("sonic", "OSPFv3"): (
        "The split OSPFv3 file persisted, but ospf6d did not respond. Verify native startup "
        "and CONFIG_DB support, then test IPv6 adjacency, route withdrawal and restoration"
    ),
    ("sonic", "PTP and SyncE"): (
        "On supported timestamping hardware, verify clock profile, port state, "
        "synchronization and holdover, SyncE lock and measured timing error"
    ),
    ("sonic", "Policy-based routing"): (
        "Check rule and neighbor state together. Repeat the virtual group failure and recovery "
        "on a switch with packet counters, other routes and a restart."
    ),
    ("sonic", "FlowSpec"): (
        "Confirm persistent SONiC configuration and peer rules. Compare permitted and blocked "
        "traffic before and after withdrawal with hardware counters."
    ),
    ("sonic", "Link state"): (
        "Check persistence through SONiC. Confirm node, link and prefix updates and withdrawals "
        "at a second consumer, including the domain and traffic engineering attributes."
    ),
    ("sonic", "RPKI"): (
        "VS cbd805516 disables RPKI. Use an enabled build to check valid, invalid and unknown "
        "route origins, policy changes and cache failure."
    ),
    ("sonic", "RIP and RIPng"): (
        "The standalone FRR filters worked. File persistence left both RIP services silent. "
        "Verify native SONiC CONFIG_DB or CLI integration and route exchange after restart."
    ),
    ("sonic", "SR-MPLS"): (
        "On the exact SONiC release, validate supported native control-plane configuration "
        "and persistence, label allocation, forwarding and withdrawal with peer traffic"
    ),
    ("vyos", "BNG and service policies"): (
        "Check IPoE local authentication, DHCP starts, gateway and pool on Ethernet. "
        "Verify fixed and dynamic leases, unknown MACs, accounting and bidirectional shaping"
    ),
    ("vyos", "Ethernet WAN"): (
        "Check both ends of the Ethernet handoff for matching VLANs, VRF isolation, IPv4 and "
        "IPv6 reachability, path MTU and recovery after a link interruption"
    ),
    ("vyos", "MACsec forwarding"): (
        "Repeat the software MACsec traffic test with positive and negative controls. Require "
        "physical peers and counters for line-rate or offload claims"
    ),
    ("vyos", "MACsec policy"): (
        "Confirm logical MACsec interface, Ethernet parent, encryption mode, replay policy "
        "and selected peer mode after commit and restart. Keep keys out of captures"
    ),
    ("vyos", "Packet capture"): (
        "Check TCP and UDP port filters on tagged Ethernet with synthetic traffic. Verify "
        "interface choice, packet direction and temporary file cleanup on the target release"
    ),
    ("vyos", "RIP and RIPng"): (
        "Confirm that passive Ethernet ports reject unwanted inbound routes using explicit "
        "filters. Verify allowed partner routes, withdrawals and separate RIPng timers"
    ),
    ("vyos", "Zero-touch provisioning"): (
        "On an isolated first boot, verify cloud-init input discovery, merge order, generated "
        "configuration, failure behavior and persistence after reboot"
    ),
}


# These are prerequisites for an investigation, never claims of support.
PLATFORM_CHECK = {
    "ios": "Check the exact classic IOS train and chassis independently of XE.",
    "iosxe": "Verify the autonomous release, platform and management mode.",
    "iosxe_sdwan": "Require a qualified Manager path and an onboarded edge on matching releases.",
    "nxos": "Check the Nexus SKU, forwarding ASIC, release and virtual-image limits.",
    "iosxr": "Verify the XR package, chassis and line card independently of XRd.",
    "eos": "Check the EOS build and switch family independently of cEOS.",
    "sonic": "Verify upstream package, configuration ownership and persistence on the pinned image.",
    "vyos": "Verify the pinned VyOS command tree and commit behavior independently of Linux utilities.",
}
VENUES = {
    "hardware": "Physical test",
    "peer": "Isolated peer or service test",
    "image": "Single image test",
}


def investigation_targets():
    """Use one explicit check per unresolved family and reject duplicate targets."""
    result = {}
    with (BASE / "inventory/qualification-targets.psv").open(encoding="utf-8") as stream:
        for row in csv.DictReader(stream, delimiter="|"):
            feature, venue, check = row["feature"], row["test environment"], row["acceptance check"]
            if not feature or feature in result or venue not in VENUES or not check or None in row:
                raise ValueError("Invalid qualification target")
            result[feature] = (venue, check)
    return result


TARGETS = investigation_targets()


def lab_objective(platform, feature, code):
    """Keep product applicability separate from the proposed acceptance check."""
    objective = LAB_OBJECTIVES.get((platform, feature))
    if code == "?":
        venue, check = TARGETS[feature]
        return f"{PLATFORM_CHECK[platform]} {VENUES[venue]} if supported. {objective or check}"
    return objective or PLANS[code]


def classify(row, hardware):
    """Primary example status and *independent* live observations for one row."""
    have_example = any(
        row[k]
        for k in (
            "typed_vectors",
            "typed_research",
            "candidate_only_research",
            "inspect_only_research",
            "hardware_or_controller_cases",
        )
    )
    strict_plan = [
        case
        for case in row["hardware_or_controller_cases"].split()
        if hardware[case]["typed"] is not None
    ]
    typed = bool(row["typed_vectors"] or row["typed_research"] or strict_plan)
    grade = "typed fragment" if typed else "native example" if have_example else "missing"
    evidence = row["image_evidence"]
    observations = [
        name
        for name in (
            "local-syntax",
            "local-incomplete",
            "local-readback",
            "local-control-plane",
            "local-reachability",
            "local-operation",
            "local-commit",
            "local-software-forwarding",
            "local-mismatch",
            "local-rejection",
        )
        if f"({name})" in evidence
    ]
    gaps = []
    plan = row["lab_plan"]
    if plan not in {"N", "-"}:
        if plan == "?":
            gaps.append("applicability")
        if not have_example:
            gaps.append("example")
        if not typed:
            gaps.append("typed coverage")
        if "local-readback" not in observations:
            gaps.append("readback")
        elif (
            row.get("platform") == "sonic"
            and row.get("feature") in FRR_EXAMPLES
            and not have_example
        ):
            gaps.append("native CONFIG_DB integration and persistence")
        elif row.get("platform") == "sonic" and row.get("feature") == "Policy-based routing":
            gaps.append("hardware ACL programming, persistence and forwarding")
        if any(name in observations for name in ("local-mismatch", "local-rejection")):
            gaps.append("review negative evidence")
        gaps.append("deployment qualification")
    return grade, strict_plan, observations, gaps


def unresolved_paths(rows, hints):
    """Keep schema matches separate from both applicability and device evidence."""
    probes = {
        (
            "iosxr",
            "VTP and DTP",
        ): "Distinguish transport marking from a local domain or trunk negotiation.",
        (
            "vyos",
            "PTP and SyncE",
        ): "Check the clock role and physical synchronization separately from NTP transport.",
    }
    matches = []
    for row in rows:
        key = row["platform"], row["feature"]
        if row["lab_plan"] != "?" or key not in hints:
            continue
        anchor, hint = hints[key]
        if key[0] == "iosxe_sdwan":
            check = "Verify qualified CLI, Manager preview and the onboarded device on the same release."
        else:
            check = probes.get(key, "Confirm the native command and target release before testing.")
        matches.append(
            f"| {key[0]} | [{key[1]}](schema/search.md#match-{anchor}) | `{hint['path']}` | {check} |"
        )
    if not matches:
        return []
    return [
        "## Schema matches with unresolved applicability",
        "",
        f"{len(matches)} unresolved pairs have a [pinned search result](schema/feature-paths.csv). "
        "A related path can refer to a different function or an unavailable shared feature. "
        "The original lab plans and evidence grades remain unchanged. "
        "See [coverage limits](../docs/non-native-coverage.md) for examples.",
        "",
        "| Platform | Feature and source | Matched path | Next check |",
        "|---|---|---|---|",
        *matches,
        "",
    ]


def build(csv_data, operations=None, hints=None):
    operations = operations or {}
    fields = [
        "platform",
        "domain",
        "feature",
        "lab_plan",
        "primary_case",
        "typed_hardware_or_controller_cases",
        "local_observations",
        "evidence_lines",
        "open_checks",
        "lab_objective",
        "operational_examples",
        "host_file_examples",
        "setup_cli_examples",
        "manager_examples",
        "distribution_case_ids",
        "frr_file_examples",
        "controller_files",
        "macsec_variant_ids",
        "supplemental_files",
    ]
    table = io.StringIO()
    writer = csv.writer(table, lineterminator="\n")
    writer.writerow(fields)
    macsec = defaultdict(list)
    for case in json.loads((BASE / "fixtures/macsec-variants/variants.json").read_text()):
        macsec[case["profile"]].append(case["id"])
    distribution = defaultdict(list)
    vendor_examples = Counter()
    for item in distribution_cases():
        vendor = {"asternos": "AsterNOS", "dell": "Dell Enterprise SONiC"}.get(
            item["vendor"], item["vendor"].capitalize()
        )
        vendor_examples[vendor, item["feature"], item["fixture"]] += 1
        distribution[("sonic", item["feature"])].append(item["id"])
    plans = {}
    stats = defaultdict(Counter)
    families = set()
    readbacks = set()
    traffic = set()
    native_rows = []
    rows = list(csv.DictReader(io.StringIO(csv_data)))
    for row in rows:
        platform = row["platform"]
        if platform not in plans:
            plans[platform] = json.loads(
                (BASE / f"fixtures/hardware-baseline/{platform}.json").read_text()
            )
        grade, strict_plan, observations, gaps = classify(row, plans[platform])
        if grade == "native example":
            native_rows.append(
                dict(
                    platform=platform,
                    feature=row["feature"],
                    primary_case=grade,
                    lab_plan=row["lab_plan"],
                )
            )
        code = row["lab_plan"]
        writer.writerow(
            (
                platform,
                row["domain"],
                row["feature"],
                code,
                grade,
                " ".join(strict_plan),
                " ".join(observations),
                row["virtual_evidence_lines"],
                " / ".join(gaps),
                lab_objective(platform, row["feature"], code),
                " ".join(item["id"] for item in operations.get((platform, row["feature"]), [])),
                " ".join(
                    f"fixtures/host/{platform}/{name}.json"
                    for name in HOST_EXAMPLES.get((platform, row["feature"]), ())
                ),
                "fixtures/cli/sonic.json"
                if (platform, row["feature"]) == ("sonic", "802.1X and MAB")
                else "",
                " ".join(MANAGER_EXAMPLES.get(row["feature"], ()))
                if platform == "iosxe_sdwan"
                else "",
                " ".join(distribution[(platform, row["feature"])]),
                " ".join(FRR_EXAMPLES.get(row["feature"], ())) if platform == "sonic" else "",
                " ".join(
                    f"fixtures/controller/{case}.cfg"
                    for case in CONTROLLER_EXAMPLES.get(row["feature"], ())
                )
                if platform == "iosxe_sdwan"
                else "",
                " ".join(macsec[platform]) if row["feature"] == "MACsec policy" else "",
                " ".join(SUPPLEMENT_FILES.get((platform, row["feature"]), ())),
            )
        )
        bucket = stats[platform]
        bucket["total"] += 1
        if code in {"N", "-"}:
            bucket["excluded"] += 1
            continue
        families.add(row["feature"])
        if "local-readback" in observations:
            readbacks.add(row["feature"])
        if "local-software-forwarding" in observations:
            traffic.add(row["feature"])
        bucket.update([grade, *observations])
        bucket["unresolved"] += int(code == "?")
        bucket["negative"] += int("review negative evidence" in gaps)
    lines = [
        "# Deployment qualification gaps",
        "",
        "**Broad rollout remains unqualified.** Use this report to select tests for a specific deployment. No row certifies every command form, a product family or a release.",
        "",
        "[Open checks by platform and feature](gaps.csv) · [Operational examples](operations.md) · [Case IDs](matrix.csv) · [Lab plan legend](README.md) · [Image, scope and source](virtual-evidence.psv) · [Live trial results](../lab/README.md)",
        "",
        f"Across {len(families)} feature families, we read back at least one setting on a virtual device for {len(readbacks)}. "
        f"We tested packet forwarding in software for {len(traffic)} families. "
        "Each family counts once here, even if several operating systems passed. These checks leave other options, releases and hardware behavior open.",
        "",
        "The table counts each platform and feature pair separately. The working set excludes only the N and – plans. It includes unresolved applicability and image exclusions so they stay visible. A virtual limitation leaves physical support open. The unresolved column overlaps the working set.",
        "",
        "| Profile | Working set | Unresolved | Missing example | Native only | Typed example | Local readback | Control plane | Software forwarding | Negative history |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for p, b in [*stats.items(), ("Total", sum(stats.values(), Counter()))]:
        label = p if p == "Total" else f"[{p}](platforms/{p}.md)"
        n = b["total"] - b["excluded"]
        if n != b["missing"] + b["native example"] + b["typed fragment"]:
            raise ValueError("Mismatched primary case coverage")
        lines.append(
            f"| {label} | {n} | {b['unresolved']} | {b['missing']} | {b['native example']} | {b['typed fragment']} | {b['local-readback']} | {b['local-control-plane']} | {b['local-software-forwarding']} | {b['negative']} |"
        )
    lines.extend(
        [
            "",
            "Missing, native only and typed example partition the working set. The CSV indexes [SONiC PAC setup commands](../docs/sonic-pac.md), [SONiC host files](../docs/sonic-host.md), [IOS XR ZTP host files](../docs/iosxr-host.md), [EOS flash and USB ZTP inputs](../docs/eos-host.md), [VyOS cloud-init](../docs/vyos-cloud.md) and operational commands separately. These do not close a native configuration gap. A typed example requires a primary vector, a strict research fragment or a hardware/controller fragment with a typed round trip. The [platform pages](README.md#platform-and-image-references) count hardware/controller cases separately as plans. [Native only](../docs/audit.md#what-to-do-if-the-file-is-unsupported) includes separate checks for operations, transactions and Controller policies as well as deliberate rejections. Some cases in a family can remain unsupported even when one is typed.",
            "",
            "A `local-operation` observation records a diagnostic command with a measured result. "
            "Check the linked evidence for the exact operation. A one-time command can work even "
            "when there is no corresponding saved setting. These observations leave the primary "
            "example, configuration readback and forwarding counts unchanged.",
            "",
            *[
                f"- [{entry['platform']} · {entry['feature']}](platforms/{entry['platform']}.md) "
                f"· [source rows {entry['virtual_evidence_lines']}](virtual-evidence.psv)"
                for entry in rows
                if "(local-operation)" in entry["image_evidence"]
            ],
            "",
            "Each unresolved row has a [proposed acceptance check](qualification-targets.psv) and a platform-specific prerequisite in the CSV and explorer. A single-image test checks configuration. A peer test may use a host, protocol implementation or external service alongside one guest. A physical test targets behavior a software image cannot establish. For managed XE, every path also requires a matching Controller and enrolled device. These proposals leave applicability unresolved.",
            "",
            "The supplemental_files column identifies [IPv4 VRRP translations](../docs/openconfig-vrrp.md), [DHCP address selection examples](../docs/dhcp-address-selection.md), [managed C8000V upgrade plans](../fixtures/supplements/iosxe-sdwan-upgrade.json), [C-NIM storm control candidates](../docs/managed-cnim-storm-control.md), [C-NIM DHCP snooping candidates](../docs/managed-cnim-snooping.md), [EOS VM Tracer port settings](../docs/cdp-filters.md#what-the-arista-image-did), [IOS XE Ethernet over GRE examples](../docs/iosxe-eogre.md), [SM-X local SPAN examples](../fixtures/supplements/iosxe-smx-span.json), [Cisco EPC procedure models](../docs/cisco-ethernet-capture.md), [VyOS packet capture procedures](../docs/vyos-monitor-traffic.md), [VyOS filter and port controls](../docs/vyos-ethernet-protection-limits.md) and [SONiC proposal rejection cases](../fixtures/proposals/sonic/vlan-stacking/README.md). These supplements receive no primary configuration credit. The remaining supplemental CSV columns point to [MACsec policy variants](../docs/macsec-variants.md), [standalone Controller policy files](../docs/controller-policy.md), [Manager preview examples](../fixtures/manager/), [Cyber Vision profiles and bindings](../docs/cybervision.md), vendor-specific SONiC CLI examples under [distribution fixtures](../fixtures/distribution/) and FRR files for [RIP](../docs/frr-rip.md), [OSPFv3, IS-IS and PBR](../docs/frr-split.md), [FlowSpec, BGP-LS and an RPKI rejection](../lab/sonic/split/bgp/), [IS-IS local repair](../lab/sonic/split/lfa/) or [experimental IS-IS SR-MPLS](../lab/sonic/segment/). Distribution examples remain separate from upstream SONiC CONFIG_DB evidence, readbacks and support claims. These files include negative cases. Their presence alone gives no readback credit. The [RIP partners](../lab/sonic/rip/partner/), [OSPFv3 and IS-IS endpoints](../lab/sonic/split/interior/) and [PBR transit test](../lab/sonic/split/pbr/) used the packaged daemons directly. Their readbacks and route checks leave native SONiC integration open. The local-reachability filter records endpoint replies separately from transit forwarding. It adds no forwarding credit. Use the linked tests to check the expected outcome.",
            "",
            "Local columns overlap each other and the example counts. A local syntax check exercises the packaged CLI parser only and leaves native device support open. An incomplete lab attempt records a reached step or timeout and contributes no readback. A local commit alone leaves readback open. Software forwarding covers measured traffic on a virtual link and leaves hardware validation open. A configuration readback may be limited to a database row. A control-plane check may cover just one peer and family. Negative history retains mismatches and rejections even after later trials succeed. Evidence lines point to the original records. A readback from one example and a typed result from another cannot be combined into an end-to-end claim.",
            "",
            *native_only_section(native_rows),
            "## SONiC distribution examples",
            "",
            f"Rosetta also checks {sum(vendor_examples.values())} examples from specific SONiC distributions. "
            "A distribution can have a CLI command even when the community switch has no matching "
            "CONFIG_DB setting. These examples are counted separately from the primary table. "
            "See the [distribution guide](../docs/sonic-distribution.md) and [offline replay instructions](../docs/snippet-replay.md).",
            "",
            "| Distribution | Feature | Examples and assumptions |",
            "|---|---|---:|",
            *[
                f"| {vendor} | {feature} | [{number}](../fixtures/distribution/{filename}) |"
                for (vendor, feature, filename), number in sorted(vendor_examples.items())
            ],
            "",
            *unresolved_paths(rows, hints or {}),
            "## Before using a target configuration",
            "",
            "1. Identify model, line card, release, license, controller version and role. Review every relevant unknown, exclusion and recorded failure.",
            "2. Run [the private audit](../docs/audit.md) on sanitized representative full configurations. Compare the complete result, defaults, references, command order and any rejected stanzas. Stop if the intended configuration would lose data.",
            "3. Check a supported lab image or device with a known recovery path. Save redacted input, preview, warnings, running and saved configuration, actual state after restart, negative cases and rollback evidence.",
            "4. Test the intended behavior with peers and traffic. Include failure, scale and recovery. For [MACsec](../docs/macsec.md), verify key rollover, fail-closed behavior and counters on both physical ports without recording key material.",
            "5. Require an independent review and a deployment-specific canary with explicit abort thresholds before wider use. This offline project does not authorize or carry out a rollout.",
            "",
            "Regenerate with `make inventory`. CI checks the exact generated files. Gaps represent missing evidence in these collections. A manual review must resolve deployment qualification for the chosen targets.",
            "",
        ]
    )
    return table.getvalue(), "\n".join(lines)
