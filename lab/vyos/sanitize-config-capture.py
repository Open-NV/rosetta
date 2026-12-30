#!/usr/bin/env python3
"""Sanitize literal policy or OSPFv3 campaign readbacks."""

from __future__ import annotations

import hashlib
import json
import re
import shlex
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ISO_NAME = "vyos-2026.12.24-0014-rolling-generic-amd64.iso"
ISO_URL = (
    "https://github.com/vyos/vyos-nightly-build/releases/download/2026.12.24-0014-rolling/"
    + ISO_NAME
)
ISO_SHA256 = "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
PHASES: dict[str, dict[str, Any]] = {
    "policy": {
        "candidate": "policy.set",
        "raw": "policy.raw.txt",
        "fixture": "policy/candidate.set",
        "start": "ROSETTA_POLICY_READBACK_START",
        "end": "ROSETTA_POLICY_READBACK_END",
        "count": 34,
    },
    "ospfv3": {
        "candidate": "ospfv3.set",
        "raw": "ospfv3.raw.txt",
        "fixture": "ospfv3/candidate.set",
        "start": "ROSETTA_OSPFV3_READBACK_START",
        "end": "ROSETTA_OSPFV3_READBACK_END",
        "count": 5,
    },
    "bgpcontrols": {
        "candidate": "bgpcontrols.set",
        "raw": "bgpcontrols.raw.txt",
        "fixture": "bgpcontrols/candidate.set",
        "start": "ROSETTA_BGPCONTROLS_READBACK_START",
        "end": "ROSETTA_BGPCONTROLS_READBACK_END",
        "count": 15,
    },
    "aflimits": {
        "candidate": "aflimits.set",
        "raw": "aflimits.raw.txt",
        "fixture": None,
        "start": "ROSETTA_AFLIMITS_READBACK_START",
        "end": "ROSETTA_AFLIMITS_READBACK_END",
        "count": 6,
        "strict_prefixes": ("set protocols bgp ",),
    },
    "staticpaths": {
        "candidate": "staticpaths.set",
        "sha256": "ebf8ce624fa89ce2f04dbd239ba9af1d9b1433e8a3b39df43634ff29e036c754",
        "raw": "staticpaths.raw.txt",
        "fixture": None,
        "start": "ROSETTA_STATICPATHS_READBACK_START",
        "end": "ROSETTA_STATICPATHS_READBACK_END",
        "count": 31,
        "strict_prefixes": (
            "set interfaces ethernet ",
            "set protocols bfd ",
            "set protocols static ",
            "set vrf ",
        ),
    },
    "largecomm": {
        "candidate": "largecomm.set",
        "raw": "largecomm.raw.txt",
        "fixture": None,
        "start": "ROSETTA_LARGECOMM_READBACK_START",
        "end": "ROSETTA_LARGECOMM_READBACK_END",
        "count": 16,
        "strict_prefixes": (
            "set policy large-community-list ",
            "set policy route-map ",
        ),
    },
    "updates": {
        "candidate": "updates.set",
        "raw": "updates.raw.txt",
        "fixture": None,
        "start": "ROSETTA_UPDATES_READBACK_START",
        "end": "ROSETTA_UPDATES_READBACK_END",
        "count": 2,
        "strict_prefixes": ("set system update-check ",),
    },
    "reststrict": {
        "candidate": "reststrict.set",
        "raw": "reststrict.raw.txt",
        "fixture": None,
        "start": "ROSETTA_RESTSTRICT_READBACK_START",
        "end": "ROSETTA_RESTSTRICT_READBACK_END",
        "count": 1,
        "strict_prefixes": ("set service https ",),
    },
    "restauth": {
        "candidate": "restauth.set",
        "raw": "restauth.raw.txt",
        "query": "show configuration commands | match 'api rest'",
        "fixture": None,
        "start": "ROSETTA_RESTAUTH_READBACK_START",
        "end": "ROSETTA_RESTAUTH_READBACK_END",
        "count": 1,
        "strict_prefixes": ("set service https ",),
    },
    "containerlog": {
        "candidate": "containerlog.set",
        "raw": "containerlog.raw.txt",
        "fixture": None,
        "start": "ROSETTA_CONTAINERLOG_READBACK_START",
        "end": "ROSETTA_CONTAINERLOG_READBACK_END",
        "count": 1,
        "strict_prefixes": ("set container ",),
    },
    "containeridle": {
        "candidate": "containeridle.set",
        "raw": "containeridle.raw.txt",
        "query": "show configuration commands | match 'log-driver'",
        "fixture": None,
        "start": "ROSETTA_CONTAINERIDLE_READBACK_START",
        "end": "ROSETTA_CONTAINERIDLE_READBACK_END",
        "count": 1,
        "strict_prefixes": ("set container ",),
    },
    "containerbridge": {
        "candidate": "containerbridge.set",
        "raw": "containerbridge.raw.txt",
        "query": "show configuration commands | match 'log-driver'",
        "fixture": None,
        "start": "ROSETTA_CONTAINERBRIDGE_READBACK_START",
        "end": "ROSETTA_CONTAINERBRIDGE_READBACK_END",
        "count": 1,
        "strict_prefixes": ("set container ",),
    },
    "ntpptp": {
        "candidate": "ntpptp.set",
        "raw": "ntpptp.raw.txt",
        "fixture": None,
        "start": "ROSETTA_NTPPTP_READBACK_START",
        "end": "ROSETTA_NTPPTP_READBACK_END",
        "count": 4,
        "strict_prefixes": ("set service ntp ",),
    },
    "monitoring": {
        "candidate": "monitoring.set",
        "raw": "monitoring.raw.txt",
        "fixture": "monitoring/candidate.set",
        "start": "ROSETTA_MONITORING_READBACK_START",
        "end": "ROSETTA_MONITORING_READBACK_END",
        "count": 3,
        "strict_prefixes": ("set service monitoring ",),
    },
    "conntrack": {
        "candidate": "conntrack.set",
        "raw": "conntrack.raw.txt",
        "fixture": "conntrack/candidate.set",
        "start": "ROSETTA_CONNTRACK_READBACK_START",
        "end": "ROSETTA_CONNTRACK_READBACK_END",
        "count": 3,
        "strict_prefixes": ("set system conntrack ",),
    },
    "segment": {
        "candidate": "segment.set",
        "raw": "segment.raw.txt",
        "fixture": None,
        "start": "ROSETTA_SEGMENT_READBACK_START",
        "end": "ROSETTA_SEGMENT_READBACK_END",
        "count": 7,
        "strict_prefixes": ("set protocols ", "set interfaces ethernet eth0 "),
    },
    "igp": {
        "candidate": "igp.set",
        "raw": "igp.raw.txt",
        "fixture": "igp/candidate.set",
        "start": "ROSETTA_IGP_READBACK_START",
        "end": "ROSETTA_IGP_READBACK_END",
        "count": 21,
        "strict_prefixes": (
            "set protocols ",
            "set interfaces ethernet eth0 ",
            "set interfaces loopback lo ",
        ),
    },
    "multicast": {
        "candidate": "multicast.set",
        "raw": "multicast.raw.txt",
        "fixture": "multicast/candidate.set",
        "start": "ROSETTA_MULTICAST_READBACK_START",
        "end": "ROSETTA_MULTICAST_READBACK_END",
        "count": 21,
        "strict_prefixes": (
            "set protocols ",
            "set interfaces ethernet eth0 ",
            "set interfaces loopback lo ",
        ),
    },
    "discovery": {
        "candidate": "discovery.set",
        "raw": "discovery.raw.txt",
        "fixture": "discovery/candidate.set",
        "start": "ROSETTA_DISCOVERY_READBACK_START",
        "end": "ROSETTA_DISCOVERY_READBACK_END",
        "count": 11,
        "strict_prefixes": (
            "set protocols ",
            "set service lldp ",
            "set interfaces ethernet eth0 ",
            "set interfaces loopback lo ",
        ),
    },
    "links": {
        "candidate": "links.set",
        "raw": "links.raw.txt",
        "fixture": "links/candidate.set",
        "start": "ROSETTA_LINKS_READBACK_START",
        "end": "ROSETTA_LINKS_READBACK_END",
        "count": 13,
        "strict_prefixes": (
            "set protocols ",
            "set interfaces ethernet eth0 ",
            "set interfaces loopback lo ",
        ),
    },
    "wan": {
        "candidate": "wan.set",
        "raw": "wan.raw.txt",
        "fixture": "wan/candidate.set",
        "start": "ROSETTA_WAN_READBACK_START",
        "end": "ROSETTA_WAN_READBACK_END",
        "count": 11,
        "strict_prefixes": (
            "set protocols ",
            "set interfaces ethernet eth0 ",
            "set interfaces loopback lo ",
        ),
    },
    "access": {
        "candidate": "access.set",
        "raw": "access.raw.txt",
        "fixture": None,
        "start": "ROSETTA_ACCESS_READBACK_START",
        "end": "ROSETTA_ACCESS_READBACK_END",
        "count": 14,
        "strict_prefixes": (
            "set interfaces bridge br10 ",
            "set interfaces ethernet eth0 ",
            "set interfaces ethernet eth1 ",
            "set firewall bridge ",
            "set system sflow ",
        ),
    },
    "pbr": {
        "candidate": "pbr.set",
        "raw": "pbr.raw.txt",
        "fixture": None,
        "start": "ROSETTA_PBR_READBACK_START",
        "end": "ROSETTA_PBR_READBACK_END",
        "count": 12,
        "strict_prefixes": (
            "set interfaces ethernet eth0 ",
            "set policy route ",
            "set policy route6 ",
        ),
    },
    "edge-services": {
        "candidate": "edge-services.set",
        "raw": "edge-services.raw.txt",
        "fixture": None,
        "start": "ROSETTA_EDGE-SERVICES_READBACK_START",
        "end": "ROSETTA_EDGE-SERVICES_READBACK_END",
        "count": 9,
        "strict_prefixes": (
            "set system host-name ",
            "set interfaces ethernet eth0 ",
            "set protocols ospf ",
            "set service dns forwarding ",
        ),
    },
    "webproxy": {
        "candidate": "webproxy.set",
        "raw": "webproxy.raw.txt",
        "fixture": None,
        "start": "ROSETTA_WEBPROXY_READBACK_START",
        "end": "ROSETTA_WEBPROXY_READBACK_END",
        "count": 4,
        "sha256": "b4aa6d783d4c77181d2ec28cc0a3b41d667be843c2a6cc566223fc8ac46e56eb",
        "strict_prefixes": (
            "set interfaces ethernet eth0 ",
            "set service webproxy ",
        ),
    },
    "ipoe": {
        "candidate": "ipoe.set",
        "raw": "ipoe.raw.txt",
        "fixture": None,
        "start": "ROSETTA_IPOE_READBACK_START",
        "end": "ROSETTA_IPOE_READBACK_END",
        "count": 12,
        "sha256": "c1dbd1204eae9b7238b29fffa41a12c59dd244e02c76d9a62d8dcc372a873d42",
        "strict_prefixes": (
            "set interfaces ethernet eth0 ",
            "set service ipoe-server ",
        ),
        "optional_readback": (
            "set service ipoe-server authentication mode local",
            "set service ipoe-server interface eth0 mode l2",
            "set service ipoe-server interface eth0 network shared",
            "set service ipoe-server interface eth0 start-session dhcp",
        ),
        "readback_aliases": ("set service ipoe-server interface eth0",),
    },
    "mgmt": {
        "candidate": "mgmt.set",
        "raw": "mgmt.raw.txt",
        "fixture": None,
        "start": "ROSETTA_MGMT_READBACK_START",
        "end": "ROSETTA_MGMT_READBACK_END",
        "count": 17,
        "strict_prefixes": (
            "set system host-name ",
            "set system ip ",
            "set system ipv6 ",
            "set vrf ",
            "set protocols static ",
            "set interfaces ethernet ",
            "set service ssh ",
            "set service router-advert ",
        ),
    },
    "fabric": {
        "candidate": "fabric.set",
        "raw": "fabric.raw.txt",
        "fixture": "fabric/candidate.set",
        "start": "ROSETTA_FABRIC_READBACK_START",
        "end": "ROSETTA_FABRIC_READBACK_END",
        "count": 11,
        "strict_prefixes": (
            "set interfaces ethernet eth0 ",
            "set interfaces vxlan ",
            "set interfaces bridge ",
            "set protocols bgp system-as ",
            "set protocols bgp address-family l2vpn-evpn ",
        ),
    },
}


