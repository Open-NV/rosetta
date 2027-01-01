"""Join each case to one primary test objective without assuming feature parity."""

from __future__ import annotations

import csv
import io
import json
from collections import defaultdict
from pathlib import Path

from opennv_rosetta import PLATFORMS

BASE = Path(__file__).resolve().parents[1]

VECTOR_FEATURE = {
    "directflow": "DirectFlow",
    "arpcontrol": "Neighbor discovery",
    "urpf": "Reverse path validation",
    "bridgeage": "Bridging and FDB",
    "bridgefilter": "Firewall",
    "vppmac": "VyOS VPP",
    "largecomm": "BGP large communities",
    "vymka": "MACsec policy",
    "iosrr": "FlowSpec",
    "eoslog": "Syslog",
    "medhcp6": "DHCPv6",
    "dhcpv6": "DHCPv6",
    "cooling": "Environmental alarms",
    "medhcp4": "DHCP relay",
    "metrack": "Endpoint tracking",
    "mebgp": "Redistribution",
    "webproxy": "Threat and content policy",
    "openvpn": "OpenVPN and SSTP",
    "wireguard": "WireGuard",
    "x509vpn": "Remote access",
    "provision": "Zero-touch provisioning",
    "hostapp": "Application hosting",
    "eventreg": "Event automation",
    "filesvc": "File services",
    "l2fwd": "MACsec forwarding",
    "xrsid": "SR-MPLS",
    "xri": "IPsec and IKE",
    "nbar": "Threat and content policy",
    "eosmvpn": "VPN multicast",
    "eosdci": "DC interconnect",
    "utd": "Threat and content policy",
    "flexpool": "Remote access",
    "dhcptrust": "DHCP snooping",
    "n7kte": "RSVP-TE",
    "eosrepo": "EOS extensions",
    "lisp": "LISP and fabric access",
    "licensing": "Licensing",
    "hosting": "Application hosting",
    "vendorapi": "Vendor APIs",
    "updates": "Boot and upgrade",
    "appqoe": "Application optimization",
    "sig": "Cloud and security integration",
    "tlsproxy": "TLS inspection",
    "insertion": "Service insertion",
    "policing": "Policing",
    "classify": "Classification",
    "shaping": "Shaping and scheduling",
    "vyqueue": "Shaping and scheduling",
    "cgnmode": "Carrier-grade NAT",
    "usidlocators": "SRv6",
    "localpolicy": "Localized policy",
    "punt": "Control-plane policing",
    "evpn": "EVPN",
    "vxlan": "VXLAN",
    "esi": "EVPN multihoming",
    "anycast": "Anycast gateway",
    "icmp": "ICMP and path discovery",
    "l3vpn": "L3VPN",
    "pbr": "Policy-based routing",
    "dot1x": "802.1X and MAB",
    "macacl": "MAC ACLs",
    "sflow": "sFlow",
    "efp": "QinQ and EVC",
    "bridge": "Bridging and FDB",
    "pfcwd": "Lossless Ethernet",
    "brstp": "STP",
    "brguard": "STP edge protection",
    "brvif": "SVI and IRB",
    "brtrunk": "Trunk VLANs",
    "rpki": "RPKI",
    "redistribute": "Redistribution",
    "dhcpserver": "DHCP server",
    "rip": "RIP and RIPng",
    "pim": "PIM",
    "listener": "IGMP and MLD",
    "snoop": "Snooping",
    "console": "Console and VTY",
    "hsrp": "FHRP HSRP",
    "glbp": "FHRP GLBP",
    "vrrp": "FHRP VRRP",
    "aclbind": "ACL bindings",
    "acl4": "Extended IPv4 ACLs",
    "acl6": "IPv6 ACLs",
    "routing4": "Global IPv4 routing",
    "routing6": "Global IPv6 unicast routing",
    "resolver": "Domain and resolver",
    "snmp": "SNMP",
    "banner": "Banners",
    "discovery": "LLDP",
    "log": "Syslog",
    "ssh": "SSH",
    "netconf": "NETCONF",
    "lfa": "IGP fast reroute",
    "hostname": "Hostname",
    "ntp": "NTP",
    "description": "Ethernet identity",
    "enabled": "Administrative state",
    "mtu": "Frame size",
    "linkstate": "Link detection",
    "speed": "Port speed and duplex",
    "fec": "Optics and PHY",
    "lanes": "Breakout and lanes",
    "vrf": "VRF and route leaking",
    "dot1q": "802.1Q subinterfaces",
    "qinq": "QinQ and EVC",
    "access": "Access VLAN",
    "vlan": "VLAN database",
    "trunk": "Trunk VLANs",
    "static": "Static routes",
    "bgp": "Neighbors",
    "isis": "IS-IS",
    "grouplimit": "Templates",
    "peertimers": "Timers and restart",
    "multihop": "Session protection",
    "gtsm": "Session protection",
    "origination": "Origination",
    "policy": "Policy attachment",
    "system": "Mode and onboarding",
    "tracker": "Endpoint tracking",
    "identity": "Device identity and location",
    "underlay": "Underlay transport limits",
    "colorbfd": "Overlay BFD",
    "appmeasure": "Application-aware routing",
    "connection": "Controller connections",
    "transport": "Transport VPN",
    "omp": "OMP",
    "ospf": "OSPFv2",
    "ospfv3": "OSPFv3",
    "voice": "Voice and SIP",
    "prefix": "Prefix sets",
    "managedprefix": "Central control policy",
    "routemap": "Route maps",
    "rpl": "Routing Policy Language",
    "cgnfw": "Firewall",
    "tloc": "TLOC extension",
    "macsec": "MACsec policy",
    "portsecurity": "Port security",
    "ipoe": "BNG and service policies",
    "nxotv": "OTV",
    "fcoe": "Storage Ethernet",
    "stitching": "DC interconnect",
    "bgw": "DC interconnect",
    "fabricpath": "TRILL and FabricPath",
    "edge": "STP edge protection",
    "feature": "NX-OS feature activation",
    "bundle": "LACP",
    "dhcp": "DHCP relay",
}


