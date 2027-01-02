#!/usr/bin/env python3
"""Apply an additive, allowlisted cEOS readback campaign to an owned fresh guest."""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any

EOS_DIR = Path(__file__).resolve().parents[1]
if str(EOS_DIR) not in sys.path:
    sys.path.insert(0, str(EOS_DIR))

from cli_session import CLI_ERROR_RE, CliPty  # noqa: E402

DEFAULT_LAB_NAME = "opennv-rosetta-lab"
BATCH_LAB_NAME = DEFAULT_LAB_NAME + "-eos"
LAB_NAME = BATCH_LAB_NAME if os.environ.get("ROSETTA_BATCH_PROFILE") == "eos" else DEFAULT_LAB_NAME
OWNER_LABEL = "lab-eos"
RUN_DEADLINE_SECONDS = 900
COMMAND_TIMEOUT_SECONDS = 30
MAX_UNAVAILABLE_RETRIES = 2
DEFAULT_CASE_SET_ID = "eos-campaign-default-v1"
ROUTING_CASE_SET_PATH = Path(__file__).with_name("routing-cases-v1.json")
ROUTED_VRF_CASE_SET_PATH = Path(__file__).with_name("routed-vrf-v1.json")
DHCP_CLIENT_CASE_SET_PATH = Path(__file__).with_name("dhcp-client-v1.json")
SWITCH_CASE_SET_PATH = Path(__file__).with_name("switch-cases-v1.json")
DHCPV6_CASE_SET_PATH = Path(__file__).with_name("dhcpv6-v1.json")
MAC_AGING_CASE_SET_PATH = Path(__file__).with_name("mac-aging-v1.json")
ROUTE_METRIC_CASE_SET_PATH = Path(__file__).with_name("route-metric-v1.json")


def _steps(*items: tuple[str, str]) -> list[dict[str, str]]:
    return [{"command": command, "mode": mode} for command, mode in items]


CASES: list[dict[str, Any]] = [
    {
        "id": "routing-enable",
        "steps": [
            {"command": "configure", "mode": "global"},
            {"command": "ip routing", "mode": "global", "retries": 6, "retry_delay": 15},
        ],
        "expected": ["ip routing"],
    },
    {
        "id": "vlan-trunk",
        "steps": _steps(
            ("configure", "global"),
            ("vlan 110", "vlan"),
            ("name LAB_CAMPAIGN_110", "vlan"),
            ("exit", "global"),
            ("vlan 120", "vlan"),
            ("name LAB_CAMPAIGN_120", "vlan"),
            ("exit", "global"),
            ("vlan 130", "vlan"),
            ("name LAB_CAMPAIGN_130", "vlan"),
            ("exit", "global"),
            ("vlan 140", "vlan"),
            ("name LAB_CAMPAIGN_140", "vlan"),
            ("exit", "global"),
            ("vlan 150", "vlan"),
            ("name LAB_CAMPAIGN_150", "vlan"),
            ("exit", "global"),
            ("interface Ethernet1", "interface"),
            ("description LAB-CAMPAIGN-TRUNK", "interface"),
            ("switchport mode trunk", "interface"),
            ("switchport trunk native vlan 150", "interface"),
            ("switchport trunk allowed vlan 110,120,130,140,150", "interface"),
        ),
        "expected": [
            "vlan 110",
            "name LAB_CAMPAIGN_110",
            "vlan 120",
            "name LAB_CAMPAIGN_120",
            "vlan 130",
            "name LAB_CAMPAIGN_130",
            "vlan 140",
            "name LAB_CAMPAIGN_140",
            "vlan 150",
            "name LAB_CAMPAIGN_150",
            "interface Ethernet1",
            "description LAB-CAMPAIGN-TRUNK",
            "switchport mode trunk",
            "switchport trunk native vlan 150",
            "switchport trunk allowed vlan 110,120,130,140,150",
        ],
    },
    {
        "id": "svi-ipv4-ipv6",
        "steps": _steps(
            ("configure", "global"),
            ("interface Vlan110", "interface"),
            ("description LAB-CAMPAIGN-IPV4-IPV6", "interface"),
            ("ip address 192.0.2.110/25", "interface"),
            ("ipv6 address 2001:db8:110::1/64", "interface"),
        ),
        "expected": [
            "interface Vlan110",
            "description LAB-CAMPAIGN-IPV4-IPV6",
            "ip address 192.0.2.110/25",
            "ipv6 address 2001:db8:110::1/64",
        ],
    },
    {
        "id": "prefix-route-map",
        "steps": _steps(
            ("configure", "global"),
            ("ip prefix-list CAMPAIGN-V4 seq 10 permit 203.0.113.0/24", "global"),
            ("ipv6 prefix-list CAMPAIGN-V6", "ipv6-pfx"),
            ("seq 10 permit 2001:db8:110::/64", "ipv6-pfx"),
            ("exit", "global"),
            ("route-map CAMPAIGN-POLICY permit 10", "route-map"),
            ("match ip address prefix-list CAMPAIGN-V4", "route-map"),
            ("set local-preference 125", "route-map"),
            ("exit", "global"),
            ("route-map CAMPAIGN-POLICY permit 20", "route-map"),
            ("match ipv6 address prefix-list CAMPAIGN-V6", "route-map"),
            ("exit", "global"),
        ),
        "expected": [
            "ip prefix-list CAMPAIGN-V4 seq 10 permit 203.0.113.0/24",
            "ipv6 prefix-list CAMPAIGN-V6",
            "seq 10 permit 2001:db8:110::/64",
            "route-map CAMPAIGN-POLICY permit 10",
            "match ip address prefix-list CAMPAIGN-V4",
            "set local-preference 125",
            "route-map CAMPAIGN-POLICY permit 20",
            "match ipv6 address prefix-list CAMPAIGN-V6",
        ],
    },
    {
        "id": "standalone-acls",
        "steps": _steps(
            ("configure", "global"),
            ("ip access-list CAMPAIGN-ACL4", "acl4"),
            ("10 permit ip 198.51.100.0/24 any", "acl4"),
            ("exit", "global"),
            ("ipv6 access-list CAMPAIGN-ACL6", "acl6"),
            ("10 permit ipv6 2001:db8:110::/64 any", "acl6"),
            ("exit", "global"),
        ),
        "expected": [
            "ip access-list CAMPAIGN-ACL4",
            "10 permit ip 198.51.100.0/24 any",
            "ipv6 access-list CAMPAIGN-ACL6",
            "10 permit ipv6 2001:db8:110::/64 any",
        ],
    },
    {
        "id": "svi-acl-filters",
        "steps": _steps(
            ("configure", "global"),
            ("interface Vlan110", "interface"),
            ("ip access-group CAMPAIGN-ACL4 in", "interface"),
        ),
        "expected": ["interface Vlan110", "ip access-group CAMPAIGN-ACL4 in"],
    },
    {
        "id": "svi-acl-ipv6",
        "steps": _steps(
            ("configure", "global"),
            ("interface Vlan110", "interface"),
            ("ipv6 access-group CAMPAIGN-ACL6 in", "interface"),
        ),
        "expected": [
            "interface Vlan110",
            "ipv6 access-group CAMPAIGN-ACL6 in",
        ],
    },
    {
        "id": "routed-port-setup",
        "steps": _steps(
            ("configure", "global"),
            ("interface Ethernet2", "interface"),
            ("description LAB-CAMPAIGN-ROUTED-ACL", "interface"),
            ("no switchport", "interface"),
            ("ip address 198.51.100.0/31", "interface"),
            ("ipv6 address 2001:db8:220::1/127", "interface"),
            ("no shutdown", "interface"),
        ),
        "expected": [
            "interface Ethernet2",
            "description LAB-CAMPAIGN-ROUTED-ACL",
            "no switchport",
            "ip address 198.51.100.0/31",
            "ipv6 address 2001:db8:220::1/127",
            "no shutdown",
        ],
    },
    {
        "id": "routed-port-acl-ipv4",
        "steps": _steps(
            ("configure", "global"),
            ("interface Ethernet2", "interface"),
            ("ip access-group CAMPAIGN-ACL4 in", "interface"),
        ),
        "expected": ["interface Ethernet2", "ip access-group CAMPAIGN-ACL4 in"],
    },
    {
        "id": "routed-port-acl-ipv6",
        "steps": _steps(
            ("configure", "global"),
            ("interface Ethernet2", "interface"),
            ("ipv6 access-group CAMPAIGN-ACL6 in", "interface"),
        ),
        "expected": ["interface Ethernet2", "ipv6 access-group CAMPAIGN-ACL6 in"],
    },
    {
        "id": "vrf-isolated-svi",
        "steps": _steps(
            ("configure", "global"),
            ("vrf instance CAMPAIGN-VRF", "vrf"),
            ("exit", "global"),
            ("ip routing vrf CAMPAIGN-VRF", "global"),
            ("interface Vlan120", "interface"),
            ("vrf CAMPAIGN-VRF", "interface"),
            ("ip address 198.51.100.120/24", "interface"),
        ),
        "expected": [
            "vrf instance CAMPAIGN-VRF",
            "ip routing vrf CAMPAIGN-VRF",
            "interface Vlan120",
            "vrf CAMPAIGN-VRF",
            "ip address 198.51.100.120/24",
        ],
    },
    {
        "id": "dhcp-relay-svi",
        "steps": _steps(
            ("configure", "global"),
            ("vrf instance CAMPAIGN-SERVERS", "vrf"),
            ("exit", "global"),
            ("ip routing vrf CAMPAIGN-SERVERS", "global"),
            ("interface Loopback130", "interface"),
            ("vrf CAMPAIGN-SERVERS", "interface"),
            ("ip address 198.51.100.130/32", "interface"),
            ("exit", "global"),
            ("interface Vlan130", "interface"),
            ("ip address 203.0.113.30/25", "interface"),
            (
                "ip helper-address 198.51.100.53 vrf CAMPAIGN-SERVERS source-interface Loopback130",
                "interface",
            ),
        ),
        "expected": [
            "vrf instance CAMPAIGN-SERVERS",
            "ip routing vrf CAMPAIGN-SERVERS",
            "interface Loopback130",
            "vrf CAMPAIGN-SERVERS",
            "ip address 198.51.100.130/32",
            "interface Vlan130",
            "ip address 203.0.113.30/25",
            "ip helper-address 198.51.100.53 vrf CAMPAIGN-SERVERS source-interface Loopback130",
        ],
    },
    {
        "id": "passive-ospf-svi",
        "steps": _steps(
            ("configure", "global"),
            ("router ospf 25", "ospf"),
            ("router-id 192.0.2.140", "ospf"),
            ("passive-interface default", "ospf"),
            ("exit", "global"),
            ("interface Vlan140", "interface"),
            ("ip address 203.0.113.140/25", "interface"),
            ("ip ospf area 0.0.0.0", "interface"),
        ),
        "expected": [
            "router ospf 25",
            "router-id 192.0.2.140",
            "passive-interface default",
            "interface Vlan140",
            "ip address 203.0.113.140/25",
            "ip ospf area 0.0.0.0",
        ],
    },
    {
        "id": "vrrp-svi",
        "steps": _steps(
            ("configure", "global"),
            ("interface Vlan150", "interface"),
            ("ip address 192.0.2.150/25", "interface"),
            ("vrrp 15 ipv4 192.0.2.254", "interface"),
        ),
        "expected": ["interface Vlan150", "ip address 192.0.2.150/25", "vrrp 15 ipv4 192.0.2.254"],
    },
    {
        "id": "community-filter",
        "steps": _steps(
            ("configure", "global"),
            ("ip community-list CAMPAIGN-COMM permit 64512:150", "global"),
            ("route-map CAMPAIGN-MATCH-COMM permit 10", "route-map"),
            ("match community CAMPAIGN-COMM", "route-map"),
            ("set local-preference 150", "route-map"),
        ),
        "expected": [
            "ip community-list CAMPAIGN-COMM permit 64512:150",
            "route-map CAMPAIGN-MATCH-COMM permit 10",
            "match community CAMPAIGN-COMM",
            "set local-preference 150",
        ],
    },
    {
        "id": "as-path-filter",
        "steps": _steps(
            ("configure", "global"),
            ("ip as-path access-list CAMPAIGN-AS permit _64513_ any", "global"),
            ("route-map CAMPAIGN-MATCH-AS permit 10", "route-map"),
            ("match as-path CAMPAIGN-AS", "route-map"),
        ),
        "expected": [
            "ip as-path access-list CAMPAIGN-AS permit _64513_ any",
            "route-map CAMPAIGN-MATCH-AS permit 10",
            "match as-path CAMPAIGN-AS",
        ],
    },
]

