"""Offline commands. Files are read as UTF-8, output goes only to stdout."""

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from . import (
    PLATFORMS,
    ConfigError,
    check_acl_flows,
    check_device,
    check_nat_flows,
    eos_license,
    eos_ztp_host,
    inspect,
    merge,
    parse,
    sonic_asternos_qinq,
    sonic_asternos_raguard,
    sonic_asternos_source_guard,
    sonic_dell_ospfv3,
    sonic_dell_poe,
    sonic_frr_bgp,
    sonic_frr_eigrp,
    sonic_frr_routing,
    sonic_split,
    translate,
    validate,
)
from .audit import audit
from .campus_pair import check_campus_pair
from .cybervision import check_cybervision
from .eos_vrf import check_eos_vrf
from .ethernet_pair import check_ethernet_pair
from .extranet import check_extranet
from .fleet import check_fleet
from .macsec_pair import SUPPORTED_PROFILES as MACSEC_PROFILES
from .macsec_pair import check_macsec_pair
from .manager import audit_preview, audit_readbacks
from .native import decode_json
from .openconfig import from_openconfig, to_openconfig
from .operation_audit import KINDS, MAX_INPUT, PROFILES, audit_operation
from .peer_check import check_evpn_pair, check_pair
from .sdwan_pair import check_sdwan_pair
from .sonic_frr import check_ospf_template
from .vpn_pair import EXPECTATIONS, check_vpn_pair
from .vpn_pair import SUPPORTED_PROFILES as VPN_PROFILES

_DISTRIBUTION_COMMANDS = {
    verb + "-" + profile: module
    for profile, module in {
        "asternos-qinq": sonic_asternos_qinq,
        "asternos-raguard": sonic_asternos_raguard,
        "asternos-source-guard": sonic_asternos_source_guard,
        "dell-ospfv3": sonic_dell_ospfv3,
        "dell-poe": sonic_dell_poe,
    }.items()
    for verb in ("parse", "translate")
}
_OSPFV3_CONVERSIONS = {
    "dell-ospfv3-to-frr": sonic_dell_ospfv3.to_frr,
    "frr-to-dell-ospfv3": sonic_dell_ospfv3.from_frr,
}
_EIGRP_CONVERSIONS = {
    "cisco-eigrp-to-frr": sonic_frr_eigrp.to_frr,
    "frr-eigrp-to-cisco": sonic_frr_eigrp.from_frr,
}
_FILE_COMMANDS = {
    "parse-sonic-frr-eigrp": sonic_frr_eigrp,
    "translate-sonic-frr-eigrp": sonic_frr_eigrp,
    **_DISTRIBUTION_COMMANDS,
    "parse-sonic-frr-routing": sonic_frr_routing,
    "translate-sonic-frr-routing": sonic_frr_routing,
    "parse-sonic-frr-bgp": sonic_frr_bgp,
    "translate-sonic-frr-bgp": sonic_frr_bgp,
    "parse-eos-license": eos_license,
    "translate-eos-license": eos_license,
    "parse-eos-ztp": eos_ztp_host,
    "translate-eos-ztp": eos_ztp_host,
}