def typed_feature(case):
    vector = case["id"]
    if vector.startswith("vyos-evpn-mh-bond-"):
        return "EVPN multihoming"
    if vector.startswith("ospf-spf-throttle-"):
        return "OSPF convergence"
    if vector.startswith("bgp-process-"):
        return "Timers and restart"
    if vector.startswith("address-"):
        interface = case["expected"]["opennv-rosetta:device"]["interfaces"]["interface"][0]
        return "IPv6 addressing" if ":" in interface["config"]["address"][0] else "IPv4 addressing"
    if vector.startswith("logical-"):
        return ["SVI and IRB", "Port aggregation", "802.1Q subinterfaces", "802.1Q subinterfaces"][
            int(vector.split("-")[1])
        ]
    if vector.startswith("membership-"):
        return "Access VLAN" if vector == "membership-untagged" else "Trunk VLANs"
    if vector.startswith("bundle-minimum-") or vector in {"bundle-on", "bundle-member"}:
        return "Port aggregation"
    return VECTOR_FEATURE[vector.split("-")[0]]


def image_evidence(rows):
    indexed = defaultdict(list)
    features = {row["feature"]: row for row in rows}
    with (BASE / "inventory/virtual-evidence.psv").open() as stream:
        for i, item in enumerate(csv.DictReader(stream, delimiter="|"), start=2):
            platform = item["platform"]
            grade = item["evidence"]
            if platform not in PLATFORMS or grade not in {
                "documented",
                "caveat",
                "vendor-pass",
                "platform-limit",
                "excluded",
                "local-syntax",
                "local-incomplete",
                "local-readback",
                "local-control-plane",
                "local-reachability",
                "local-operation",
                "local-commit",
                "local-software-forwarding",
                "local-rejection",
                "local-mismatch",
            }:
                raise ValueError(f"Unknown virtual evidence at line {i}")
            source = item["source"]
            if grade.startswith("local-"):
                path = (BASE / "inventory" / source).resolve()
                if not path.is_relative_to(BASE / "fixtures/captures") or not path.is_file():
                    raise ValueError("Missing local capture")
            elif not source.startswith("https://"):
                raise ValueError("Missing vendor source")
            for key in item["feature"].split(","):
                if key not in features:
                    raise ValueError(f"Unknown feature {key}")
                indexed[platform, key].append((grade, item["image"], i))
    for feature, row in features.items():
        for platform in PLATFORMS:
            if row[platform] in {"T", "X", "N"}:
                required = {"T": "vendor-pass", "X": "excluded", "N": "platform-limit"}.get(
                    row[platform]
                )
                if required and required not in {kind for kind, _, _ in indexed[platform, feature]}:
                    raise ValueError(f"Missing evidence {platform} {feature}")
    return indexed