MODES = {
    "bmp-east": r"\(config-router-bgp-monitoring-station-EAST\)#",
    "isis-af6": r"\(config-router-isis-af(?:-ipv6(?:-unicast)?)?\)#",
    "bmp-lab": r"\(config-router-bgp-monitoring-station-LAB\)#",
    "exec": r"#",
    "pbr-4-acl": r"\(config-acl-PBRA4\)#",
    "pbr-6-acl": r"\(config-ipv6-acl-PBRA6\)#",
    "pbr-4-class": r"\(config-cmap-(?i:pbr)-PBRC4\)#",
    "pbr-6-class": r"\(config-cmap-(?i:pbr)-PBRC6\)#",
    "pbr-4-policy": r"\(config-pmap-(?:(?i:pbr)-)?PBRP4\)#",
    "pbr-6-policy": r"\(config-pmap-(?:(?i:pbr)-)?PBRP6\)#",
    "pbr-4-action": r"\(config-pmap-c-(?:(?i:pbr)-)?PBRP4-PBRC4\)#",
    "pbr-6-action": r"\(config-pmap-c-(?:(?i:pbr)-)?PBRP6-PBRC6\)#",
    "qos-acl": r"\(config-acl-LAB-QOS-ACL\)#",
    "qos-map": r"\(config-cmap-qos-LAB-CLASS\)#",
    "copp-policy": r"\(config-pmap-(?:copp-)?copp-system-policy\)#",
    "copp-arp": r"\(config-pmap-c-(?:copp-)?copp-system-policy-copp-system-arp\)#",
    "copp-lldp": r"\(config-pmap-c-(?:copp-)?copp-system-policy-copp-system-lldp\)#",
    "copp-bpdu": r"\(config-pmap-c-(?:copp-)?copp-system-policy-copp-system-bpdu\)#",
    "qos-policy": r"\(config-pmap-quality-of-service-LAB-POLICY\)#",
    "qos-class": r"\(config-pmap-c-quality-of-service-LAB-POLICY-LAB-CLASS\)#",
    "rip-partner": r"\(config-router-rip(?:-router-rip)?-vrf-PARTNER\)#",
    "dhcp-server": r"\(config-dhcp-server\)#",
    "dhcp-ipv4": r"\(config-dhcp-subnet-ipv4(?:-range)?\)#",
    "dhcp-ipv6": r"\(config-dhcp-subnet-ipv6(?:-range)?\)#",
    "rpki-cache": r"\(config-(?:router-bgp-)?rpki(?:-cache)?(?:-LAB-RTR)?\)#",
    "flowspec-af": r"\(config-router-bgp-af(?:-flow-spec(?:-ipv[46])?)?\)#",
    "fabric-bgp": r"\(config-router-bgp\)#",
    "fabric-af": r"\(config-router-bgp-af\)#",
    "fabric-dci-vrf": r"\(config-router-bgp-vrf-LAB-DCI\)#",
    "fabric-dci-vrf-af": r"\(config-router-bgp-vrf-LAB-DCI-af\)#",
    "l3vpn-vrf": r"\(config-router-bgp-vrf-ROSETTA-L3VPN\)#",
    "fabric-mac": r"\(config-macvrf-120\)#",
    "fabric-mac130": r"\(config-macvrf-130\)#",
    "fabric-es": r"\(config-evpn-es\)#",
    "rip": r"\(config-router-rip\)#",
    "management-console": r"\(config-mgmt-console\)#",
    "mlag": r"\(config-mlag\)#",
    "management-ssh": r"\(config-mgmt-ssh\)#",
    "mgmt-api-vrf": r"\(config-mgmt-api-http-cmds-vrf(?:-MGMT-LAB)?\)#",
    "mgmt-api": r"\(config-mgmt-api-http-cmds\)#",
    "multicast": r"\(config-router-multicast\)#",
    "multicast-v4": r"\(config-router-multicast-ipv4\)#",
    "pim": r"\(config-router-pim-sparse\)#",
    "pim-v4": r"\(config-router-pim-sparse-ipv4\)#",
    "msdp": r"\(config-router-msdp\)#",
    "msdp-peer": r"\(config-router-msdp-peer-192\.0\.2\.20\)#",
    "isis-sr": r"\(config-router-isis-sr-mpls\)#",
    "ti-lfa": r"\(config-(?:router-)?isis-af(?:-ipv4(?:-unicast)?)?\)#",
    "rsvp": r"\(config-mpls-rsvp\)#",
    "srv6": r"\(config-router-srv6\)#",
    "srv6-vrf": r"\(config-router-srv6-vrf-default\)#",
    "te": r"\(config-te\)#",
    "te-sr": r"\(config-te-sr\)#",
    "te-policy": r"\(config-te-sr-policy\)#",
    "te-path": r"\(config-te-sr-policy-path\)#",
    "te-stack": r"\(config-te-sr-policy-path-(?:segment-list|sl|label-stack|segment(?:-list)?-mpls|stack)\)#",
    "af-link2": r"\(config-router-bgp-af-(?:linkstate|bgp-ls|link-state|ls|link-state-link-state)\)#",
    "te-seglist": r"\(config-te-sr-policy-path-seglist\)#",
    "af-link": r"\(config-router-bgp-af-(?:link-state|ls)\)#",
    "af-srte": r"\(config-router-bgp-af-(?:ipv4-)?srte\)#",
    "pw-mode": r"\(config-mpls-ldp-pw\)#",
    "pw-lab": r"\(config-mpls-ldp-pw-LABPW\)#",
    "patch-wire": r"\(config-patch-LABPATCH-pw-LABPW\)#",
    "vpls-af": r"\(config-router-bgp-af-vpls\)#",
    "patch-panel": r"\(config-patch\)#",
    "patch-lab": r"\(config-patch-LABPATCH\)#",
    "mpls-ldp": r"\(config-mpls-ldp\)#",
    "global": r"\(config\)#",
    "tracking-limits": r"\(config-link-state-ROSETTA\)#",
    "tx-queue-3": r"\(config-if-Et1-(?:txq|tx-queue)-?3\)#",
    "tx-queue-4": r"\(config-if-Et1-(?:txq|tx-queue)-?4\)#",
    "tx-queue": r"\(config-if-Et1-txq-[0-7]\)#",
    "interface": r"\(config-if-[^)]*\)#",
    "vlan": r"\(config-vlan(?:-[^)]*)?\)#",
    "route-map": r"\(config-route-map-[^)]*\)#",
    "vrf": r"\(config-vrf-[^)]*\)#",
    "aaa-tacacs": r"\(config-sg-tacacs\+-LAB-TAC\)#",
    "aaa-radius": r"\(config-sg-radius-LAB-RAD\)#",
    "ospfv3": r"\(config-router-ospf3\)#",
    "ospf": r"\(config-router-ospf[^)]*\)#",
    "isis": r"\(config-router-isis(?:-EOS-ISIS-LAB)?\)#",
    "isis-af": r"\(config-router-isis-af(?:-ipv4(?:-unicast)?)?\)#",
    "ipv6-pfx": r"\(config-ipv6-pfx(?:-[^)]*)?\)#",
    "acl6-neighbors": r"\(config-ipv6-acl-EDGE-DISCOVERY\)#",
    "acl6-host": r"\(config-ipv6-acl-EDGE-TEST\)#",
    "acl6-range": r"\(config-ipv6-acl-EDGE-RANGE\)#",
    "acl6-code": r"\(config-ipv6-acl-EDGE-CODE\)#",
    "acl6-names": r"\(config-ipv6-acl-EDGE-NAMES\)#",
    "acl6-size": r"\(config-ipv6-acl-EDGE-SIZE\)#",
    "std-acl-plan": r"\(config-std-acl-EOS-PLAN-STD-ACL\)#",
    "portable-acl4": r"\(config-acl-WEB4\)#",
    "portable-acl6": r"\(config-ipv6-acl-WEB6\)#",
    "acl4": r"\(config-acl-CAMPAIGN-ACL4\)#",
    "acl4-routing": r"\(config-acl-EOS-NAT44-SOURCES\)#",
    "acl6": r"\(config-ipv6-acl-CAMPAIGN-ACL6\)#",
    "mac-acl": r"\(config-mac-acl-LAB-ACCESS\)#",
    "nat": r"\(config-(?:ip-)?nat-profile-EOS-NAT44-LAB\)#",
}
CONFLICT_TOKENS = (
    "router bgp",
    "CAMPAIGN-",
    "CAMPAIGN_",
    "vlan 110",
    "vlan 120",
    "vlan 130",
    "vlan 140",
    "vlan 150",
)
SHELL_META = re.compile(r"[\n\r;|&<>`$]")