def normalize(line: str) -> tuple[str, ...]:
    try:
        return tuple(shlex.split(line))
    except ValueError:
        return ()


def write_private(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")
    path.chmod(0o600)


# Bounded single-NIC trials, each in a separate live session.
EDGE_PHASES = {
    "offload": 7,
    "rings": 3,
    "nat64": 7,
    "cgnat": 9,
    "filter": 12,
    "ipsec": 13,
    "bgppolicy": 26,
    "transit": 17,
}
for label, count in EDGE_PHASES.items():
    PHASES[label] = {
        "candidate": f"{label}.set",
        "raw": f"{label}.raw.txt",
        "fixture": None,
        "start": f"ROSETTA_{label.upper()}_READBACK_START",
        "end": f"ROSETTA_{label.upper()}_READBACK_END",
        "count": count,
        "strict_prefixes": (
            "set system host-name ",
            "set interfaces ethernet ",
            "set firewall ",
            "set nat64 ",
            "set nat ",
            "set vpn ipsec ",
            "set protocols bgp ",
            "set policy ",
        ),
    }


PHASES["transit"]["strict_prefixes"] += ("set interfaces tunnel ", "set protocols nhrp ")
PHASES["v3links"] = {
    "candidate": "v3links.set",
    "raw": "v3links.raw.txt",
    "fixture": None,
    "start": "ROSETTA_V3LINKS_READBACK_START",
    "end": "ROSETTA_V3LINKS_READBACK_END",
    "count": 16,
    "strict_prefixes": (
        "set system host-name ",
        "set interfaces ethernet eth0 ",
        "set interfaces loopback lo ",
        "set protocols ospfv3 ",
    ),
}


def _offload_frame(text, marker):
    rows = [line.strip() for line in text.splitlines() if line.strip()]
    start, end = marker + "BEGIN", marker + "END"
    if rows.count(start) != 1 or rows.count(end) != 1 or rows.index(start) >= rows.index(end):
        return None
    return rows[rows.index(start) + 1 : rows.index(end)]


def nic_features(text, marker):
    """Keep requested driver flags only. Reject partial or ambiguous evidence."""
    rows = _offload_frame(text, marker)
    if (
        not rows
        or rows[0] != "Features for eth0:"
        or sum(row.startswith("Features for ") for row in rows) != 1
    ):
        return None
    keys = {
        "scatter-gather": "sg",
        "tcp-segmentation-offload": "tso",
        "generic-segmentation-offload": "gso",
        "generic-receive-offload": "gro",
    }
    found = {}
    for row in rows[1:]:
        name, _, value = row.partition(":")
        if name not in keys:
            continue
        key = keys[name]
        match = re.fullmatch(r"(on|off)(?: \[(fixed|requested (on|off))\])?", value.strip())
        if key in found or not match:
            return None
        found[key] = {"enabled": match[1] == "on", "fixed": match[2] == "fixed"}
        if match[3]:
            found[key]["requested"] = match[3] == "on"
    return found if set(found) == set(keys.values()) else None


def offload_tables(text, marker):
    """Count only the expected ingress flowtable with an exact device set."""
    rows = _offload_frame(text, marker)
    if not rows:
        return None

    def unique(pairs):
        result = {}
        for k, v in pairs:
            if k in result:
                raise ValueError
            result[k] = v
        return result

    try:
        payload = json.loads("\n".join(rows), object_pairs_hook=unique)
        if not isinstance(payload, dict) or set(payload) != {"nftables"}:
            return None
        items = payload["nftables"]
        if not isinstance(items, list):
            return None
        result = []
        for item in items:
            if not isinstance(item, dict):
                return None
            if set(item) == {"metainfo"}:
                continue
            if set(item) != {"flowtable"} or not isinstance(item["flowtable"], dict):
                return None
            entry = item["flowtable"]
            if (
                entry.get("family") not in {"ip", "ip6"}
                or entry.get("name") != "VYOS_FLOWTABLE_LABFLOW"
                or entry.get("table") != "vyos_filter"
                or type(entry.get("prio")) is not int
                or entry["prio"] != 0
                or entry.get("hook") != "ingress"
                or entry.get("dev") not in ("eth0", ["eth0"])
                or "devices" in entry
            ):
                return None
            result.append(entry["family"])
        return sorted(result) if len(set(result)) == len(result) else None
    except (ValueError, TypeError, KeyError, RecursionError):
        return None


def ring_state(source, marker):
    """Return only complete RX/TX readings from the selected eth0 section."""
    rows = [line.strip() for line in source.splitlines() if line.strip()]
    start, end = marker + "BEGIN", marker + "END"
    if rows.count(start) != 1 or rows.count(end) != 1:
        return None
    body = rows[rows.index(start) + 1 : rows.index(end)]
    headings = ("Ring parameters for eth0:", "Pre-set maximums:", "Current hardware settings:")
    if any(body.count(h) != 1 for h in headings) or tuple(body[:2]) != headings[:2]:
        return None
    split = body.index(headings[-1])
    result = {}
    for section, lines in (("maximum", body[2:split]), ("current", body[split + 1 :])):
        readings = {}
        for line in lines:
            m = re.fullmatch(r"(RX|TX):\s+([0-9]{1,8})", line)
            if m:
                direction, value = m[1].lower(), int(m[2])
                if direction in readings or not value:
                    return None
                readings[direction] = value
            elif line.startswith(("RX:", "TX:")):
                return None
        if set(readings) != {"rx", "tx"}:
            return None
        result[section] = readings
    if any(result["current"][d] > result["maximum"][d] for d in ("rx", "tx")):
        return None
    return result


def management_state(text):
    """Extract bounded operational checks. Never export a route dump or socket list."""
    rows = [line.strip() for line in text.splitlines() if line.strip()]
    offset = 0

    def section(name):
        nonlocal offset
        start, end = name + "BEGIN", name + "END"
        if rows.count(start) != 1 or rows.count(end) != 1:
            raise ValueError(name)
        left, right = rows.index(start), rows.index(end)
        if not offset <= left < right:
            raise ValueError(name)
        offset = right + 1
        return " ".join(rows[left + 1 : right])

    result = {}
    for family, prefix, gateway in (
        ("4", "203.0.113.0/24", "192.0.2.2"),
        ("6", "2001:db8:200::/64", "2001:db8:100::2"),
    ):
        for key in ("RIB", "MAIN"):
            routes = json.loads(section(key + family))
            if not isinstance(routes, list) or any(
                not isinstance(row, dict) or row.get("dst") != prefix for row in routes
            ):
                raise ValueError(key + family)
            if key == "MAIN":
                result["ipv" + family + "_exact_prefix_absent_from_main"] = not routes
            else:
                result["ipv" + family + "_table_1001_next_hop_matched"] = (
                    len(routes) == 1
                    and routes[0].get("gateway") == gateway
                    and routes[0].get("dev") == "eth0"
                    and routes[0].get("type", "unicast") == "unicast"
                )
    for family in ("4", "6"):
        value = section("FWD" + family)
        if value not in {"0", "1"}:
            raise ValueError("FWD" + family)
        result["ipv" + family + "_global_forwarding_disabled"] = value == "0"
    listener = section("SSH4")
    if listener and not re.fullmatch(r"(?:LISTEN\s+\d+\s+\d+\s+\S+:22\s+\S+\s*)+", listener):
        raise ValueError("SSH4")
    result["single_ipv4_listener_on_configured_address"] = bool(
        re.fullmatch(r"LISTEN\s+\d+\s+\d+\s+192\.0\.2\.1(?:%MGMT)?:22\s+\S+", listener)
    )
    return result


def v3_frr_readback(source):
    """Return only exact, correctly scoped lines from the fixed optional FRR probe."""
    first, last = "ROSETTA_V3LINKS_FRR_START", "ROSETTA_V3LINKS_FRR_END"
    if (
        source.count(first) != 1
        or source.count(last) != 1
        or source.index(first) >= source.index(last)
    ):
        return {}
    allowed = {
        "interface eth0": {
            "ipv6 ospf6 " + value
            for value in (
                "area 0.0.0.0",
                "cost 25",
                "priority 0",
                "network broadcast",
                "hello-interval 5",
                "dead-interval 20",
                "retransmit-interval 2",
                "transmit-delay 2",
                "ifmtu 1400",
                "instance-id 7",
            )
        },
        "interface lo": {"ipv6 ospf6 area 0.0.0.0", "ipv6 ospf6 passive"},
        "router ospf6": {"ospf6 router-id 192.0.2.43"},
    }
    scope = None
    found = {}
    for line in source.split(first)[1].split(last)[0].splitlines():
        if not line:
            continue
        if not line[0].isspace():
            scope = line if line in allowed else None
        elif scope and line[1:] in allowed[scope]:
            commands = found.setdefault(scope, [])
            if line[1:] in commands:
                return {}
            commands.append(line[1:])
    return found


def main() -> int:
    if len(sys.argv) != 4:
        print("Usage: sanitize-config-capture.py SCRATCH CAPTURE_DIR PHASE", file=sys.stderr)
        return 2
    scratch_dir = Path(sys.argv[1]).resolve()
    capture_dir = Path(sys.argv[2]).resolve()
    phase = sys.argv[3]
    if phase not in PHASES:
        print("Unsupported VyOS configuration phase.", file=sys.stderr)
        return 2
    spec = PHASES[phase]
    candidate_path = scratch_dir / spec["candidate"]
    raw_path = scratch_dir / spec["raw"]
    if spec["fixture"] is None:
        fixture_path = Path(__file__).parent / f"{phase}/candidate.set"
    else:
        fixture_path = (
            Path(__file__).resolve().parents[2] / "fixtures/captures/vyos" / spec["fixture"]
        )
    if not candidate_path.is_file() or not raw_path.is_file() or raw_path.stat().st_size == 0:
        print("No fresh private configuration transcript was produced.", file=sys.stderr)
        return 1
    if not fixture_path.is_file() or candidate_path.read_bytes() != fixture_path.read_bytes():
        print("The private candidate differs from the literal phase fixture.", file=sys.stderr)
        return 1
    if (
        spec.get("sha256")
        and hashlib.sha256(candidate_path.read_bytes()).hexdigest() != spec["sha256"]
    ):
        print("The private candidate differs from its reviewed digest.", file=sys.stderr)
        return 1
    raw_path.chmod(0o600)
    source = re.sub(
        r"\x1b\[[0-?]*[ -/]*[@-~]", "", raw_path.read_text(encoding="utf-8", errors="replace")
    ).replace("\r", "\n")
    expected = [
        line.strip()
        for line in candidate_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    versions = re.findall(r"(?m)^\s*Version:\s*(.*?)\s*$", source)
    start_marker, end_marker = spec["start"], spec["end"]
    start_count, end_count = source.count(start_marker), source.count(end_marker)
    start_index = source.rfind(start_marker)
    end_index = source.rfind(end_marker)
    show_index = source.rfind("show configuration commands", 0, end_index)
    if (
        versions != ["VyOS 2026.12.24-0014-rolling"]
        or start_count != 1
        or end_count != 1
        or not (start_index < show_index < end_index)
    ):
        print(
            "A complete release-matched configuration readback was not captured.", file=sys.stderr
        )
        return 1

    if "query" in spec:
        window = source[start_index:end_index]
        queries = [
            line[line.index("show configuration commands") :].strip()
            for line in window.splitlines()
            if "show configuration commands" in line
        ]
        if queries != [spec["query"]]:
            print("The bounded readback query did not match the plan.", file=sys.stderr)
            return 1
    optional_readback = {normalize(line) for line in spec.get("optional_readback", ())}
    readback_aliases = {normalize(line) for line in spec.get("readback_aliases", ())}
    allowed = {normalize(line): line for line in expected}
    allowed.update({normalize(line): line for line in spec.get("readback_aliases", ())})
    if (
        len(expected) != spec["count"]
        or len(allowed) != len(expected) + len(readback_aliases)
        or () in allowed
        or not optional_readback <= set(allowed)
    ):
        print("The literal phase allowlist or statement count is invalid.", file=sys.stderr)
        return 1
    # An ISO can declare a bare loopback or generate a MAC. Exclude only
    # unchanged defaults from a bounded initial readback. Never export a MAC.
    boot_defaults = set()
    if phase in {
        "aflimits",
        "staticpaths",
        "largecomm",
        "segment",
        "igp",
        "multicast",
        "discovery",
        "wan",
        "links",
        "access",
        "pbr",
        "fabric",
        "edge-services",
        "webproxy",
        "ipoe",
        "mgmt",
        "v3links",
        "monitoring",
        "ntpptp",
        "updates",
        "reststrict",
        "restauth",
        "containerlog",
        "containerbridge",
        "containeridle",
        "conntrack",
        *EDGE_PHASES,
    }:
        prefix = f"ROSETTA_{phase.upper()}_INITIAL_"
        before, after = prefix + "START", prefix + "END"
        first, last = source.find(before), source.find(after)
        initial_show = source.find("show configuration commands", first, last)
        if (
            source.count(before) != 1
            or source.count(after) != 1
            or not 0 <= first < initial_show < last < start_index
        ):
            print("No bounded initial configuration readback.", file=sys.stderr)
            return 1
        for line in source[initial_show:last].splitlines():
            tokens = normalize(line)
            if phase == "ntpptp" and (
                tokens[:3] == ("set", "service", "ntp")
                or line.strip().startswith("set service ntp ")
            ):
                # The live ISO may already have NTP defaults. Only unchanged
                # defaults outside our transport and selected servers are safe.
                if (
                    len(tokens) < 4
                    or tokens in boot_defaults
                    or tokens[3] == "ptp"
                    or (
                        tokens[3] == "server"
                        and (
                            len(tokens) < 5
                            or tokens[4] in {"192.0.2.123", "192.0.2.124"}
                            or "ptp" in tokens[5:]
                        )
                    )
                ):
                    print("Ambiguous initial NTP transport configuration.", file=sys.stderr)
                    return 1
                boot_defaults.add(tokens)
                continue
            if phase == "staticpaths" and (
                tokens[:2] == ("set", "vrf")
                or tokens[:3] in {("set", "protocols", "static"), ("set", "protocols", "bfd")}
                or tokens[:3] == ("set", "interfaces", "ethernet")
                and tokens != ("set", "interfaces", "ethernet", "eth0")
                and tokens[3:5] != ("eth0", "hw-id")
            ):
                print("Unexpected initial routing or interface setting.", file=sys.stderr)
                return 1
            scoped_prefix = {
                "updates": ("set", "system", "update-check"),
                "restauth": ("set", "service", "https"),
                "reststrict": ("set", "service", "https"),
                "containerbridge": ("set", "container"),
                "containeridle": ("set", "container"),
                "containerlog": ("set", "container"),
                "aflimits": ("set", "protocols", "bgp"),
                "largecomm": ("set", "policy"),
                "monitoring": ("set", "service", "monitoring"),
                "conntrack": ("set", "system", "conntrack"),
                "webproxy": ("set", "service", "webproxy"),
                "ipoe": ("set", "service", "ipoe-server"),
            }.get(phase)
            if scoped_prefix and (
                line.strip().startswith(" ".join(scoped_prefix) + " ")
                or tokens[: len(scoped_prefix)] == scoped_prefix
            ):
                print(f"The candidate overlaps boot {phase} configuration.", file=sys.stderr)
                return 1
            if tokens in allowed:
                print("The candidate overlaps the boot configuration.", file=sys.stderr)
                return 1
            if phase in {"rings", "offload"} and tokens[:3] == ("set", "system", "host-name"):
                # Each of these trials leaves the guest hostname untouched. A single
                # boot default must recur verbatim and never enters the export.
                if len(tokens) != 4 or any(t[:3] == tokens[:3] for t in boot_defaults):
                    return 1
                boot_defaults.add(tokens)
                continue
            allowed_boot_ports = {"eth0", "eth1"} if phase == "access" else {"eth0"}
            if (
                phase
                in {
                    "staticpaths",
                    "segment",
                    "access",
                    "pbr",
                    "fabric",
                    "edge-services",
                    "webproxy",
                    "ipoe",
                    "mgmt",
                    "v3links",
                    *EDGE_PHASES,
                }
                and tokens[:3] == ("set", "interfaces", "ethernet")
                and len(tokens) == 4
                and tokens[3] in allowed_boot_ports
            ):
                if tokens in boot_defaults:
                    return 1
                boot_defaults.add(tokens)
            elif tokens == ("set", "interfaces", "loopback", "lo") and phase in {
                "multicast",
                "discovery",
                "wan",
                "v3links",
            }:
                if tokens in boot_defaults:
                    return 1
                boot_defaults.add(tokens)
            elif (
                tokens[:3] == ("set", "interfaces", "ethernet")
                and len(tokens) == 6
                and tokens[4] == "hw-id"
                and tokens[3] in ({"eth0", "eth1"} if phase == "access" else {"eth0"})
                and re.fullmatch(r"(?i:[0-9a-f]{2}(?::[0-9a-f]{2}){5})", tokens[-1])
            ):
                if any(item[:5] == tokens[:5] for item in boot_defaults):
                    return 1
                boot_defaults.add(tokens)
    observed: dict[tuple[str, ...], str] = {}
    for line in source[show_index:end_index].splitlines():
        canonical = normalize(line)
        if canonical in boot_defaults:
            boot_defaults.remove(canonical)
            continue
        if any(
            line.strip().startswith(prefix)
            or canonical[: len(prefix.split())] == tuple(prefix.split())
            for prefix in spec.get("strict_prefixes", ())
        ):
            if canonical not in allowed:
                print(
                    "Configuration readback contains an unexpected scoped statement.",
                    file=sys.stderr,
                )
                return 1
        if canonical in allowed:
            if canonical in observed or not line.isprintable():
                print(
                    "Configuration readback contains an ambiguous allowed statement.",
                    file=sys.stderr,
                )
                return 1
            observed[canonical] = line.strip()
    # A populated VyOS node replaces its bare boot declaration. Require
    # both exact candidate addresses and the complete scoped readback first.
    bare_eth0 = ("set", "interfaces", "ethernet", "eth0")
    required_readback = set(allowed) - optional_readback - readback_aliases
    populated = (
        phase
        in {
            "staticpaths",
            "segment",
            "pbr",
            "fabric",
            "edge-services",
            "webproxy",
            "mgmt",
            "v3links",
            *EDGE_PHASES,
        }
        and bare_eth0 in boot_defaults
        and required_readback <= observed.keys()
        and observed.keys() <= allowed.keys()
        and sum(tokens[:5] == (*bare_eth0, "address") for tokens in observed)
        == (2 if phase in {"pbr", "mgmt", "bgppolicy", "transit", "staticpaths"} else 1)
    )
    if phase == "ipoe":
        # A populated MAC entry may appear only as its child statements.
        # Require every child of this one synthetic key, including both rates.
        parent = normalize(
            "set service ipoe-server authentication interface eth0 mac 02:00:00:00:00:10"
        )
        children = {
            tokens for tokens in required_readback if tokens[:-2] == parent or tokens[:-3] == parent
        }
        if parent not in required_readback or len(children) != 3:
            print("IPoE candidate is missing its fixed subscriber or rate pair.", file=sys.stderr)
            return 1
        implicit_mac = parent not in observed and children <= observed.keys()
        if implicit_mac:
            required_readback.remove(parent)
        if not required_readback <= observed.keys():
            missing = [
                str(i)
                for i, line in enumerate(expected, 1)
                if normalize(line) in required_readback - observed.keys()
            ]
            print("IPoE missing required candidate lines " + ",".join(missing), file=sys.stderr)
            return 1
        populated = (
            bare_eth0 in boot_defaults
            and required_readback <= observed.keys()
            and observed.keys() <= allowed.keys()
            and sum(tokens[:5] == (*bare_eth0, "address") for tokens in observed) == 1
        )
    if populated:
        boot_defaults.remove(bare_eth0)
    bare_lo = ("set", "interfaces", "loopback", "lo")
    if (
        phase == "v3links"
        and bare_lo in boot_defaults
        and observed.keys() == allowed.keys()
        and (*bare_lo, "address", "2001:db8:3::3/128") in observed
    ):
        boot_defaults.remove(bare_lo)
    if boot_defaults:
        print("The boot interface identity changed.", file=sys.stderr)
        return 1
    if not required_readback <= observed.keys() or observed.keys() - allowed.keys():
        print(
            "Configuration readback is missing a required statement.",
            file=sys.stderr,
        )
        return 1
    if phase == "ipoe":
        interface_defaults = {
            normalize(line) for line in spec["optional_readback"] if "interface eth0 " in line
        }
        if not (readback_aliases | interface_defaults) & observed.keys():
            print(
                "IPoE interface presence is missing from the running configuration.",
                file=sys.stderr,
            )
            return 1

    if phase == "mgmt":
        try:
            kernel = management_state(source[end_index + len(end_marker) :])
        except ValueError as exc:
            message = "invalid JSON" if isinstance(exc, json.JSONDecodeError) else str(exc)
            print("Incomplete management state check", message, file=sys.stderr)
            return 1

    if phase == "offload":
        early = source[last + len(after) : start_index]
        late = source[end_index + len(end_marker) :]
        observations = {
            "eth0_before": nic_features(early, "NIC0"),
            "eth0_after": nic_features(late, "NIC1"),
            "flowtable_families_before": offload_tables(early, "NFT0"),
            "flowtable_families_after": offload_tables(late, "NFT1"),
        }
        if any(value is None for value in observations.values()):
            print("Incomplete offload observations. No export was made.", file=sys.stderr)
            return 1

    capture_dir.mkdir(parents=True, exist_ok=True)
    capture_dir.chmod(0o700)
    write_private(capture_dir / "candidate.set", "\n".join(expected) + "\n")
    write_private(
        capture_dir / "running-readback.set",
        "\n".join(
            [observed[normalize(line)] for line in expected if normalize(line) in observed]
            + [observed[token] for token in readback_aliases if token in observed]
        )
        + "\n",
    )
    write_private(capture_dir / "vyos-iso.sha256", f"{ISO_SHA256}  /inputs/{ISO_NAME}\n")
    write_private(
        capture_dir / "vyos-iso-verification.txt",
        "Minisign signature verification succeeded with the official VyOS rolling key.\n",
    )
    provenance = {
        "guest_version": versions[0],
        "phase": phase,
        "prerequisites": (
            ["eth0", "eth1"]
            if phase == "access"
            else ["eth0"]
            if phase
            in {
                "staticpaths",
                "segment",
                "pbr",
                "fabric",
                "edge-services",
                "webproxy",
                "ipoe",
                "mgmt",
                *EDGE_PHASES,
            }
            else ["eth0", "lo"]
            if phase in {"ospfv3", "igp", "multicast", "discovery", "wan", "links", "v3links"}
            else []
        ),
        "iso_filename": ISO_NAME,
        "iso_url": ISO_URL,
        "iso_sha256": ISO_SHA256,
        "minisign_verified": True,
        "capture_time_utc": datetime.now(timezone.utc).isoformat(),
        "guest_type": "VyOS rolling live ISO under qemu-system-x86_64 TCG",
        "guest_resources": {"vcpus": 1, "memory_mib": 2048},
        "container_limits": {"memory_gib": 3, "cpus": 1, "network": "none"},
        "qemu_network": "internal hub only; no host uplink",
        "persistence": "Live ISO only; configuration was not installed or saved across reboot",
        "commit_readback_confirmed": True,
        "readback_command": spec.get("query", "show configuration commands"),
        "readback_statement_count": len(observed),
        "candidate_statement_count": spec["count"],
        "known_default_omissions": [
            line for line in spec.get("optional_readback", ()) if normalize(line) not in observed
        ],
        "raw_transcript_removed_after_sanitization": True,
    }
    if phase == "staticpaths":
        provenance.update(
            {
                "readback_scope": "Dual-stack Ethernet, static paths, BFD profile and GREEN table. Scoped lines in candidate order.",
                "bare_ethernet_parent_replaced_by_addresses": populated,
                "forwarding_asserted": False,
                "bfd_session_state_asserted": False,
            }
        )
    if phase in EDGE_PHASES and phase not in {"rings", "offload"}:
        provenance.update(
            {
                "readback_scope": "Ethernet, host name and exact firewall or address translation settings in candidate order",
                "host_network_used": False,
                "traffic_generated": False,
                "forwarding_asserted": False,
                "translation_behavior_asserted": False,
                "firewall_behavior_asserted": False,
                "bare_ethernet_parent_replaced_by_addresses": populated,
            }
        )
    if phase == "transit":
        provenance.update(
            {
                "readback_scope": "Host name, dual-stack Ethernet, mGRE, NHRP hub and BGP FlowSpec families",
                "peer_exchange_asserted": False,
                "nhrp_registration_asserted": False,
                "rule_installation_asserted": False,
            }
        )
    if phase == "v3links":
        provenance.update(
            {
                "readback_scope": "Host name, IPv6 Ethernet and loopback addresses, and global OSPFv3 interface tuning",
                "frr_matched_statements": v3_frr_readback(source[end_index:]),
                "candidate_sha256": hashlib.sha256(candidate_path.read_bytes()).hexdigest(),
                "neighbor_adjacency_asserted": False,
                "ipv6_forwarding_asserted": False,
            }
        )
    if phase == "bgppolicy":
        provenance.update(
            {
                "readback_scope": "Host name, one dual-stack Ethernet port, BGP neighbors, AF attachments and local routing policies",
                "peer_exchange_asserted": False,
            }
        )
    if phase in {
        "updates",
        "reststrict",
        "restauth",
        "containerlog",
        "containeridle",
        "containerbridge",
    }:
        provenance.update(
            {
                "readback_scope": {
                    "restauth": "REST strict switch with a temporary guest-local credential.",
                    "containerbridge": "Log driver only. The guest definition was disabled with a reserved image reference.",
                    "containeridle": "Log driver only. The guest definition was disabled with a reserved image reference.",
                    "updates": "Isolated update-check settings with a reserved destination.",
                    "reststrict": "REST strict switch only, without API credentials.",
                    "containerlog": "Log driver on an inert container definition, without an image.",
                }[phase],
                "update_retrieval_tested": False,
                "api_request_tested": False,
                "workload_execution_tested": False,
                "startup_persistence_tested": False,
            }
        )
    if phase == "restauth":
        provenance["prerequisites"] = ["One random in-memory API key, omitted. No API requests."]
    if phase in {"containeridle", "containerbridge"}:
        provenance["prerequisites"] = [
            "set container name lab-placeholder disable",
            "set container name lab-placeholder image 'registry.example.invalid/lab/placeholder:1'",
        ]
    if phase == "containerbridge":
        provenance["prerequisites"].extend(
            [
                "set container network LABNET prefix '192.0.2.0/24'",
                "set container network LABNET type bridge",
                "set container name lab-placeholder network LABNET address '192.0.2.10'",
            ]
        )
    if phase == "ntpptp":
        provenance.update(
            {
                "readback_scope": "Four explicit NTP settings. All unrelated initial NTP statements were retained unchanged and excluded.",
                "native_ptp_asserted": False,
                "clock_synchronization_asserted": False,
                "timestamp_accuracy_asserted": False,
                "peer_reachability_asserted": False,
                "packet_encapsulation_asserted": False,
            }
        )
    if phase == "monitoring":
        provenance.update(
            {
                "readback_scope": "exact three monitoring configuration statements; unrelated configuration discarded",
                "node_exporter_listener_behavior_asserted": False,
                "network_event_delivery_asserted": False,
                "external_collector_contacted": False,
            }
        )
    if phase == "conntrack":
        provenance.update(
            {
                "readback_scope": "exact three system conntrack sizing statements; unrelated configuration discarded",
                "connection_tracking_behavior_asserted": False,
                "test_traffic_generated": False,
                "forwarding_or_capacity_asserted": False,
            }
        )
    if phase == "ipsec":
        provenance.update(
            {
                "readback_scope": "Ethernet, host name and named IKE and ESP proposal groups",
                "peer_configured": False,
                "security_association_asserted": False,
            }
        )
    if phase == "links":
        provenance.update(
            {
                "readback_scope": "Ethernet, IPv4 and IPv6 source validation, MPLS and LDP excluding unchanged boot identity",
                "ldp_adjacency_asserted": False,
                "label_forwarding_asserted": False,
                "source_validation_enforcement_asserted": False,
                "physical_link_detection_asserted": False,
            }
        )
    if phase == "access":
        provenance.update(
            {
                "configured_bridge": "br10",
                "capture_time_utc": datetime.fromtimestamp(
                    raw_path.stat().st_mtime, timezone.utc
                ).isoformat(),
                "qemu_network": "Separate hub IDs 0 and 1 without a host uplink",
                "readback_scope": "Bridge, MAC filter and sFlow statements in candidate order, excluding unchanged boot Ethernet declarations and hardware identities",
                "bridge_packet_filtering_asserted": False,
                "sflow_export_asserted": False,
                "collector_reachability_asserted": False,
            }
        )
    if phase == "pbr":
        provenance.update(
            {
                "readback_scope": "dual-stack source-prefix PBR attached only to eth0, exact candidate statements",
                "traffic_generated": False,
                "routing_tables_created": False,
                "bare_ethernet_parent_replaced_by_addresses": populated,
                "pbr_forwarding_asserted": False,
                "next_hop_reachability_asserted": False,
            }
        )
    if phase == "offload":
        provenance.update(
            {
                "readback_scope": "Exact eth0 address, four packet offloads and software flowtable configuration",
                "candidate_sha256": hashlib.sha256(candidate_path.read_bytes()).hexdigest(),
                **observations,
                "capture_time_utc": datetime.fromtimestamp(
                    raw_path.stat().st_mtime, timezone.utc
                ).isoformat(),
                "requested_flags_inactive_after": sorted(
                    flag
                    for flag, state in observations["eth0_after"].items()
                    if not state["enabled"]
                ),
                "hardware_acceleration_asserted": False,
                "test_traffic_generated": False,
                "flow_enrollment_asserted": False,
                "forwarding_asserted": False,
                "bare_ethernet_parent_replaced_by_addresses": populated,
            }
        )
    if phase == "rings":
        before = ring_state(source[:start_index], "RING0")
        after = ring_state(source[end_index + len(end_marker) :], "RING1")
        provenance.update(
            {
                "readback_scope": "Ethernet /32 and RX/TX ring settings on a single isolated virtio NIC",
                "candidate_sha256": hashlib.sha256(candidate_path.read_bytes()).hexdigest(),
                "source_case": "vyos-rings-virtio-128",
                "source_url": "https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html",
                "ring_observation_before": before,
                "ring_observation_after": after,
                "requested_sizes_observed": None
                if after is None
                else after["current"] == {"rx": 128, "tx": 128},
                "physical_nic_tested": False,
                "traffic_generated": False,
            }
        )
    if phase == "webproxy":
        provenance.update(
            {
                "candidate_sha256": hashlib.sha256(candidate_path.read_bytes()).hexdigest(),
                "readback_scope": "exact Ethernet listener address and bounded webproxy listener/domain statements",
                "traffic_generated": False,
                "proxy_behavior_asserted": False,
                "tls_interception_enabled": False,
                "forwarding_asserted": False,
                "bare_ethernet_parent_replaced_by_addresses": populated,
            }
        )
    if phase == "ipoe":
        provenance.update(
            {
                "candidate_sha256": hashlib.sha256(candidate_path.read_bytes()).hexdigest(),
                "readback_scope": "Ethernet and exact local IPoE pool, gateway, interface and authorized subscriber settings",
                "traffic_generated": False,
                "dhcp_discover_sent": False,
                "session_asserted": False,
                "subscriber_forwarding_asserted": False,
                "known_defaults_may_be_omitted": True,
                "mac_parent_represented_by_children": implicit_mac,
                "interface_presence_read_back": bool(
                    (
                        readback_aliases
                        | {
                            normalize(line)
                            for line in spec["optional_readback"]
                            if "interface eth0 " in line
                        }
                    )
                    & observed.keys()
                ),
                "bare_ethernet_parent_replaced_by_address": populated,
            }
        )
    if phase == "segment":
        provenance.update(
            {
                "candidate_sha256": hashlib.sha256(candidate_path.read_bytes()).hexdigest(),
                "source_case": "vyos-sr-passive-ethernet-prefix",
                "source_url": "https://docs.vyos.io/en/rolling/configuration/protocols/segment-routing.html",
            }
        )
        provenance.update(
            {
                "readback_scope": "Ethernet address, passive IS-IS interface, NET, SRGB, maximum label depth and prefix SID",
                "isis_adjacency_asserted": False,
                "prefix_origination_asserted": False,
                "label_programming_asserted": False,
                "forwarding_asserted": False,
                "traffic_generated": False,
            }
        )
    if phase == "mgmt":
        provenance.update(
            {
                "readback_scope": "management VRF, local SSH listener, dual-stack static route settings and IPv6 router-advertisement configuration",
                "host_network_used": False,
                "traffic_generated": False,
                "ssh_connectivity_asserted": False,
                "kernel_checks": kernel,
                "route_reachability_asserted": False,
                "neighbor_discovery_packet_behavior_asserted": False,
                "router_advertisement_vrf_binding_asserted": False,
                "forwarding_asserted": False,
            }
        )
    if phase == "fabric":
        provenance.update(
            {
                "readback_scope": "fixed VXLAN SVD, bridge membership, and BGP EVPN VNI settings plus one isolated Ethernet underlay address",
                "bgp_session_asserted": False,
                "evpn_route_exchange_asserted": False,
                "vxlan_forwarding_asserted": False,
                "peer_reachability_asserted": False,
            }
        )
    if phase == "wan":
        provenance.update(
            {
                "readback_scope": "Ethernet and RIP families excluding unchanged boot defaults",
                "route_exchange_asserted": False,
                "tag_forwarding_asserted": False,
            }
        )
    if phase == "discovery":
        provenance.update(
            {
                "readback_scope": "LLDP, protocols and Ethernet settings excluding unchanged boot defaults",
                "cdp_exchange_asserted": False,
                "pvlan_isolation_asserted": False,
                "pim_adjacency_asserted": False,
            }
        )
    if phase == "multicast":
        provenance.update(
            {
                "readback_scope": "exact protocols and target interface, unchanged boot identity and bare loopback excluded",
                "multicast_forwarding_asserted": False,
                "rip_adjacency_asserted": False,
            }
        )
    if phase == "igp":
        provenance.update(
            {
                "readback_scope": "exact candidate statements, no unexpected protocol or target-interface changes, unchanged boot hardware identity omitted",
                "bfd_session_state_asserted": False,
                "isis_adjacency_state_asserted": False,
            }
        )
    write_private(capture_dir / "provenance.json", json.dumps(provenance, indent=2) + "\n")
    raw_path.unlink()
    print(f"Saved sanitized {phase} readback for {spec['count']} statements.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