def hardware_cases(platform):
    return json.loads((BASE / f"fixtures/hardware/{platform}.json").read_text())


def hardware_plan():
    plan = [
        "# Hardware and controller qualification cases",
        "",
        "These synthetic examples come from documentation. None has passed physical or controller testing. The [matrix](matrix.csv) links each case to a feature. An offline syntax fingerprint preserves the initial interpretation. It cannot certify vendor acceptance.",
        "",
        "Each platform links to its native snippets. Review the exact release, mode, dependencies and safety impact before use. Some examples are EXEC settings, incomplete stanzas or centralized policy. Never apply the file as a batch. Changes to ports, stack roles, TCAM, clocking, power and controller policies may interrupt service.",
        "",
    ]
    for platform in PLATFORMS:
        plan.extend([f"## [{platform}](../fixtures/hardware/{platform}.json)", ""])
        for case in hardware_cases(platform):
            plan.extend(
                [
                    f"### {case['id']}",
                    "",
                    f"**{case['feature']}** · {case['scope']} · [Reference]({case['source']})",
                    "",
                    case["assumption"],
                    "",
                    f"**Verification required**  {case['verification']}",
                    "",
                ]
            )
    return "\n".join(plan)


def matrix(rows):
    """One row per platform/family. Link only explicit primary coverage."""
    with (BASE / "inventory/research-map.psv").open() as stream:
        pairs = list(csv.DictReader(stream, delimiter="|"))
    mapping = {row["case_id"]: row["primary_feature"] for row in pairs}
    if len(mapping) != len(pairs):
        raise ValueError("Duplicate research case mapping")
    observations = image_evidence(rows)
    result = io.StringIO()
    writer = csv.writer(result, lineterminator="\n")
    writer.writerow(
        (
            "platform",
            "domain",
            "feature",
            "lab_plan",
            "image_evidence",
            "virtual_evidence_lines",
            "typed_vectors",
            "typed_research",
            "candidate_only_research",
            "inspect_only_research",
            "hardware_or_controller_cases",
        )
    )
    for platform in PLATFORMS:
        indexed = defaultdict(lambda: [[], [], [], [], []])
        for case in json.loads((BASE / f"fixtures/typed/{platform}.json").read_text()):
            indexed[typed_feature(case)][0].append(case["id"])
        for case_id, case in json.loads(
            (BASE / f"fixtures/baseline/{platform}.json").read_text()
        ).items():
            column = 1 if case["typed"] is not None else 2 if "xr_session" in case else 3
            indexed[mapping.pop(case_id)][column].append(case_id)
        for case in hardware_cases(platform):
            indexed[case["feature"]][4].append(case["id"])
        for row in rows:
            feature = row["feature"]
            ids = indexed.pop(feature, [[], [], [], [], []])
            observed = observations[platform, feature]
            writer.writerow(
                (
                    platform,
                    row["domain"],
                    feature,
                    row[platform],
                    " / ".join(f"{image} ({grade})" for grade, image, _ in observed),
                    " ".join(str(i) for _, _, i in observed),
                    *(" ".join(sorted(group)) for group in ids),
                )
            )
        if indexed:
            raise ValueError(f"Unregistered features on {platform}: {list(indexed)}")
    if mapping:
        raise ValueError("Mappings for nonexistent cases")
    return result.getvalue()