class CampaignError(RuntimeError):
    pass


class StepError(CampaignError):
    def __init__(
        self,
        category: str,
        reason: str | None = None,
        prompt_family: str | None = None,
        prompt_has_target: bool | None = None,
    ):
        self.category = category
        self.reason = reason
        self.prompt_family = prompt_family
        self.prompt_has_target = prompt_has_target
        super().__init__(category)


CLI_REASONS = {
    "not supported on this platform": "unsupported_platform",
    "invalid input": "invalid_input",
    "incomplete command": "incomplete_command",
    "ambiguous command": "ambiguous_command",
    "unavailable command": "unavailable_command",
    "error": "error",
}


def cli_error_reason(response: str) -> str | None:
    error = CLI_ERROR_RE.search(response)
    if error is None:
        return None
    message = error.group(0).strip().lower().removeprefix("%").strip()
    for phrase, reason in CLI_REASONS.items():
        if message.startswith(phrase):
            return reason
    return "error"


def validate_cases(cases: list[dict[str, Any]] = CASES) -> None:
    ids = [case.get("id") for case in cases]
    if any(not isinstance(value, str) or not re.fullmatch(r"[a-z0-9-]+", value) for value in ids):
        raise ValueError("campaign case IDs must be unique kebab-case strings")
    if len(set(ids)) != len(ids):
        raise ValueError("campaign case IDs must be unique kebab-case strings")
    for case in cases:
        if not case.get("steps") or not case.get("expected"):
            raise ValueError("campaign cases need commands and readback allowlists")
        if len(set(case["expected"])) != len(case["expected"]):
            raise ValueError("campaign readback statements must be unique within each case")
        for step in case["steps"]:
            command = step.get("command", "")
            if not isinstance(command, str) or not command.strip() or SHELL_META.search(command):
                raise ValueError("campaign command failed the static-input check")
            if step.get("mode") not in MODES:
                raise ValueError("campaign command has an unsupported prompt mode")
        if any(not isinstance(line, str) or SHELL_META.search(line) for line in case["expected"]):
            raise ValueError("campaign readback allowlist failed the static-input check")