def _read_routing_file(path):
    with path.open("rb") as stream:
        payload = stream.read(65537)
    if len(payload) > 65536:
        raise ConfigError("Oversized configuration file input")
    return payload.decode("ascii")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="action", required=True)
    for name in (
        "parse",
        "translate",
        "inspect",
        "audit",
        "audit-preview",
        "audit-controller",
        "audit-sdwan-session",
        "audit-xr-session",
        "audit-eos-session",
        "parse-eos-session",
        "translate-eos-session",
        "parse-supermicro-igmp",
        "translate-supermicro-igmp",
        "parse-sonic-dhcp-snooping",
        "translate-sonic-dhcp-snooping",
        "parse-iosxe-eogre",
        "translate-iosxe-eogre",
        "parse-sonic-frr-rip",
        "translate-sonic-frr-rip",
        *_EIGRP_CONVERSIONS,
        "check-sonic-frr-eigrp",
        *_FILE_COMMANDS,
        *_OSPFV3_CONVERSIONS,
        "check-eos-ztp",
        "check-iosxe-eogre",
        "check-eos-macsec-status",
        "parse-dell-ptp",
        "translate-dell-ptp",
        "parse-asternos-urpf",
        "translate-asternos-urpf",
        "parse-asternos-rip",
        "translate-asternos-rip",
        "parse-cisco-epc",
        "translate-cisco-epc",
        "parse-capture-setup",
        "translate-capture-setup",
        "check-capture-setup",
        "parse-vyos-monitor-traffic",
        "translate-vyos-monitor-traffic",
        "parse-cnim-storm",
        "translate-cnim-storm",
        "parse-cnim-snooping",
        "translate-cnim-snooping",
        "check-sdwan-upgrade",
        "validate",
        "merge",
        "check-sonic-ospf",
        "check-acl",
        "check-sonic-acl",
        "check-sonic-redirect",
        "check-sonic-frr-rip",
        "check-sonic-frr-link",
        "plan-sonic-ospf6-link",
        "check-device",
    ):
        cmd = commands.add_parser(name)
        if name in {"parse", "translate", "inspect", "audit", "check-device", "check-acl"}:
            cmd.add_argument("platform", choices=PLATFORMS)
        if name in {"parse-capture-setup", "translate-capture-setup", "check-capture-setup"}:
            cmd.add_argument("platform", choices=("ios", "iosxe", "iosxe_sdwan"))
        if name in _EIGRP_CONVERSIONS:
            cmd.add_argument("platform", choices=("ios", "iosxe"))
        if name == "check-sonic-frr-eigrp":
            cmd.add_argument("--prefix", help="Exact IPv4 prefix to check with --routes")
            cmd.add_argument(
                "--routes", type=Path, help="Saved ip -4 -j route show exact PREFIX output"
            )
            cmd.add_argument(
                "--frr-route",
                type=Path,
                help="Saved show ip route PREFIX json output (requires --prefix and --routes)",
            )
            cmd.add_argument(
                "--running",
                type=Path,
                required=True,
                help="Saved EIGRP process and related interface settings",
            )
            cmd.add_argument(
                "--neighbors",
                type=Path,
                required=True,
                help="Complete show ip eigrp neighbor output",
            )
            cmd.add_argument(
                "--expect-neighbor",
                action="append",
                required=True,
                metavar="PORT=IP",
                help="Repeat for every intended peer",
            )
        cmd.add_argument("input", type=Path)
        if name == "check-capture-setup":
            cmd.add_argument(
                "--readbacks", nargs=2, type=Path, required=True, metavar=("FIRST", "SECOND")
            )
        if name == "check-acl":
            cmd.add_argument(
                "--flows",
                type=Path,
                required=True,
                help="JSON array of TCP, UDP or ICMPv6 examples and expected decisions",
            )
            cmd.add_argument(
                "--interface",
                help="Also require the named ACL in the requested direction on this port",
            )
        if name == "check-sonic-acl":
            cmd.add_argument(
                "--status",
                type=Path,
                required=True,
                help="Saved ACL readback and table and rule state",
            )
        if name == "check-iosxe-eogre":
            cmd.add_argument(
                "--status", type=Path, required=True, help="Saved show interface Tunnel output"
            )
        if name == "check-eos-macsec-status":
            cmd.add_argument(
                "--status", type=Path, required=True, help="First show mac security status sample"
            )
            cmd.add_argument(
                "--repeat",
                type=Path,
                required=True,
                help="Second status sample from the same switch",
            )
        if name == "check-eos-ztp":
            cmd.add_argument(
                "--status", type=Path, required=True, help="Saved show zerotouch output"
            )
        if name == "plan-sonic-ospf6-link":
            cmd.add_argument("desired", type=Path, help="Complete desired FRR OSPFv3 sections")
            cmd.add_argument("--interface", required=True)
        if name == "check-sonic-frr-link":
            cmd.add_argument("peer", type=Path, help="FRR configuration from the other endpoint")
            cmd.add_argument("--protocol", choices=("ospf6", "isis"), required=True)
            cmd.add_argument("--interface", required=True)
            cmd.add_argument("--peer-interface", required=True)
        if name == "check-sonic-frr-rip":
            cmd.add_argument("--startup", type=Path, required=True, help="Saved FRR RIP sections")
            cmd.add_argument("--running", type=Path, required=True, help="Active FRR RIP sections")
            cmd.add_argument(
                "--daemons", type=Path, required=True, help="Output of vtysh show daemons"
            )
        if name == "audit-eos-session":
            cmd.add_argument(
                "--snapshots",
                nargs=2,
                type=Path,
                metavar=("ORIGINAL", "CURRENT"),
                help="Compare two complete saved running configurations byte for byte",
            )
        if name == "audit-preview":
            cmd.add_argument(
                "--readbacks",
                nargs=2,
                type=Path,
                metavar=("SDWAN_RUNNING", "RUNNING"),
                help="Compare saved SD-WAN and regular running configurations with the proposal",
            )
        if name == "audit-controller":
            cmd.add_argument(
                "--data-edge",
                type=Path,
                help="Check site, VPN and local ACL tag references on a managed IOS XE edge",
            )
            cmd.add_argument(
                "--previous-tags",
                type=Path,
                help="Compare Controller tag IDs and member lists with an earlier configuration",
            )
        if name == "parse":
            cmd.add_argument(
                "--eos-switchports",
                type=Path,
                help="Confirm omitted EOS switchport modes using selected status JSON with --openconfig",
            )
        if name == "validate":
            cmd.add_argument(
                "--target",
                dest="platform",
                choices=PLATFORMS,
                help="Check that OpenConfig settings can be rendered for this operating system",
            )
        if name in {"parse", "translate", "validate"}:
            cmd.add_argument(
                "--vrf-table",
                action="append",
                default=[],
                metavar="NAME=ID",
                help="Supply a local VyOS table ID per VRF with --openconfig",
            )
            cmd.add_argument(
                "--openconfig",
                action="store_true",
                help="Use OpenConfig JSON for supported system, interface, switching and routing settings",
            )
            cmd.add_argument(
                "--vrrp-version",
                choices=("2", "2+3"),
                help="Confirm VRRPv2 or managed XE compatibility with v2 and v3",
            )
        if name == "translate":
            cmd.add_argument(
                "--vyos-tree", action="store_true", help="Write nested VyOS configuration blocks"
            )
        if name in {"translate", "validate"}:
            cmd.add_argument(
                "--isis-instance", help="Explicit target name for one OpenConfig IS-IS process"
            )
            cmd.add_argument(
                "--ospf-instance", help="Explicit target name for one OpenConfig OSPFv2 process"
            )
            cmd.add_argument("--vrrp-group", help="Local VyOS name for one OpenConfig VRRP group")
        if name in {"translate", "validate"} or name in _OSPFV3_CONVERSIONS:
            cmd.add_argument(
                "--rename-interface",
                action="append",
                default=[],
                metavar="SOURCE=TARGET",
                help=(
                    "Supply an explicit mapping for every Ethernet port and loopback"
                    if name in _OSPFV3_CONVERSIONS
                    else "Rename an OpenConfig parent and its subinterfaces (repeat for each port)"
                ),
            )
        if name in {"parse", "check-device"}:
            cmd.add_argument(
                "--mirror-platform",
                choices=("sm-x-16g4m2x", "sm-x-40g8m2x"),
                help="Autonomous IOS XE local SPAN module for all sessions in this input",
            )
        if name == "check-device":
            cmd.add_argument(
                "--readback", type=Path, help="Complete native configuration to compare"
            )
            cmd.add_argument(
                "--implicit-vrf", action="append", default=[], help="Known target VRF, repeatable"
            )
        if name in {"parse-sonic-dhcp-snooping", "translate-sonic-dhcp-snooping"}:
            from .sonic_dhcp_snooping import PROFILES as SNOOPING_PROFILES

            cmd.add_argument("profile", choices=SNOOPING_PROFILES)
        if name in {"parse-asternos-rip", "translate-asternos-rip"}:
            cmd.add_argument("profile", choices=("asternos-routing-gateway",))
        if name in {"parse-asternos-urpf", "translate-asternos-urpf"}:
            cmd.add_argument(
                "profile", choices=("asternos-enterprise-v5", "asternos-enterprise-v6")
            )
        if name in {"parse-cisco-epc", "translate-cisco-epc"}:
            cmd.add_argument("profile", choices=("ios-classic-epc", "iosxe-17-epc"))
        if name == "merge":
            cmd.add_argument("running", type=Path)
    netconf_read = commands.add_parser(
        "check-netconf-read", help="Compare a saved NETCONF Ethernet read with a configuration"
    )
    netconf_read.add_argument("platform", choices=PLATFORMS)
    netconf_read.add_argument("input", type=Path)
    for part in ("hello", "request", "reply"):
        netconf_read.add_argument("--" + part, type=Path, required=True)
    nat = commands.add_parser(
        "check-nat",
        help="Check NAT44 on IOS, standalone IOS XE and VyOS, including IOS interface ACLs",
    )
    nat.add_argument("platform", choices=("ios", "iosxe", "vyos"))
    nat.add_argument("input", type=Path)
    nat.add_argument("--flows", type=Path, required=True, help="JSON address selection cases")
    filters = commands.add_parser(
        "check-bgp-filters", help="Test expected route decisions against saved BGP prefix filters"
    )
    from .openconfig_policy import POLICY_PLATFORMS

    filters.add_argument("platform", choices=sorted(POLICY_PLATFORMS))
    filters.add_argument("input", type=Path)
    filters.add_argument("--routes", type=Path, required=True, help="JSON route cases to check")
    filters.add_argument(
        "--sonic-active", type=Path, help="Also compare a scoped SONiC FRR running filter extract"
    )
    cluster = commands.add_parser(
        "check-appqoe",
        help="Compare a managed IOS XE AppQoE controller and its external service nodes",
    )
    cluster.add_argument("input", type=Path, metavar="CONTROLLER")
    cluster.add_argument("nodes", type=Path, nargs="+", metavar="NODE")
    pair = commands.add_parser(
        "check-pair",
        help="Compare NX-OS vPC or ESI, EOS MLAG or ESI, XR mLACP, SONiC MCLAG or managed XE firewall HA peers",
    )
    pair.add_argument("platform", choices=("eos", "nxos", "iosxr", "iosxe_sdwan", "sonic"))
    pair.add_argument("input", type=Path)
    pair.add_argument("peer", type=Path)
    pair.add_argument(
        "--topology", type=Path, help="Expected managed XE RII and tracker mappings in JSON"
    )
    evpn_pair = commands.add_parser(
        "check-evpn-pair",
        help="Compare two EOS leaves intended to share the same isolated VXLAN networks",
    )
    evpn_pair.add_argument("input", type=Path, metavar="LEFT")
    evpn_pair.add_argument("peer", type=Path, metavar="RIGHT")
    campus_pair = commands.add_parser(
        "check-campus-pair",
        help="Check saved classic IOS Campus Fabric border and control-plane configurations",
    )
    campus_pair.add_argument("input", type=Path, metavar="BORDER")
    campus_pair.add_argument("peer", type=Path, metavar="CONTROL")
    forwarding = commands.add_parser(
        "check-eos-l2-forwarding",
        help="Compare EOS forwarding profiles with saved interface detail",
    )
    forwarding.add_argument("input", type=Path, metavar="config")
    forwarding.add_argument(
        "detail", type=Path, help="show l2-protocol forwarding interface detail"
    )
    eos_vrf = commands.add_parser(
        "check-eos-vrf", help="Compare EOS IPv4 links with saved membership and route tables"
    )
    eos_vrf.add_argument("input", type=Path, metavar="config")
    eos_vrf.add_argument("membership", type=Path, help="show vrf | json")
    eos_vrf.add_argument("routing", type=Path, help="show ip route vrf all | json")
    exchange = commands.add_parser(
        "check-extranet",
        help="Compare two Ethernet RIP configurations with an independent agreement",
    )
    exchange.add_argument("agreement", type=Path)
    exchange.add_argument("input", type=Path, metavar="left")
    exchange.add_argument("peer", type=Path, metavar="right")
    for side in ("left", "right"):
        exchange.add_argument(
            f"--{side}-frr",
            type=Path,
            help=f"Separate RIPv2 configuration for the {side} SONiC switch",
        )
    stack = commands.add_parser(
        "audit-stack-priority",
        help="Check a Catalyst stack election plan and optional show switch table offline",
    )
    stack.add_argument("platform", choices=("ios", "iosxe"))
    stack.add_argument("family", choices=("catalyst-3750x", "catalyst-9300"))
    stack.add_argument("input", type=Path)
    stack.add_argument("--readback", type=Path, help="Header and rows from show switch")
    operation = commands.add_parser(
        "audit-operation", help="Check a capture, session or checkpoint command offline"
    )
    operation.add_argument("kind", choices=KINDS)
    operation.add_argument("platform", choices=PROFILES)
    operation.add_argument("input", type=Path)
    operation.add_argument(
        "--config", type=Path, help="Check a VyOS monitor interface against saved configuration"
    )
    template = commands.add_parser(
        "audit-macsec-template", help="Check a marker-only MACsec example offline"
    )
    template.add_argument("template_id", help="Approved fixture ID")
    template.add_argument("input", type=Path)
    macsec = commands.add_parser(
        "check-macsec-pair", help="Compare explicit MACsec settings on two Ethernet ports"
    )
    macsec.add_argument("platform", choices=sorted(MACSEC_PROFILES))
    macsec.add_argument("input", type=Path, metavar="left")
    macsec.add_argument("peer_platform", choices=sorted(MACSEC_PROFILES))
    macsec.add_argument("peer", type=Path, metavar="right")
    sdwan_pair = commands.add_parser(
        "check-sdwan-pair", help="Compare two single-homed managed IOS XE Ethernet L2VPN endpoints"
    )
    sdwan_pair.add_argument("input", type=Path, metavar="left")
    sdwan_pair.add_argument("peer", type=Path, metavar="right")
    sdwan_pair.add_argument("--left-site", type=int, required=True)
    sdwan_pair.add_argument("--right-site", type=int, required=True)
    ethernet = commands.add_parser(
        "check-ethernet-pair", help="Compare explicit Ethernet link settings between two endpoints"
    )
    ethernet.add_argument("platform", choices=PLATFORMS)
    ethernet.add_argument("input", type=Path, metavar="left")
    ethernet.add_argument("peer_platform", choices=PLATFORMS)
    ethernet.add_argument("peer", type=Path, metavar="right")
    ethernet.add_argument("--left-port", help="Exact modeled left interface name")
    ethernet.add_argument("--right-port", help="Exact modeled right interface name")
    for side in ("left", "right"):
        ethernet.add_argument(
            f"--{side}-flowcontrol", type=Path, help=f"Saved {side} Cisco or EOS pause table"
        )
        ethernet.add_argument(
            f"--{side}-flowcontrol-before",
            type=Path,
            help=f"Earlier {side} pause table. Supply both earlier and both later tables to compare counter changes.",
        )
    vpn = commands.add_parser(
        "check-vpn-pair", help="Compare literal import and export route targets for two VRFs"
    )
    vpn.add_argument("platform", choices=sorted(VPN_PROFILES))
    vpn.add_argument("input", type=Path, metavar="left")
    vpn.add_argument("peer_platform", choices=sorted(VPN_PROFILES))
    vpn.add_argument("peer", type=Path, metavar="right")
    vpn.add_argument("--left-vrf", required=True)
    vpn.add_argument("--right-vrf", required=True)
    vpn.add_argument("--family", choices=("ipv4", "ipv6"), default="ipv4")
    vpn.add_argument("--expected", choices=sorted(EXPECTATIONS), required=True)
    fleet = commands.add_parser(
        "check-fleet", help="Compare each candidate and readback listed in an offline manifest"
    )
    fleet.add_argument("input", type=Path, metavar="manifest")
    fleet.add_argument("--require-all-profiles", action="store_true")
    cv = commands.add_parser(
        "check-cybervision", help="Check a Manager Cyber Vision payload with device bindings"
    )
    cv.add_argument("input", type=Path)
    cv.add_argument("--bindings", type=Path)
    cv.add_argument(
        "--context", type=Path, help="Check rugged router, release and monitoring prerequisites"
    )
    split = commands.add_parser(
        "parse-sonic-split", help="Read CONFIG_DB and one file per FRR daemon from a directory"
    )
    split.add_argument("input", type=Path, metavar="directory")
    split_render = commands.add_parser(
        "translate-sonic-split", help="Render coordinated SONiC and FRR files"
    )
    split_render.add_argument("input", type=Path, metavar="model")
    split_render.add_argument("--file", choices=sonic_split.NAMES, help="Print one native file")
    split_check = commands.add_parser(
        "check-sonic-split", help="Compare saved and active SONiC routing files after a restart"
    )
    split_check.add_argument("input", type=Path, metavar="directory")
    split_check.add_argument(
        "--neighbors",
        type=Path,
        help="Check activated unicast peers against saved FRR show bgp neighbors json",
    )
    for option in ("--startup", "--running", "--daemons"):
        split_check.add_argument(option, type=Path, required=True)
    args = cli.parse_args()
    if getattr(args, "vrrp_version", None) == "2":
        args.vrrp_version = 2
    try:
        if args.action == "parse-sonic-split":
            files = sonic_split.read_directory(args.input)
            print(json.dumps(sonic_split.parse(files), indent=2))
            return
        if args.action == "translate-sonic-split":
            with args.input.open("rb") as stream:
                raw = stream.read(2**20 + 1)
            if len(raw) > 2**20:
                raise ConfigError("Oversized SONiC split input")
            files = sonic_split.render(decode_json(raw.decode("utf-8")))
            if args.file is None:
                print(json.dumps(files, indent=2))
            elif args.file in files:
                sys.stdout.write(files[args.file])
            else:
                raise ConfigError("Requested routing file is absent")
            return
        if args.action == "check-sonic-split":
            peers = None
            if args.neighbors is not None:
                with args.neighbors.open("rb") as stream:
                    raw = stream.read(2**24 + 1)
                if len(raw) > 2**24:
                    raise ConfigError("Oversized neighbor input")
                peers = decode_json(raw.decode("utf-8"))
                if not isinstance(peers, dict):
                    raise ConfigError("Expected FRR neighbor data")
            result = sonic_split.check(
                sonic_split.read_directory(args.input),
                startup=sonic_split.read_directory(args.startup),
                running=sonic_split.read_directory(args.running),
                daemons=_read_routing_file(args.daemons),
                neighbors=peers,
            )
            print(json.dumps(result, indent=2))
            if not result["passed_known_checks"]:
                raise SystemExit(1)
            return
        if getattr(args, "isis_instance", None) is not None and not args.openconfig:
            raise ConfigError("--isis-instance requires --openconfig")
        if (
            getattr(args, "vrrp_version", None) is not None
            or getattr(args, "vrrp_group", None) is not None
        ) and not args.openconfig:
            raise ConfigError("VRRP options require --openconfig")
        if getattr(args, "ospf_instance", None) is not None and not args.openconfig:
            raise ConfigError("--ospf-instance requires --openconfig")
        if args.action == "validate" and args.platform and not args.openconfig:
            raise ConfigError("--target requires --openconfig")
        ports = {}
        for pair in getattr(args, "rename_interface", ()):
            if args.action not in _OSPFV3_CONVERSIONS and not args.openconfig:
                raise ConfigError("--rename-interface requires --openconfig")
            if args.action == "validate" and not args.platform:
                raise ConfigError("Supply --target to validate an interface rename")
            source, _, target = pair.partition("=")
            if not source or not target or "=" in target or source in ports:
                raise ConfigError("Use one --rename-interface SOURCE=TARGET per port")
            ports[source] = target
        tables = {}
        for spec in getattr(args, "vrf_table", ()):
            if not args.openconfig or args.platform != "vyos":
                raise ConfigError("--vrf-table requires VyOS and --openconfig")
            name, _, value = spec.partition("=")
            if (
                not name
                or name in tables
                or not value.isascii()
                or not value.isdecimal()
                or len(value) > 10
                or value.startswith("0")
            ):
                raise ConfigError("Use one --vrf-table NAME=ID per VRF")
            tables[name] = int(value)
        if args.action == "check-netconf-read":
            from .netconf_readback import check_readback

            documents = []
            for path in (args.input, args.hello, args.request, args.reply):
                with path.open("rb") as stream:
                    raw = stream.read(1048577)
                if len(raw) > 1048576:
                    raise ConfigError("Oversized NETCONF comparison file")
                documents.append(raw.decode("utf-8"))
            report = check_readback(args.platform, *documents)
            print(json.dumps(report, indent=2))
            if not report["passed"]:
                raise SystemExit(1)
            return
        if args.action == "check-bgp-filters":
            from .bgp_filter_check import check_filters

            with args.routes.open("rb") as stream:
                payload = stream.read(1048577)
            if len(payload) > 1048576:
                raise ConfigError("Oversized route cases file")
            native = parse(args.platform, args.input.read_text(encoding="utf-8"))
            report = check_filters(args.platform, native, decode_json(payload.decode("utf-8")))
            if args.sonic_active is not None:
                from .sonic_bgp_active import compare_active

                if args.platform != "sonic":
                    raise ConfigError("Running filter extracts require SONiC")
                with args.sonic_active.open("rb") as stream:
                    active = stream.read(1048577)
                if len(active) > 1048576:
                    raise ConfigError("Oversized running filter extract")
                checked = compare_active(native, active.decode("utf-8"))
                report["sonic-active"] = checked
                report["passed"] = report["passed"] and checked["matched"]
            print(json.dumps(report, indent=2))
            if not report["passed"]:
                raise SystemExit(1)
            return
        if args.action == "audit-stack-priority":
            from . import stack_audit

            result = stack_audit.audit(
                args.platform,
                args.family,
                stack_audit.read(args.input),
                stack_audit.read(args.readback) if args.readback else None,
            )
            print(json.dumps(result, indent=2))
            if result["comparison"] == "different":
                raise SystemExit(1)
            return
        if args.action == "check-fleet":
            batch = check_fleet(args.input, require_all_profiles=args.require_all_profiles)
            print(json.dumps(asdict(batch), indent=2))
            if not batch.passed_offline_checks:
                raise SystemExit(1)
            return
        if args.action == "audit-operation":
            with args.input.open("rb") as stream:
                source = stream.read(MAX_INPUT + 1)
            print(
                json.dumps(
                    audit_operation(
                        args.kind,
                        args.platform,
                        source.decode("ascii"),
                        configuration=args.config.read_text(encoding="utf-8")
                        if args.config
                        else None,
                    ),
                    indent=2,
                )
            )
            return
        if args.action == "audit-macsec-template":
            from .template_audit import audit_template

            with args.input.open("rb") as stream:
                native = stream.read(16385)
            if len(native) > 16384:
                raise ConfigError("Oversized MACsec template")
            print(json.dumps(audit_template(args.template_id, native.decode("ascii")), indent=2))
            return
        if args.action in {"parse-supermicro-igmp", "translate-supermicro-igmp"}:
            from . import sonic_snooping

            with args.input.open("rb") as stream:
                payload = stream.read(8388609)
            if len(payload) > 8388608:
                raise ConfigError("Oversized SONiC snooping input")
            text = payload.decode("ascii")
            if args.action == "parse-supermicro-igmp":
                print(json.dumps(sonic_snooping.parse(text), indent=2))
            else:
                sys.stdout.write(sonic_snooping.render(decode_json(text)))
            return
        if args.action in {"parse-capture-setup", "translate-capture-setup", "check-capture-setup"}:
            from . import capture_setup

            def read_setup(path):
                with path.open("rb") as stream:
                    payload = stream.read(1048577)
                if len(payload) > 1048576:
                    raise ConfigError("Oversized capture setup")
                return payload.decode("ascii")

            text = read_setup(args.input)
            if args.action == "check-capture-setup":
                result = capture_setup.compare(
                    args.platform, text, *(read_setup(p) for p in args.readbacks)
                )
                print(json.dumps(result, indent=2))
                if not result["matched"]:
                    raise SystemExit(1)
                return
            if args.action == "parse-capture-setup":
                print(json.dumps(capture_setup.parse(args.platform, text), indent=2))
            else:
                sys.stdout.write(capture_setup.render(args.platform, decode_json(text)))
            return
        if args.action in {"parse-cisco-epc", "translate-cisco-epc"}:
            from . import cisco_ethernet_capture as epc

            with args.input.open("rb") as stream:
                payload = stream.read(8193)
            if len(payload) > 8192:
                raise ConfigError("Oversized Cisco EPC example")
            text = payload.decode("ascii")
            classic = args.profile == "ios-classic-epc"
            if args.action == "parse-cisco-epc":
                parse_program = (
                    epc.parse_classic_ios_commands if classic else epc.parse_capture_commands
                )
                flat = {"profile": args.profile, **asdict(parse_program(text.removesuffix("\n")))}
                print(json.dumps(epc.model_to_plan(flat), indent=2))
            else:
                value = decode_json(text)
                flat = (
                    epc.plan_to_model(value)
                    if isinstance(value, dict) and epc.ROOT in value
                    else value
                )
                if not isinstance(flat, dict) or flat.get("profile") != args.profile:
                    raise ConfigError("Cisco EPC profile mismatch")
                render_program = epc.render_classic_ios_plan if classic else epc.render_capture_plan
                sys.stdout.write("\n".join(render_program(flat)) + "\n")
            return
        if args.action in {
            "parse-cnim-storm",
            "translate-cnim-storm",
            "parse-cnim-snooping",
            "translate-cnim-snooping",
        }:
            if args.action.endswith("-snooping"):
                from . import managed_cnim_snooping as cnim

                label = "DHCP snooping"
            else:
                from . import managed_cnim_storm as cnim

                label = "storm-control"

            limit = cnim.MAX_INPUT if args.action.endswith("-snooping") else 2048
            with args.input.open("rb") as stream:
                payload = stream.read(limit + 1)
            if len(payload) > limit:
                raise ConfigError(f"Oversized C-NIM {label} candidate")
            text = payload.decode("ascii")
            try:
                if args.action.startswith("parse-"):
                    candidate = cnim.parse(text)
                    print(json.dumps({cnim.ROOT: candidate}, indent=2))
                else:
                    value = decode_json(text)
                    if not isinstance(value, dict) or set(value) != {cnim.ROOT}:
                        raise cnim.CandidateError("invalid wrapper")
                    sys.stdout.write(cnim.render_candidate(value[cnim.ROOT]))
            except cnim.CandidateError:
                raise ConfigError(f"Invalid C-NIM {label} candidate") from None
            return
        if args.action == "check-sdwan-upgrade":
            from . import sdwan_upgrade

            with args.input.open("rb") as stream:
                payload = stream.read(16385)
            if len(payload) > 16384:
                raise ConfigError("Oversized offline SD-WAN upgrade plan")
            value = decode_json(payload.decode("ascii"))
            plan = (
                sdwan_upgrade.yang_to_model(value)
                if isinstance(value, dict) and sdwan_upgrade.ROOT in value
                else sdwan_upgrade.render_plan(value)
            )
            print(json.dumps({"offline_plan_valid": True, "plan": plan}, indent=2))
            return
        if args.action in {"parse-iosxe-eogre", "translate-iosxe-eogre"}:
            from . import iosxe_eogre

            with args.input.open("rb") as stream:
                payload = stream.read(65537)
            if len(payload) > 65536:
                raise ConfigError("Oversized IOS XE Ethernet over GRE input")
            text = payload.decode("ascii")
            if args.action == "parse-iosxe-eogre":
                print(json.dumps(iosxe_eogre.parse(text), indent=2))
            else:
                sys.stdout.write(iosxe_eogre.render(decode_json(text)))
            return
        if args.action in {
            "parse-vyos-monitor-traffic",
            "translate-vyos-monitor-traffic",
        }:
            from . import vyos_monitor_traffic

            with args.input.open("rb") as stream:
                payload = stream.read(513)
            if len(payload) > 512:
                raise ConfigError("Oversized VyOS monitor traffic input")
            text = payload.decode("ascii")
            if args.action == "parse-vyos-monitor-traffic":
                print(json.dumps(vyos_monitor_traffic.parse(text), indent=2))
            else:
                sys.stdout.write(vyos_monitor_traffic.render(decode_json(text)))
            return
        if args.action == "check-iosxe-eogre":
            from .iosxe_eogre_status import check as check_eogre

            result = check_eogre(
                args.input.read_text(encoding="utf-8"), _read_routing_file(args.status)
            )
            print(json.dumps(result, indent=2))
            if not result["consistent"]:
                raise SystemExit(1)
            return
        if args.action == "check-eos-macsec-status":
            from .eos_macsec_status import check as check_status

            result = check_status(
                *(_read_routing_file(path) for path in (args.input, args.status, args.repeat))
            )
            print(json.dumps(result, indent=2))
            if not result["consistent"]:
                raise SystemExit(1)
            return
        if args.action == "check-eos-ztp":
            with args.input.open("rb") as source, args.status.open("rb") as status:
                result = eos_ztp_host.check_flash(
                    source.read(4097).decode("ascii"), status.read(513).decode("ascii")
                )
            print(json.dumps(result, indent=2))
            if not result["matches"]:
                raise SystemExit(1)
            return
        if args.action == "plan-sonic-ospf6-link":
            from .sonic_frr_link import plan_ospf6_link

            report = plan_ospf6_link(
                _read_routing_file(args.input), _read_routing_file(args.desired), args.interface
            )
            print(json.dumps(report, indent=2))
            return
        if args.action == "check-sonic-frr-link":
            from .sonic_frr_link import check_link

            report = check_link(
                args.protocol,
                _read_routing_file(args.input),
                args.interface,
                _read_routing_file(args.peer),
                args.peer_interface,
            )
            print(json.dumps(report, indent=2))
            if not report["passed_offline_checks"]:
                raise SystemExit(1)
            return
        if args.action in _EIGRP_CONVERSIONS:
            convert = _EIGRP_CONVERSIONS[args.action]
            sys.stdout.write(convert(args.platform, _read_routing_file(args.input)))
            return
        if args.action == "check-sonic-frr-eigrp":
            if args.frr_route is not None and (args.prefix is None or args.routes is None):
                cli.error("--frr-route requires both --prefix and --routes")
            result = sonic_frr_eigrp.check(
                _read_routing_file(args.input),
                _read_routing_file(args.running),
                _read_routing_file(args.neighbors),
                args.expect_neighbor,
                prefix=args.prefix,
                routes=_read_routing_file(args.routes) if args.routes is not None else None,
                frr_route=(
                    _read_routing_file(args.frr_route) if args.frr_route is not None else None
                ),
            )
            print(json.dumps(result, indent=2))
            if not result["matched"]:
                raise SystemExit(1)
            return
        if args.action in _OSPFV3_CONVERSIONS:
            convert = _OSPFV3_CONVERSIONS[args.action]
            sys.stdout.write(convert(_read_routing_file(args.input), interface_map=ports))
            return
        if args.action in _FILE_COMMANDS:
            adapter = _FILE_COMMANDS[args.action]
            text = _read_routing_file(args.input)
            if args.action.startswith("parse-"):
                print(json.dumps(adapter.parse(text), indent=2))
            else:
                sys.stdout.write(adapter.render(decode_json(text)))
            return
        if args.action in {"parse-dell-ptp", "translate-dell-ptp"}:
            from . import sonic_dell_ptp

            with args.input.open("rb") as stream:
                payload = stream.read(65537)
            if len(payload) > 65536:
                raise ConfigError("Oversized Dell Enterprise SONiC PTP input")
            text = payload.decode("ascii")
            if args.action == "parse-dell-ptp":
                print(json.dumps(sonic_dell_ptp.parse(text), indent=2))
            else:
                sys.stdout.write(sonic_dell_ptp.render(decode_json(text)))
            return
        if args.action in {"parse-sonic-dhcp-snooping", "translate-sonic-dhcp-snooping"}:
            from . import sonic_dhcp_snooping as snooping

            with args.input.open("rb") as stream:
                payload = stream.read(65537)
            if len(payload) > 65536:
                raise ConfigError("Oversized enterprise SONiC DHCP snooping input")
            text = payload.decode("ascii")
            if args.action == "parse-sonic-dhcp-snooping":
                print(json.dumps(snooping.parse(text, args.profile), indent=2))
            else:
                checked = snooping.validate(decode_json(text))
                if checked[snooping.ROOT]["profile"] != args.profile:
                    raise ConfigError("Enterprise SONiC DHCP snooping profile mismatch")
                sys.stdout.write(snooping.render(checked))
            return
        if args.action in {
            "parse-asternos-urpf",
            "translate-asternos-urpf",
            "parse-asternos-rip",
            "translate-asternos-rip",
        }:
            if args.action.endswith("-rip"):
                from . import sonic_asternos_rip as asternos

                label = "RIP"
            else:
                from . import sonic_asternos_urpf as asternos

                label = "uRPF"

            with args.input.open("rb") as stream:
                payload = stream.read(65537)
            if len(payload) > 65536:
                raise ConfigError(f"Oversized AsterNOS {label} input")
            text = payload.decode("ascii")
            if args.action.startswith("parse-"):
                print(
                    json.dumps(
                        asternos.parse(text, args.profile),
                        indent=2,
                    )
                )
            else:
                candidate = decode_json(text)
                checked = asternos.validate(candidate)
                if checked[asternos.ROOT]["profile"] != args.profile:
                    raise ConfigError(f"AsterNOS {label} CLI profile does not match model")
                sys.stdout.write(asternos.render(checked))
            return
        if args.action == "check-eos-l2-forwarding":
            from .eos_forwarding_status import check

            result = check(_read_routing_file(args.input), _read_routing_file(args.detail))
            print(json.dumps(result, indent=2))
            if not result["matches"]:
                raise SystemExit(1)
            return
        if args.action in {"parse-eos-session", "translate-eos-session", "audit-eos-session"}:
            from .eos_session import (
                EOSSession,
                audit_eos_session,
                parse_eos_session,
                render_eos_session,
            )

            if args.action == "translate-eos-session":
                data = decode_json(args.input.read_bytes().decode())
                if not isinstance(data, dict) or set(data) != set(EOSSession.__dataclass_fields__):
                    raise ConfigError("Expected the complete EOS session record")
                sys.stdout.write(render_eos_session(EOSSession(**data)))
            elif args.action == "parse-eos-session":
                print(
                    json.dumps(asdict(parse_eos_session(_read_routing_file(args.input))), indent=2)
                )
            else:
                snapshots = (
                    [path.read_bytes() for path in args.snapshots]
                    if args.snapshots
                    else [None, None]
                )
                result = audit_eos_session(
                    _read_routing_file(args.input), baseline=snapshots[0], current=snapshots[1]
                )
                print(json.dumps(result, indent=2))
                if result["running_snapshot"] == "changed":
                    raise SystemExit(1)
            return
        text = args.input.read_bytes().decode()
        if args.action in {"parse-sonic-frr-rip", "translate-sonic-frr-rip"}:
            from . import sonic_frr_rip

            if args.action.startswith("parse-"):
                print(json.dumps(sonic_frr_rip.parse(text), indent=2))
            else:
                sys.stdout.write(sonic_frr_rip.render(decode_json(text)))
            return
        if args.action == "audit-xr-session":
            from .session import audit_xr_session

            print(json.dumps(audit_xr_session(text), indent=2))
            return
        if args.action == "audit-sdwan-session":
            from .sdwan_session import audit_sdwan_session

            print(json.dumps(audit_sdwan_session(text), indent=2))
            return
        if args.action == "audit-controller":
            from .controller import audit as audit_controller

            edge = args.data_edge.read_bytes().decode() if args.data_edge is not None else None
            previous = (
                args.previous_tags.read_bytes().decode() if args.previous_tags is not None else None
            )
            result = audit_controller(text, data_edge=edge, previous_tags=previous)
            print(json.dumps(result, indent=2))
            if result["unresolved"]:
                raise SystemExit(1)
            return
        if args.action == "check-cybervision":
            bindings = args.bindings.read_bytes().decode() if args.bindings else None
            context = None
            if args.context:
                with args.context.open("rb") as stream:
                    payload = stream.read(2049)
                if len(payload) > 2048:
                    raise ConfigError("Oversized Cyber Vision context")
                context = payload.decode("ascii")
            report = check_cybervision(text, bindings, context=context)
            print(json.dumps(report, indent=2))
            if not report["schema-form"]:
                raise SystemExit(1)
            return
        if args.action == "check-eos-vrf":
            result = check_eos_vrf(
                text, args.membership.read_bytes().decode(), args.routing.read_bytes().decode()
            )
            print(json.dumps(asdict(result), indent=2))
            if result.issues:
                raise SystemExit(1)
            return
        if args.action == "check-appqoe":
            from .appqoe_cluster import check_cluster

            if len(args.nodes) > 64:
                raise ConfigError("Too many service nodes")
            result = check_cluster(text, [path.read_bytes().decode() for path in args.nodes])
            print(json.dumps(asdict(result), indent=2))
            if not result.passed_cluster_checks:
                raise SystemExit(1)
            return
        if args.action == "check-extranet":
            result = check_extranet(
                args.agreement.read_bytes().decode(),
                text,
                args.peer.read_bytes().decode(),
                left_frr=args.left_frr.read_bytes().decode() if args.left_frr else None,
                right_frr=args.right_frr.read_bytes().decode() if args.right_frr else None,
            )
            print(json.dumps(asdict(result), indent=2))
            if not result.passed_agreement_checks:
                raise SystemExit(1)
            return
        if args.action in {
            "check-pair",
            "check-campus-pair",
            "check-evpn-pair",
            "check-macsec-pair",
            "check-sdwan-pair",
            "check-ethernet-pair",
            "check-vpn-pair",
        }:
            peer = args.peer.read_bytes().decode()
            if args.action == "check-evpn-pair":
                result = check_evpn_pair(text, peer)
            elif args.action == "check-campus-pair":
                result = check_campus_pair(text, peer)
            elif args.action == "check-pair":
                topology = None
                if args.topology is not None:
                    try:
                        topology = decode_json(args.topology.read_bytes().decode())
                    except ValueError:
                        raise ConfigError("Invalid managed HA inventory") from None
                    if not isinstance(topology, dict):
                        raise ConfigError("Invalid managed HA inventory")
                result = check_pair(args.platform, text, peer, topology=topology)
            elif args.action == "check-sdwan-pair":
                result = check_sdwan_pair(text, peer, args.left_site, args.right_site)
            elif args.action == "check-vpn-pair":
                result = check_vpn_pair(
                    args.platform,
                    text,
                    args.left_vrf,
                    args.peer_platform,
                    peer,
                    args.right_vrf,
                    family=args.family,
                    expected=args.expected,
                )
            elif args.action == "check-ethernet-pair":
                result = check_ethernet_pair(
                    args.platform,
                    text,
                    args.peer_platform,
                    peer,
                    left_port=args.left_port,
                    right_port=args.right_port,
                    **{
                        name: getattr(args, name).read_text(encoding="utf-8")
                        for name in (
                            "left_flowcontrol",
                            "right_flowcontrol",
                            "left_flowcontrol_before",
                            "right_flowcontrol_before",
                        )
                        if getattr(args, name)
                    },
                )
            else:
                result = check_macsec_pair(args.platform, text, args.peer_platform, peer)
            print(json.dumps(asdict(result), indent=2))
            if not result.passed_pair_checks:
                raise SystemExit(1)
            return
        if args.action == "check-device":
            observed = args.readback.read_bytes().decode() if args.readback is not None else None
            report = check_device(
                args.platform,
                text,
                readback=observed,
                implicit_vrfs=tuple(args.implicit_vrf),
                mirror_platform=args.mirror_platform,
            )
            print(json.dumps(asdict(report), indent=2))
            if not report.passed_offline_checks:
                raise SystemExit(1)
            return
        if args.action == "check-sonic-frr-rip":
            from .sonic_rip_check import check_sonic_frr_rip

            report = check_sonic_frr_rip(
                text,
                startup=args.startup.read_bytes().decode(),
                running=args.running.read_bytes().decode(),
                daemons=args.daemons.read_bytes().decode(),
            )
            print(json.dumps(report, indent=2))
            if not report["passed_observation_checks"]:
                raise SystemExit(1)
            return
        if args.action == "check-nat":
            report = check_nat_flows(args.platform, text, args.flows.read_text(encoding="utf-8"))
            print(json.dumps(report, indent=2))
            if not report["passed_known_checks"]:
                raise SystemExit(1)
            return
        if args.action == "check-acl":
            report = check_acl_flows(
                args.platform, text, args.flows.read_text(encoding="utf-8"), args.interface
            )
            print(json.dumps(report, indent=2))
            if not report["passed_known_checks"]:
                raise SystemExit(1)
            return
        if args.action == "check-sonic-acl":
            from .sonic_acl_check import check_sonic_acl

            report = check_sonic_acl(text, args.status.read_text(encoding="utf-8"))
            print(json.dumps(report, indent=2))
            if not report["passed_known_checks"]:
                raise SystemExit(1)
            return
        if args.action in {"check-sonic-ospf", "check-sonic-redirect"}:
            from .sonic_redirect_check import check_sonic_redirect

            result = (
                check_ospf_template(text)
                if args.action == "check-sonic-ospf"
                else check_sonic_redirect(text)
            )
            print(json.dumps(result, indent=2))
            if not result["passed_known_checks"]:
                raise SystemExit(1)
            return
        if args.action in {"audit", "audit-preview"}:
            if args.action == "audit":
                report = audit(args.platform, text)
            elif args.readbacks:
                sdwan, running = args.readbacks
                if sdwan.samefile(running):
                    cli.error("Supply a separate saved file for each configuration view")
                report = audit_readbacks(
                    text, sdwan.read_bytes().decode(), running.read_bytes().decode()
                )
            else:
                report = audit_preview(text)
            print(json.dumps(asdict(report), indent=2))
            if not report.accepted:
                raise SystemExit(1)
            return
        if args.action == "inspect":
            result = [asdict(s) for s in inspect(args.platform, text).statements]
        elif args.action == "parse":
            result = parse(args.platform, text, mirror_platform=args.mirror_platform)
            if args.eos_switchports is not None:
                if not args.openconfig or args.platform != "eos":
                    raise ConfigError("--eos-switchports requires parse eos with --openconfig")
                observed = decode_json(args.eos_switchports.read_text(encoding="utf-8"))
                if not isinstance(observed, dict):
                    raise ConfigError("Expected EOS switchport observations")
                result = to_openconfig(
                    result,
                    platform=args.platform,
                    eos_switchports=observed,
                    vrrp_version=args.vrrp_version,
                )
            elif args.openconfig:
                result = to_openconfig(
                    result,
                    platform=args.platform,
                    vrf_tables=tables or None,
                    vrrp_version=args.vrrp_version,
                )
        elif args.action == "translate":
            data = decode_json(text)
            if args.openconfig:
                data = from_openconfig(
                    data,
                    platform=args.platform,
                    interface_map=ports or None,
                    isis_instance=args.isis_instance,
                    ospf_instance=args.ospf_instance,
                    vrrp_version=args.vrrp_version,
                    vrrp_group=args.vrrp_group,
                    vrf_tables=tables or None,
                )
            if args.vyos_tree:
                from . import vyos_tree

                if args.platform != "vyos":
                    raise ConfigError("--vyos-tree requires a VyOS target")
                sys.stdout.write(vyos_tree.render(data))
            else:
                sys.stdout.write(translate(args.platform, data))
            return
        elif args.action == "merge":
            result = merge(decode_json(text), decode_json(args.running.read_text(encoding="utf-8")))
        elif args.action == "validate" and args.openconfig:
            result = decode_json(text)
            candidate = from_openconfig(
                result,
                platform=args.platform,
                interface_map=ports or None,
                isis_instance=args.isis_instance,
                ospf_instance=args.ospf_instance,
                vrrp_version=args.vrrp_version,
                vrrp_group=args.vrrp_group,
                vrf_tables=tables or None,
            )
            if args.platform:
                translate(args.platform, candidate)
        else:
            result = validate(decode_json(text))
        print(json.dumps(result, indent=2, ensure_ascii=False))
    except (ConfigError, OSError, UnicodeError) as exc:
        if args.action.endswith("-sonic-split"):
            cli.error(
                "Check the SONiC split mode, selected files, interface references and daemon settings"
            )
        if args.action in _EIGRP_CONVERSIONS or args.action.endswith("sonic-frr-eigrp"):
            cli.error(
                "Cannot verify or convert this EIGRP input. Check networks, passive settings and profile."
            )
        if args.action == "check-netconf-read":
            cli.error("Cannot read or validate the saved NETCONF exchange and configuration")
        if args.action == "check-bgp-filters":
            cli.error(
                "Check the route cases, neighbor and both directions of the BGP prefix filters"
            )
        if args.action in {"parse-sonic-frr-rip", "translate-sonic-frr-rip", "check-sonic-frr-rip"}:
            cli.error("Cannot read or validate the separate SONiC FRR RIP configuration")
        if args.action in {
            "parse-sonic-frr-routing",
            "translate-sonic-frr-routing",
            "check-sonic-frr-link",
            "plan-sonic-ospf6-link",
        }:
            cli.error("Cannot read or validate the SONiC FRR routing files or link settings")
        if args.action in {"parse-sonic-frr-bgp", "translate-sonic-frr-bgp"}:
            cli.error("Cannot read or validate the standalone SONiC FRR BGP configuration")
        if args.action == "check-nat":
            cli.error(
                "Cannot check the NAT rules, interfaces, ACLs or flows. Some filters require a live address or port."
            )
        if args.action == "check-acl":
            cli.error("Cannot validate the ACL, traffic examples or requested binding")
        if args.action == "check-sonic-acl":
            cli.error("Cannot compare the SONiC ACL configuration and status sample")
        if args.action == "check-sonic-redirect":
            cli.error("Cannot read or validate the SONiC redirect observation")
        if args.action == "audit-macsec-template":
            cli.error("Cannot read or validate a placeholder-only MACsec template")
        if args.action == "audit-stack-priority":
            cli.error("Cannot validate the requested Catalyst stack plan or table")
        if args.action == "audit-operation":
            cli.error("Cannot read or validate the offline declaration")
        if args.action in {"parse-supermicro-igmp", "translate-supermicro-igmp"}:
            cli.error("Cannot read or validate a Supermicro IGMP snooping input")
        if args.action == "check-iosxe-eogre":
            cli.error("Cannot compare the IOS XE configuration and EoGRE status sample")
        if args.action == "check-eos-macsec-status":
            cli.error("Cannot compare the EOS configuration and MACsec status samples")
        if args.action in {"parse-eos-license", "translate-eos-license"}:
            cli.error("Cannot read or validate an offline EOS license command")
        if args.action in {"parse-eos-ztp", "translate-eos-ztp", "check-eos-ztp"}:
            cli.error("Cannot read or validate the EOS provisioning file")
        if args.action in _OSPFV3_CONVERSIONS:
            cli.error("Cannot convert OSPFv3 input with these interface mappings")
        if args.action in _DISTRIBUTION_COMMANDS:
            cli.error("Cannot read or validate the SONiC distribution input")
        if args.action in {"parse-dell-ptp", "translate-dell-ptp"}:
            cli.error("Cannot read or validate a Dell Enterprise SONiC PTP input")
        if args.action in {"parse-sonic-dhcp-snooping", "translate-sonic-dhcp-snooping"}:
            cli.error("Cannot read or validate an enterprise SONiC DHCP snooping input")
        if args.action in {"parse-asternos-urpf", "translate-asternos-urpf"}:
            cli.error("Cannot read or validate an AsterNOS uRPF input")
        if args.action in {"parse-asternos-rip", "translate-asternos-rip"}:
            cli.error("Cannot read or validate an AsterNOS RIP input")
        if args.action in {"parse-cnim-snooping", "translate-cnim-snooping"}:
            cli.error("Cannot read or validate a bounded C-NIM DHCP snooping candidate")
        if args.action in {"parse-capture-setup", "translate-capture-setup", "check-capture-setup"}:
            cli.error("Cannot read or validate the Cisco capture setup")
        if args.action in {"parse-cisco-epc", "translate-cisco-epc"}:
            cli.error("Cannot read or validate a bounded Cisco EPC example")
        if args.action in {"parse-cnim-storm", "translate-cnim-storm"}:
            cli.error("Cannot read or validate a bounded C-NIM storm-control candidate")
        if args.action in {
            "parse-vyos-monitor-traffic",
            "translate-vyos-monitor-traffic",
        }:
            cli.error("Cannot read or validate the offline VyOS monitor traffic procedure")
        if args.action == "check-sdwan-upgrade":
            cli.error("Cannot read or validate an offline SD-WAN upgrade plan")
        if args.action in {"audit", "audit-preview"}:
            cli.error("Cannot read or audit the configuration input")
        if args.action in {"parse-eos-session", "translate-eos-session", "audit-eos-session"}:
            cli.error("Cannot read or validate the saved EOS session or snapshots")
        if args.action == "audit-xr-session":
            cli.error("Cannot read or validate the saved IOS XR transaction")
        if args.action == "audit-sdwan-session":
            cli.error("Cannot read or validate the saved SD-WAN transaction")
        if args.action == "audit-controller":
            cli.error("Cannot read or validate a Controller policy input")
        if args.action in {
            "check-device",
            "check-pair",
            "check-appqoe",
            "check-extranet",
            "check-eos-vrf",
            "check-eos-l2-forwarding",
            "check-macsec-pair",
            "check-sdwan-pair",
            "check-campus-pair",
            "check-evpn-pair",
            "check-vpn-pair",
            "check-ethernet-pair",
            "check-fleet",
            "check-cybervision",
        }:
            cli.error("Cannot read or validate a device input")
        cli.error(str(exc))