def get_case_set(case_set_id: str) -> tuple[str, list[dict[str, Any]], tuple[str, ...]]:
    if case_set_id == "eos-icmp6-v3":
        _, cases, markers = get_case_set("eos-icmp6-v2")
        cases[0]["expected"] = [
            line.replace(" nd-ns", " neighbor-solicitation").replace(
                " nd-na", " neighbor-advertisement"
            )
            for line in cases[0]["expected"]
        ]
        validate_cases(cases)
        return case_set_id, cases, markers
    if case_set_id == "eos-icmp6-v2":
        # Submit the original numeric rules. The literal check in v1 is kept
        # for replay. This comparison independently looks for named messages.
        _, cases, markers = get_case_set("eos-icmp6-v1")
        labels = {
            "134": "router-advertisement",
            "133": "router-solicitation",
            "135": "nd-ns",
            "136": "nd-na",
            "2": "packet-too-big",
            "128": "echo-request",
            "129": "echo-reply",
            "1 4": "port-unreachable",
        }
        for case in cases:
            if case["id"] not in {"neighbors", "host", "code"}:
                continue
            for i, line in enumerate(case["expected"][1:], 1):
                suffix = next((s for s in labels if line.endswith(" " + s)), None)
                if suffix:
                    case["expected"][i] = line.removesuffix(suffix) + labels[suffix]
        validate_cases(cases)
        return case_set_id, cases, markers
    if case_set_id == "eos-rip-partner-c-v1":
        # Same exact interface bindings as B, with both global maps removed.
        _, cases, markers = get_case_set("eos-rip-partner-b-v1")
        cases = [c for c in cases if not c["id"].startswith("eos-rip-g-")]
        process = cases[-1]
        process["steps"] = [s for s in process["steps"] if "EOS-RIP-G-" not in s["command"]]
        process["expected"] = [s for s in process["expected"] if "EOS-RIP-G-" not in s]
        process["assumption"] = "Apply only the Ethernet1 filters to isolate interface behavior."
        validate_cases(cases)
        return case_set_id, cases, markers
    if case_set_id == "eos-rip-filters-v2":
        # Preserve the rejected literal keyword for replay of trial 1.
        _, cases, markers = get_case_set("eos-rip-filters-v1")
        case = cases[-1]
        command = "distribute-list out route-map EOS-RIP-I-OUT Ethernet1"
        case["id"] = "ethernet-out"
        case["steps"][-1]["command"] = command
        case["expected"] = ["router rip", "   " + command]
        case["assumption"] = "Use the same direct port argument that passed on import."
        validate_cases(cases)
        return case_set_id, cases, markers
    if case_set_id == "eos-span-compact-v1":
        _, cases, _ = get_case_set("eos-mirror-security-v1")
        (case,) = (c for c in cases if c["id"] == "local-span-readback")
        case["expected"] = [
            "monitor session EOS-MIRROR-LAB source Ethernet1 rx",
            "monitor session EOS-MIRROR-LAB destination Ethernet2",
        ]
        validate_cases([case])
        return case_set_id, [case], ("EOS-MIRROR-LAB",)
    if case_set_id == "eos-https-disabled-v1":
        _, cases, _ = get_case_set("eos-mirror-security-v1")
        (case,) = (c for c in cases if c["id"] == "https-client-certificate-shutdown")
        # Disable first. Do not retry or send cleanup input at an unknown prompt.
        steps = case["steps"]
        steps[2], steps[3] = steps[3], steps[2]
        for item in steps:
            item["retries"] = 0
        validate_cases([case])
        return case_set_id, [case], ("management api http-commands",)
    if case_set_id == "eos-mirror-routing-v1":
        _, cases, markers = get_case_set("eos-mirror-security-v1")
        cases = [c for c in cases if c["id"] != "https-client-certificate-shutdown"]
        validate_cases(cases)
        return case_set_id, cases, markers
    if case_set_id == "eos-interconnect-dci-v3":
        # Separate the IPv4 local target from the VRF-wide one. Keep the
        # readback hierarchy strict even if this image normalizes targets.
        _, cases, markers = get_case_set("eos-interconnect-dci-v2")
        case = cases[0]
        case["assumption"] += " Use a distinct IPv4 local target for import and export."
        for step in case["steps"]:
            if step["mode"] == "fabric-dci-vrf-af":
                step["command"] = step["command"].replace("evpn 64512:1000", "evpn 64512:2000")
        case["expected"] = [
            line.replace("evpn 64512:1000", "evpn 64512:2000") for line in case["expected"]
        ]
        validate_cases(cases)
        return case_set_id, cases, markers
    if case_set_id == "eos-interconnect-dci-v2":
        # Wait for the private routing process before selecting BGP. Keep
        # trial 1 replayable, including the prompt mismatch it encountered.
        _, cases, markers = get_case_set("eos-interconnect-dci-v1")
        case = cases[0]
        case["assumption"] += (
            " Enable global routing before entering BGP in the isolated namespace."
        )
        case["steps"].insert(
            1, {"command": "ip routing", "mode": "global", "retries": 6, "retry_delay": 15}
        )
        case["expected"].insert(0, "ip routing")
        validate_cases(cases)
        return case_set_id, cases, markers
    if case_set_id == "eos-esi-v2":
        _, cases, markers = get_case_set("eos-esi-v1")
        # Replay the same command from the segment prompt. Check the resulting
        # prompt and the stored command independently at interface scope.
        actor = next(case for case in cases if case["id"] == "manual-actor-segment")
        actor["steps"][-1]["mode"] = "interface"
        actor["expected"][-1] = "   " + actor["steps"][-1]["command"]
        for value in (0, 65535):
            command = f"designated-forwarder election algorithm preference {value}"
            cases.append(
                {
                    "id": f"forwarder-preference-{value}",
                    "source": "https://www.arista.com/en/um-eos/eos-vxlan-configuration",
                    "assumption": "Replace the preference on the same segment without dont-preempt.",
                    "steps": _steps(
                        ("configure", "global"),
                        ("interface Port-Channel50", "interface"),
                        ("evpn ethernet-segment", "fabric-es"),
                        (command, "fabric-es"),
                    ),
                    "expected": [
                        "interface Port-Channel50",
                        "   evpn ethernet-segment",
                        "      " + command,
                    ],
                }
            )
        validate_cases(cases)
        return case_set_id, cases, markers
    if case_set_id == "eos-fabric-canonical-v1":
        _, cases, markers = get_case_set("eos-fabric-v1")
        # Keep the original input commands and strict readback ancestry.
        # This trial also verifies the VTEP dependency in the flood case.
        for case in cases:
            if case["id"] == "vxlan-vtep":
                case["expected"][:2] = ["vlan 120,130"]
            if case["id"] == "varp-svi":
                case["expected"][1] = "ip virtual-router mac-address 00:1c:73:00:00:01"
            if case["id"] == "vxlan-flood":
                case["expected"][1:1] = [
                    "   vxlan source-interface Loopback20",
                    "   vxlan vlan 130 vni 10130",
                ]
        validate_cases(cases)
        return case_set_id, cases, markers
    if case_set_id in ("eos-pbr-v2", "eos-pbr-numbered-v1"):
        # The input and the readback are distinct. Preserve v1 so older
        # unmatched reports can always be checked against their original plan.
        _, cases, markers = get_case_set("eos-pbr-v1")
        explicit = case_set_id == "eos-pbr-numbered-v1"
        for case in cases:
            replacements = {}
            for step in case["steps"]:
                command = step["command"]
                if command.startswith(("match ", "class ")):
                    number = (20 if command.startswith("match ") else 30) if explicit else 10
                    replacements["   " + command] = f"   {number} {command}"
                    if explicit:
                        step["command"] = f"{number} {command}"
            case["expected"] = [replacements.get(line, line) for line in case["expected"]]
        validate_cases(cases)
        return case_set_id, cases, markers
    if case_set_id == DEFAULT_CASE_SET_ID:
        validate_cases(CASES)
        return DEFAULT_CASE_SET_ID, CASES, ()
    if case_set_id == "eos-routing-native-v1":
        manifest_path = ROUTING_CASE_SET_PATH
    elif case_set_id == "eos-routed-vrf-v1":
        manifest_path = ROUTED_VRF_CASE_SET_PATH
    elif case_set_id == "eos-wired-auth-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("wired-auth-v1.json")
    elif case_set_id == "eos-dhcp-client-v1":
        manifest_path = DHCP_CLIENT_CASE_SET_PATH
    elif case_set_id in {"eos-rip-partner-a-v1", "eos-rip-partner-b-v1", "eos-rip-partner-d-v1"}:
        manifest_path = SWITCH_CASE_SET_PATH.with_name(case_set_id.removeprefix("eos-") + ".json")
    elif case_set_id == "eos-ethernet-policy-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("ethernet-policy-v1.json")
    elif case_set_id == "eos-icmp6-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("icmp6-v1.json")
    elif case_set_id == "eos-standard-acl-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("standard-acl-v1.json")
    elif case_set_id == "eos-ethernet-limits-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("ethernet-limits-v1.json")
    elif case_set_id == "eos-access-edge-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("access-edge-v1.json")
    elif case_set_id == "eos-ethernet-policy-v4":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("ethernet-policy-v4.json")
    elif case_set_id == "eos-ethernet-policy-v3":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("ethernet-policy-v3.json")
    elif case_set_id == "eos-ethernet-policy-v2":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("ethernet-policy-v2.json")
    elif case_set_id == "eos-isis-mt-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("isis-mt-v1.json")
    elif case_set_id in {"eos-gateway-v1", "eos-gateway-v2", "eos-gateway-v3", "eos-isis-peer-v1"}:
        manifest_path = SWITCH_CASE_SET_PATH.with_name(case_set_id[4:] + ".json")
    elif case_set_id == "eos-lacp-minimum-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("lacp-minimum-v1.json")
    elif case_set_id == "eos-lacp-peer-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("lacp-peer-v1.json")
    elif case_set_id == "eos-rip-peer-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("rip-peer-v1.json")
    elif case_set_id == "eos-stp-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("stp-v1.json")
    elif case_set_id == "eos-gtsm-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("gtsm-v1.json")
    elif case_set_id == "eos-copp-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("copp-v1.json")
    elif case_set_id == "eos-counters-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("counters-v1.json")
    elif case_set_id == "eos-mlag-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("mlag-v1.json")
    elif case_set_id == "eos-wan-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("wan-v1.json")
    elif case_set_id == "eos-compat-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("compat-v1.json")
    elif case_set_id == "eos-services-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("services-v1.json")
    elif case_set_id == "eos-multicast-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("multicast-v1.json")
    elif case_set_id == "eos-switch-targets-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("switch-targets-v1.json")
    elif case_set_id == "eos-l2-services-v1":
        manifest_path = SWITCH_CASE_SET_PATH
    elif case_set_id == "eos-link-storm-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("link-storm-v1.json")
    elif case_set_id == "eos-link-retry-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("link-retry-v1.json")
    elif case_set_id == "eos-link-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("link-v1.json")
    elif case_set_id == "eos-link-openconfig-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("link-openconfig-v1.json")
    elif case_set_id == "eos-dcbx-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("dcbx-v1.json")
    elif case_set_id == "eos-pbr-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("pbr-v1.json")
    elif case_set_id == "eos-management-retry-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("management-retry-v1.json")
    elif case_set_id == "eos-management-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("management-v1.json")
    elif case_set_id == "eos-pvlan-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("pvlan-v1.json")
    elif case_set_id == "eos-servers-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("servers-v1.json")
    elif case_set_id == "eos-rip-filters-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("rip-filters-v1.json")
    elif case_set_id == "eos-aaa-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("aaa-v1.json")
    elif case_set_id == "eos-ospfv3-v2":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("ospfv3-v2.json")
    elif case_set_id == "eos-ospfv3-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("ospfv3-v1.json")
    elif case_set_id == "eos-flowspec-v6":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("flowspec-v6.json")
    elif case_set_id == "eos-flowspec-v5":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("flowspec-v5.json")
    elif case_set_id == "eos-flowspec-v4":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("flowspec-v4.json")
    elif case_set_id == "eos-flowspec-v3":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("flowspec-v3.json")
    elif case_set_id == "eos-flowspec-v2":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("flowspec-v2.json")
    elif case_set_id == "eos-flowspec-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("flowspec-v1.json")
    elif case_set_id == "eos-queues-v3":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("queues-v3.json")
    elif case_set_id == "eos-queues-v2":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("queues-v2.json")
    elif case_set_id == "eos-queues-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("queues-v1.json")
    elif case_set_id == "eos-segment-v3":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("segment-v3.json")
    elif case_set_id == "eos-segment-v2":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("segment-v2.json")
    elif case_set_id == "eos-segment-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("segment-v1.json")
    elif case_set_id == "eos-carrier-v4":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("carrier-v4.json")
    elif case_set_id == "eos-carrier-v3":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("carrier-v3.json")
    elif case_set_id == "eos-carrier-v2":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("carrier-v2.json")
    elif case_set_id == "eos-qinq-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("qinq-v1.json")
    elif case_set_id == "eos-carrier-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("carrier-v1.json")
    elif case_set_id == "eos-dhcpv6-server-v2":
        manifest_path = DHCPV6_CASE_SET_PATH.with_name("dhcpv6-v2.json")
    elif case_set_id == "eos-dhcpv6-server-v1":
        manifest_path = DHCPV6_CASE_SET_PATH
    elif case_set_id == "eos-esi-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("esi-v1.json")
    elif case_set_id == "eos-fabric-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("fabric-v1.json")
    elif case_set_id == "eos-access-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("access-v1.json")
    elif case_set_id == "eos-interface-events-v1":
        manifest_path = Path(__file__).with_name("interface-events-v1.json")
    elif case_set_id == "eos-mirror-security-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("mirror-security-v1.json")
    elif case_set_id == "eos-interconnect-dci-v1":
        manifest_path = SWITCH_CASE_SET_PATH.with_name("interconnect-v1.json")
    elif case_set_id == "eos-mac-aging-v1":
        manifest_path = MAC_AGING_CASE_SET_PATH
    elif case_set_id == "eos-route-metric-v1":
        manifest_path = ROUTE_METRIC_CASE_SET_PATH
    elif case_set_id == "eos-pref64-v1":
        manifest_path = Path(__file__).with_name("pref64-v1.json")
    elif case_set_id == "eos-pref64-multi-v1":
        manifest_path = Path(__file__).with_name("pref64-multi-v1.json")
    elif case_set_id == "eos-largecomm-decimal-v1":
        manifest_path = Path(__file__).with_name("largecomm-decimal-v1.json")
    elif case_set_id == "eos-largecomm-v1":
        manifest_path = Path(__file__).with_name("largecomm-v1.json")
    elif case_set_id == "eos-communities-v1":
        manifest_path = Path(__file__).with_name("communities-v1.json")
    elif case_set_id == "eos-prefix-limits-v2":
        manifest_path = Path(__file__).with_name("prefix-limits-v2.json")
    elif case_set_id == "eos-prefix-limits-v1":
        manifest_path = Path(__file__).with_name("prefix-limits-v1.json")
    elif case_set_id == "eos-route-metric-v2":
        manifest_path = ROUTE_METRIC_CASE_SET_PATH.with_name("route-metric-v2.json")
    elif case_set_id == "eos-nat44-static-v1":
        manifest_path = Path(__file__).with_name("nat-static-v1.json")
    else:
        raise ValueError("unknown fixed EOS campaign case set")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        raise ValueError("fixed EOS campaign manifest is unavailable") from None
    if (
        not isinstance(manifest, dict)
        or set(manifest) != {"case_set_id", "platform_scope", "cases", "collision_markers"}
        or manifest["case_set_id"] != case_set_id
        or manifest["platform_scope"] != "Arista EOS documented CLI for a cEOS lab candidate"
        or not isinstance(manifest["cases"], list)
        or not isinstance(manifest["collision_markers"], list)
        or any(
            not isinstance(marker, str) or not marker for marker in manifest["collision_markers"]
        )
    ):
        raise ValueError("fixed EOS campaign manifest failed static validation")
    cases = manifest["cases"]
    validate_cases(cases)
    for case in cases:
        if not isinstance(case.get("source"), str) or not case["source"].startswith(
            ("https://www.arista.com/", "https://labguides.testdrive.arista.com/")
        ):
            raise ValueError("fixed EOS campaign provenance failed static validation")
        if not isinstance(case.get("assumption"), str) or not case["assumption"]:
            raise ValueError("fixed EOS campaign scope failed static validation")
    return case_set_id, cases, tuple(manifest["collision_markers"])


def initial_config_conflict(config: str, markers: tuple[str, ...] = ()) -> str | None:
    lowered = config.lower()
    if re.search(r"(?im)^\s*router\s+bgp\b", config):
        return "pre-existing BGP configuration"
    if re.search(r"(?im)^\s*router\s+isis\b", config):
        return "pre-existing IS-IS configuration"
    if any(token.lower() in lowered for token in CONFLICT_TOKENS[1:]):
        return "pre-existing campaign object or VLAN"
    if any(marker.lower() in lowered for marker in markers):
        return "pre-existing routing campaign object"
    return None


def link_conflicts(config: str, markers: tuple[str, ...]) -> list[int]:
    commands = [line.strip().lower() for line in config.splitlines()]
    return [
        index
        for index, marker in enumerate(markers)
        if any(
            line == marker.strip().lower() or line.startswith(marker.strip().lower() + " ")
            for line in commands
        )
    ]


def _parent_header(line: str) -> bool:
    return bool(
        re.match(
            r"^(?:interface\s+|vlan\s+\d+\b|vrf\s+instance\s+|route-map\s+|"
            r"ip access-list\s+|ipv6 access-list\s+|ipv6 prefix-list\s+|router ospf\s+|"
            r"router isis\s+|management api http-commands\s+|ip nat profile\s+|mpls ldp(?:\s|$))",
            line,
            re.IGNORECASE,
        )
    )


def _global_statement(line: str) -> bool:
    return line in {
        "ip routing",
        "ip dhcp snooping",
        "ip dhcp snooping information option",
        "mpls ip",
    } or line.startswith(
        (
            "lacp system-priority ",
            "port-channel min-links review interval ",
            "hardware counter feature ip ",
            "ip routing vrf ",
            "ip prefix-list ",
            "ip community-list ",
            "ip large-community-list ",
            "ip as-path access-list ",
            "ip dhcp snooping vlan ",
            "ip arp inspection vlan ",
            "mac address-table static ",
            "mac address-table aging-time ",
        )
    )


def expected_scopes(expected: list[str]) -> list[tuple[str | None, str]]:
    scope: str | None = None
    result = []
    for line in expected:
        if _parent_header(line):
            scope = line
            result.append((None, line))
        elif _global_statement(line):
            scope = None
            result.append((None, line))
        else:
            result.append((scope, line))
    return result


def _scoped_lines(lines):
    """Retain full indentation ancestry, including unrecognized intervening headers."""
    stack = []
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        depth = len(raw.expandtabs()) - len(raw.expandtabs().lstrip())
        while stack and stack[-1][0] >= depth:
            stack.pop()
        if line.startswith("!"):
            continue
        stack.append((depth, line))
        yield tuple(command for _, command in stack), raw


def filter_readback(config: str, expected: list[str]) -> tuple[list[str], list[str]]:
    if any(line.startswith("mac address-table aging-time ") for line in expected):
        timers = [
            line for line in config.splitlines() if line.startswith("mac address-table aging-time ")
        ]
        if len(timers) > 1:
            raise CampaignError("Ambiguous global MAC aging time")
    if any(line.startswith(" ") for line in expected):
        scoped = dict(_scoped_lines(expected))
        if len(scoped) != len(expected):
            raise ValueError("Expected individually scoped lines")
        actual = []
        seen = set()
        strict_metric = expected[0].startswith(
            ("route-map EOS-ROUTE-METRIC-LAB ", "route-map EOS-MED-")
        )
        metric_header = " ".join(expected[0].split()[:2]) + " "
        extra_metric = False
        for path, _ in _scoped_lines(config.splitlines()):
            if path in seen:
                raise CampaignError("Ambiguous scoped readback")
            if path in scoped:
                seen.add(path)
                actual.append(scoped.pop(path))
            elif strict_metric and path[0].startswith(metric_header):
                extra_metric = True
        if extra_metric and not scoped:
            raise CampaignError("Additional commands in the fixed metric map")
        return actual, list(scoped.values())

    allowed = expected_scopes(expected)
    present: set[tuple[str | None, str]] = set()
    actual: list[str] = []
    scope: str | None = None
    indent = None
    for raw_line in config.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line == "!":
            if not raw_line[:1].isspace():
                scope = None
            continue
        if raw_line[:1].isspace():
            if scope is None:
                continue
            depth = len(raw_line) - len(raw_line.lstrip())
            if indent is None:
                indent = depth
            if depth != indent:
                continue
            key = (scope, line)
        elif _parent_header(line):
            indent = None
            scope = line
            key = (None, line)
        else:
            scope = None
            key = (None, line)
        if key in allowed and key not in present:
            present.add(key)
            actual.append(line)
    missing = [line for key, line in zip(allowed, expected, strict=True) if key not in present]
    return actual, missing


def new_case_report(case: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": case["id"],
        "expected_readback": list(case["expected"]),
        "commands": [
            {
                "index": index,
                "command": step["command"],
                "mode": step["mode"],
                "status": "not_run",
                "attempts": 0,
            }
            for index, step in enumerate(case["steps"])
        ],
        "cli_status": "not_run",
        "readback": [],
        "missing": [],
    }


def prompt_matches(hostname: str, prompt: str, mode: str) -> bool:
    if mode not in MODES:
        return False
    return re.fullmatch(re.escape(hostname) + MODES[mode] + r"\s*", prompt) is not None


def nat_prompt_classification(hostname: str, prompt: str) -> tuple[str, bool]:
    """Return bounded diagnostics without retaining an unrecognized prompt."""
    target = "EOS-NAT44-LAB"
    if prompt_matches(hostname, prompt, "nat"):
        family = "target_nat_profile"
    elif prompt_matches(hostname, prompt, "global"):
        family = "global_config"
    elif re.fullmatch(re.escape(hostname) + r"\(config-[^()\n]*\)#\s*", prompt):
        family = "other_config"
    elif prompt_matches(hostname, prompt, "exec"):
        family = "privileged_exec"
    else:
        family = "other"
    return family, target in prompt.removeprefix(hostname)


def verify_owned_container(container_id: str) -> None:
    result = subprocess.run(
        [
            "docker",
            "inspect",
            "--format",
            '{{.Name}}|{{.HostConfig.NetworkMode}}|{{ index .Config.Labels "opennv.rosetta.owner" }}|{{.State.Running}}',
            container_id,
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=12,
    )
    if result.returncode or result.stdout.strip() != f"/{LAB_NAME}|none|{OWNER_LABEL}|true":
        raise CampaignError("container ownership, running state, or network boundary did not match")


class CampaignCli:
    def __init__(self, container_id: str, deadline: float):
        self.pty = CliPty(container_id)
        self.deadline = deadline
        self.last_attempts = 0
        try:
            prompt, _ = self.pty.wait_prompt(timeout=90)
            match = re.fullmatch(r"([A-Za-z0-9_.:-]+)#", prompt)
            if not match:
                raise CampaignError("cEOS did not start at privileged EXEC level")
            self.hostname = match.group(1)
        except Exception:
            self.pty.close()
            raise

    def close(self) -> None:
        self.pty.close()

    def command(
        self,
        command: str,
        mode: str,
        retries: int = MAX_UNAVAILABLE_RETRIES,
        retry_delay: int = 3,
    ) -> str:
        if SHELL_META.search(command):
            self.last_attempts = 0
            raise StepError("static_guard")
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            self.last_attempts = 0
            raise StepError("deadline_expired")
        for attempt in range(retries + 1):
            self.last_attempts = attempt + 1
            os.write(self.pty.master, command.encode() + b"\n")
            remaining = self.deadline - time.monotonic()
            if remaining <= 0:
                raise StepError("deadline_expired")
            try:
                prompt, response = self.pty.wait_prompt(
                    timeout=min(COMMAND_TIMEOUT_SECONDS, int(remaining))
                )
            except TimeoutError as exc:
                raise StepError("prompt_timeout") from exc
            error = CLI_ERROR_RE.search(response)
            if mode in {"copp-arp", "copp-lldp", "copp-bpdu"} and not prompt_matches(
                self.hostname, prompt, mode
            ):
                # Identify only explicit errors at the policy prompt. Do not
                # treat a prompt change alone as proof of unsupported syntax.
                if prompt_matches(self.hostname, prompt, "copp-policy"):
                    if error:
                        raise StepError("cli_rejected", cli_error_reason(response))
                    # An unsupported platform leaves the CLI at the policy
                    # prompt. Do not send rate commands in that context.
                    if any(
                        "not supported" in line.lower() and "platform" in line.lower()
                        for line in response.splitlines()
                    ):
                        raise StepError("cli_rejected", "unsupported_platform")
            if error:
                reason = cli_error_reason(response)
                if not prompt_matches(self.hostname, prompt, mode):
                    if mode == "nat":
                        family, has_target = nat_prompt_classification(self.hostname, prompt)
                        if family == "global_config":
                            raise StepError("cli_rejected", reason, family, has_target)
                        raise StepError("unexpected_prompt", None, family, has_target)
                    if (
                        mode in {"tx-queue-3", "tx-queue-4"}
                        and command == f"tx-queue {mode[-1]}"
                        and prompt.rstrip() == self.hostname + "(config-if-Et1)#"
                    ):
                        if reason == "unavailable_command" and attempt < retries:
                            wait = min(retry_delay, max(0, self.deadline - time.monotonic()))
                            if wait <= 0:
                                raise StepError("deadline_expired")
                            time.sleep(wait)
                            continue
                        raise StepError("cli_rejected", reason)
                    if mode in {"patch-lab", "fabric-af"}:
                        raise StepError("unexpected_prompt", reason)
                    raise StepError("unexpected_prompt")
                if reason == "unavailable_command" and attempt < retries:
                    wait = min(retry_delay, max(0, self.deadline - time.monotonic()))
                    if wait <= 0:
                        raise StepError("deadline_expired")
                    time.sleep(wait)
                    continue
                raise StepError("cli_rejected", reason)
            if not prompt_matches(self.hostname, prompt, mode):
                if mode == "nat":
                    family, has_target = nat_prompt_classification(self.hostname, prompt)
                    raise StepError("unexpected_prompt", None, family, has_target)
                raise StepError("unexpected_prompt")
            lines = response.splitlines()
            if lines and lines[0].strip() == command.strip():
                lines = lines[1:]
            if lines and lines[-1].strip() == prompt:
                lines = lines[:-1]
            return "\n".join(lines)
        raise StepError("retry_limit")


def save_report(report: dict[str, Any]) -> Path:
    root = Path(
        os.environ.get(
            "ROSETTA_CACHE_DIR",
            str(Path.home() / "Library" / "Caches" / "opennv-rosetta" / "eos"),
        )
    )
    capture_dir = root / "captures" / "campaign"
    capture_dir.mkdir(parents=True, exist_ok=True)
    capture_dir.chmod(0o700)
    now = dt.datetime.now(dt.timezone.utc)
    report["captured_utc"] = now.isoformat()
    path = capture_dir / (
        "campaign-" + now.strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8] + ".json"
    )
    temporary = path.with_suffix(".json.part")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as output:
        json.dump(report, output, indent=2)
        output.write("\n")
    temporary.replace(path)
    path.chmod(0o600)
    return path


def run_campaign(
    container_id: str, case_set_id: str = DEFAULT_CASE_SET_ID
) -> tuple[int, Path | None]:
    case_set_id, cases, collision_markers = get_case_set(case_set_id)
    verify_owned_container(container_id)
    deadline = time.monotonic() + RUN_DEADLINE_SECONDS
    cli: CampaignCli | None = None
    results: list[dict[str, Any]] = []
    report: dict[str, Any] = {
        "container_name": LAB_NAME,
        "network_mode": "none",
        "case_set_id": case_set_id,
        "campaign_deadline_seconds": RUN_DEADLINE_SECONDS,
        "cases": results,
        "raw_cli_output_retained": False,
    }
    try:
        cli = CampaignCli(container_id, deadline)
        cli.command("terminal length 0", "exec", retries=0)
        initial_config = cli.command("show running-config", "exec", retries=0)
        if case_set_id in {"eos-link-v1", "eos-link-retry-v1", "eos-link-storm-v1"}:
            # A factory "no mpls ip" is distinct from a configured "mpls ip".
            # Never persist the underlying CLI text, even on collision.
            conflict = initial_config_conflict(initial_config)
            matches = link_conflicts(initial_config, collision_markers)
            if matches:
                raise CampaignError("link preflight collision at marker indices " + str(matches))
        else:
            conflict = initial_config_conflict(initial_config, collision_markers)
        if conflict:
            raise CampaignError(conflict)

        # EOS can coalesce snooping VLAN selections across cases. Match
        # each target immediately after its own CLI session and discard
        # the rest of the response before moving to the next case.
        per_case = case_set_id in {
            "eos-nat44-static-v1",
            "eos-mirror-security-v1",
            "eos-https-disabled-v1",
            "eos-span-compact-v1",
            "eos-mirror-routing-v1",
            "eos-multicast-v1",
            "eos-services-v1",
            "eos-compat-v1",
            "eos-wan-v1",
            "eos-stp-v1",
            "eos-mlag-v1",
            "eos-counters-v1",
            "eos-gtsm-v1",
            "eos-copp-v1",
            "eos-gateway-v1",
            "eos-gateway-v2",
            "eos-gateway-v3",
            "eos-isis-peer-v1",
            "eos-lacp-peer-v1",
            "eos-lacp-minimum-v1",
            "eos-isis-mt-v1",
            "eos-ethernet-policy-v1",
            "eos-icmp6-v1",
            "eos-icmp6-v2",
            "eos-icmp6-v3",
            "eos-standard-acl-v1",
            "eos-access-edge-v1",
            "eos-ethernet-limits-v1",
            "eos-ethernet-policy-v4",
            "eos-ethernet-policy-v3",
            "eos-ethernet-policy-v2",
            "eos-rip-peer-v1",
            "eos-l2-services-v1",
            "eos-switch-targets-v1",
            "eos-mac-aging-v1",
            "eos-interconnect-dci-v1",
            "eos-routed-vrf-v1",
            "eos-dhcp-client-v1",
            "eos-wired-auth-v1",
            "eos-pref64-multi-v1",
            "eos-largecomm-v1",
            "eos-largecomm-decimal-v1",
            "eos-interconnect-dci-v2",
            "eos-interconnect-dci-v3",
            "eos-link-v1",
            "eos-link-retry-v1",
            "eos-link-storm-v1",
            "eos-pbr-v1",
            "eos-pbr-v2",
            "eos-pbr-numbered-v1",
            "eos-management-v1",
            "eos-management-retry-v1",
            "eos-pvlan-v1",
            "eos-servers-v1",
            "eos-dhcpv6-server-v1",
            "eos-segment-v1",
            "eos-segment-v2",
            "eos-rip-filters-v1",
            "eos-rip-filters-v2",
            "eos-aaa-v1",
            "eos-ospfv3-v2",
            "eos-ospfv3-v1",
            "eos-flowspec-v6",
            "eos-flowspec-v5",
            "eos-flowspec-v4",
            "eos-flowspec-v3",
            "eos-flowspec-v2",
            "eos-flowspec-v1",
            "eos-queues-v3",
            "eos-queues-v2",
            "eos-queues-v1",
            "eos-segment-v3",
            "eos-carrier-v1",
            "eos-dhcpv6-server-v2",
            "eos-fabric-v1",
            "eos-fabric-canonical-v1",
            "eos-esi-v1",
            "eos-esi-v2",
            "eos-access-v1",
            "eos-interface-events-v1",
        }
        for case in cases:
            result = new_case_report(case)
            results.append(result)
            failed_step = None
            try:
                for index, step in enumerate(case["steps"]):
                    command_record = result["commands"][index]
                    try:
                        cli.command(
                            step["command"],
                            step["mode"],
                            retries=step.get("retries", MAX_UNAVAILABLE_RETRIES),
                            retry_delay=step.get("retry_delay", 3),
                        )
                    except StepError as exc:
                        failed_step = index
                        command_record["status"] = exc.category
                        command_record["attempts"] = cli.last_attempts
                        result["cli_status"] = exc.category
                        result["failed_command_index"] = index
                        result["failed_command"] = step["command"]
                        result["failure_category"] = exc.category
                        if exc.reason is not None:
                            command_record["cli_reason"] = exc.reason
                        if exc.prompt_family is not None:
                            result["prompt_family"] = exc.prompt_family
                            result["prompt_has_target"] = exc.prompt_has_target
                        if case["id"] == "https-client-certificate-shutdown":
                            raise CampaignError(
                                "stopped at unconfirmed management API step"
                            ) from exc
                        break
                    command_record["status"] = "accepted"
                    command_record["attempts"] = cli.last_attempts
                if failed_step is None:
                    result["cli_status"] = "accepted"
                end_record = {
                    "index": len(case["steps"]),
                    "command": "end",
                    "mode": "exec",
                    "status": "not_run",
                    "attempts": 0,
                }
                result["commands"].append(end_record)
                try:
                    cli.command("end", "exec", retries=0)
                    end_record["status"] = "accepted"
                    end_record["attempts"] = cli.last_attempts
                except StepError as exc:
                    end_record["status"] = exc.category
                    end_record["attempts"] = cli.last_attempts
                    raise CampaignError(
                        "could not return CLI to privileged EXEC after a case"
                    ) from exc
            except CampaignError:
                raise

            if per_case:
                config = cli.command("show running-config", "exec", retries=0)
                if case_set_id == "eos-interconnect-dci-v3":
                    # Counts only. Understand formatting differences without
                    # recording unrelated CLI output or relaxing the manifest.
                    paths = [
                        p
                        for p, _ in _scoped_lines(config.splitlines())
                        if p[:2] == ("router bgp 64512", "vrf LAB-DCI")
                        and p[-1].startswith("route-target ")
                    ]
                    print(
                        "DCI target lines at VRF, IPv4 and other scopes:",
                        sum(len(p) == 3 for p in paths),
                        sum(len(p) == 4 and p[2] == "address-family ipv4" for p in paths),
                        sum(len(p) > 3 and p[2] != "address-family ipv4" for p in paths),
                    )
                result["readback"], result["missing"] = filter_readback(config, case["expected"])

        if not per_case:
            running = cli.command("show running-config", "exec", retries=0)
        for result, case in zip(results, cases, strict=True):
            if per_case:
                actual, missing = result["readback"], result["missing"]
            else:
                actual, missing = filter_readback(running, case["expected"])
            result["readback"] = actual
            result["missing"] = missing
            if result["cli_status"] == "accepted" and missing:
                result["status"] = "readback_mismatch"
            elif result["cli_status"] == "cli_rejected":
                result["status"] = "cli_rejected"
            elif result["cli_status"] == "unexpected_prompt":
                result["status"] = "prompt_mismatch"
            elif result["cli_status"] == "prompt_timeout":
                result["status"] = "prompt_timeout"
            elif result["cli_status"] != "accepted":
                result["status"] = "command_failure"
            else:
                result["status"] = "passed"
        report["overall_status"] = (
            "passed" if all(result["status"] == "passed" for result in results) else "mismatches"
        )
        path = save_report(report)
        print(
            f"campaign_cases={len(results)} passed={sum(r['status'] == 'passed' for r in results)} failed={sum(r['status'] != 'passed' for r in results)}"
        )
        print(f"sanitized_campaign_report={path}")
        return (0 if report["overall_status"] == "passed" else 1), path
    except (CampaignError, OSError, subprocess.SubprocessError) as exc:
        report["overall_status"] = "preflight_or_session_failure"
        report["failure"] = str(exc) if isinstance(exc, CampaignError) else type(exc).__name__
        if results:
            for result in results:
                if result["cli_status"] == "not_run":
                    result["status"] = "not_run"
        try:
            path = save_report(report)
        except Exception:
            path = None
        detail = report["failure"]
        print(f"EOS campaign stopped: {detail}", file=sys.stderr)
        if path:
            print(f"sanitized_campaign_report={path}", file=sys.stderr)
        return 1, path
    finally:
        if cli is not None:
            cli.close()


def main() -> int:
    if len(sys.argv) not in (2, 3):
        print(
            "Usage: python3 lab/eos/campaign/run.py OWNED_CONTAINER_ID [FIXED_CASE_SET_ID]",
            file=sys.stderr,
        )
        return 2
    try:
        case_set_id = sys.argv[2] if len(sys.argv) == 3 else DEFAULT_CASE_SET_ID
        return run_campaign(sys.argv[1], case_set_id)[0]
    except (CampaignError, OSError, subprocess.SubprocessError) as exc:
        detail = str(exc) if isinstance(exc, CampaignError) else type(exc).__name__
        print(f"EOS campaign refused: {detail}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
