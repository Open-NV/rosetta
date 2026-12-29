"""Bounded offline scale checks. Run one generated document at a time."""

from __future__ import annotations

import argparse
import json
import platform as host
from ipaddress import IPv4Address, IPv6Address
from time import perf_counter

from opennv_rosetta import ROOT, ConfigError, parse, translate

NESTED = {"nexus-peers": "nxos", "xr-peers": "iosxr"}
PROFILES = {
    **NESTED,
    "managed-host-tags": "iosxe_sdwan",
    "managed-policers": "iosxe_sdwan",
    "nxos-link-state": "nxos",
    "xr-link-state": "iosxr",
    "vyos-link-state": "vyos",
    "iosxe-explicit-paths": "iosxe",
    "eos-rip-networks": "eos",
    "eos-gtsm": "eos",
    "iosxe-peer-controls": "iosxe",
    "iosxe-rip-partners": "iosxe",
    "ios-rip-passive": "ios",
    "ios-firewall-classes": "ios",
    "iosxe-nat64-bindings": "iosxe",
    "classic-communities": "ios",
    "managed-vrf-routes": "iosxe_sdwan",
    "eos-ipv6-prefixes": "eos",
    "sonic-routes": "sonic",
    "sonic-ospf": "sonic",
    "vyos-ipv6-routes": "vyos",
    "vyos-vrf-routes": "vyos",
    "vyos-input-rules": "vyos",
    "vyos-nat64-pools": "vyos",
    "sonic-fg-members": "sonic",
}
CASES = {
    "managed-host-tags": (
        "",
        "cts role-based sgt-map {addr} sgt 70",
        ("cisco-trustsec", "ipv4-sgt-map"),
    ),
    "managed-policers": (
        "policy",
        " policer EDGE-{index:06d}\n  burst 16000\n  rate 10000000\n  exceed drop",
        ("sd-wan", "managed-policy", "policer"),
    ),
    "ios-firewall-classes": (
        "",
        "class-map type inspect match-any HTTP-{index}\n match protocol http",
        ("cisco-zones", "inspect-class"),
    ),
    "iosxe-nat64-bindings": (
        "nat64 prefix stateful 2001:db8:64::/96",
        "nat64 v6v4 static {v6} {addr}",
        ("ios-nat64", "static-mapping"),
    ),
    "nxos-link-state": (
        "router bgp 64501\n address-family link-state",
        " neighbor {addr}\n  remote-as 64512\n  address-family link-state",
        ("routing", "bgp", "neighbor"),
    ),
    "xr-link-state": (
        "router bgp 64501",
        " neighbor {addr}\n  remote-as 64512\n  address-family link-state link-state\n  !",
        ("routing", "bgp", "neighbor"),
    ),
    "vyos-link-state": (
        "set protocols bgp system-as 64501",
        "set protocols bgp neighbor {addr} remote-as 64512\n"
        "set protocols bgp neighbor {addr} address-family link-state",
        ("routing", "bgp", "neighbor"),
    ),
    "iosxe-explicit-paths": (
        "",
        "ip explicit-path name OPT{index}\n next-address strict {addr}",
        ("ios-te", "explicit-path"),
    ),
    "vyos-vrf-routes": (
        "set vrf name MGMT table 1001",
        "set vrf name MGMT protocols static route {addr}/32 next-hop 192.0.2.2",
        ("routing", "vrf-static-route"),
    ),
    "vyos-input-rules": (
        "",
        "set firewall ipv4 input filter rule {index} source address {addr}/32\n"
        "set firewall ipv4 input filter rule {index} action drop",
        ("vyos-firewall-base", "base-chain", 0, "base-rule"),
    ),
    "vyos-nat64-pools": (
        "set nat64 source rule 10 source prefix 64:ff9b::/96",
        "set nat64 source rule 10 translation pool {index} address {addr}\n"
        "set nat64 source rule 10 translation pool {index} port 8192-16383",
        ("vyos-nat", "nat64", "nat64-rule", 0, "nat64-pool"),
    ),
    "sonic-fg-members": (
        "",
        "",
        ("sonic-fg-ecmp", "next-hop-member"),
    ),
    "eos-rip-networks": (
        "router rip",
        "   network {addr}/32",
        ("rip", "rip-process", 0, "rip-network"),
    ),
    "iosxe-rip-partners": (
        "router rip",
        " distribute-list prefix PEER-{index} in GigabitEthernet1.{index}",
        ("rip", "rip-process", 0, "rip-interface"),
    ),
    "ios-rip-passive": (
        "router rip",
        " passive-interface GigabitEthernet1.{index}",
        ("rip", "rip-process", 0, "rip-passive-interface"),
    ),
    "classic-communities": (
        "",
        "ip community-list standard LARGE permit {community}",
        ("routing-policy", "bgp-filter", 0, "filter-rule"),
    ),
    "managed-vrf-routes": (
        "",
        "ip route vrf 25 {addr} 255.255.255.255 192.0.2.1",
        ("routing", "vrf-static-route"),
    ),
    "eos-ipv6-prefixes": (
        "ipv6 prefix-list LARGE",
        "   seq {index} permit {v6}/128",
        ("routing-policy", "prefix-list", 0, "rule"),
    ),
    "sonic-routes": ("", "", ("routing", "static-route")),
    "sonic-ospf": ("", "", ("routing", "sonic-frr", "sonic-ospf-network")),
    "eigrp-networks": (
        "router eigrp 64512",
        " network {addr} 0.0.0.0",
        ("routing", "eigrp-process", 0, "config", "eigrp-network"),
    ),
    "vyos-ipv6-routes": (
        "",
        "set protocols static route6 {v6}/128 next-hop 2001:db8::1",
        ("routing", "static-route"),
    ),
    **{
        family: (
            "router bgp 64501",
            " neighbor {addr}\n  remote-as 64512\n  address-family ipv4 unicast\n   "
            + ("route-map" if platform == "nxos" else "route-policy")
            + " EDGE-{index} out",
            ("routing", "bgp", "neighbor"),
        )
        for family, platform in NESTED.items()
    },
    "iosxe-peer-controls": (
        "router bgp 64501",
        " neighbor {addr} remote-as 64512\n"
        " neighbor {addr} ttl-security hops 1\n"
        " neighbor {addr} default-originate\n"
        " neighbor {addr} soft-reconfiguration inbound",
        ("routing", "bgp", "neighbor"),
    ),
    "eos-gtsm": (
        "router bgp 64501",
        " neighbor {addr} remote-as 64512\n neighbor {addr} ttl maximum-hops 0",
        ("routing", "bgp", "neighbor"),
    ),
    "neighbors": (
        "router bgp 64501",
        " neighbor {addr} remote-as 64512",
        ("routing", "bgp", "neighbor"),
    ),
    "static": ("", "ip route {addr} 255.255.255.255 192.0.2.1", ("routing", "static-route")),
    "prefix": (
        "",
        "ip prefix-list LARGE seq {index} permit {addr}/32",
        ("routing-policy", "prefix-list", 0, "rule"),
    ),
    "acl": (
        "ip access-list extended LARGE",
        " {index} deny ip host {addr} any",
        ("access-lists", "cli-acl", 0, "access-entry"),
    ),
}


def generate(kind, size):
    if not 1 <= size <= 100000:
        raise ValueError("Scale count outside generator range")
    header, template, _ = CASES[kind]
    lines = [header] if header else []
    base = int(IPv4Address("10.0.0.0"))
    if kind == "sonic-fg-members":
        return json.dumps(
            {
                "FG_NHG": {"LAB": {"bucket_size": "128", "match_mode": "nexthop-based"}},
                "FG_NHG_MEMBER": {
                    str(IPv4Address(base + i)): {"FG_NHG": "LAB", "bank": str(i % 2)}
                    for i in range(size)
                },
            }
        )
    if kind == "sonic-ospf":
        return json.dumps(
            {
                "OSPFV2_ROUTER": {"default": {"router-id": "192.0.2.10"}},
                "OSPFV2_ROUTER_AREA_NETWORK": {
                    f"default|0.0.0.0|{IPv4Address(base + i)}/32": {} for i in range(size)
                },
            }
        )
    if kind == "sonic-routes":
        return json.dumps(
            {
                "STATIC_ROUTE": {
                    f"{IPv4Address(base + i)}/32": {"nexthop": "192.0.2.1"} for i in range(size)
                }
            }
        )
    v6_base = int(IPv6Address("2001:db8:100::"))
    for i in range(size):
        lines.append(
            template.format(
                index=i + 1,
                addr=IPv4Address(base + i),
                v6=IPv6Address(v6_base + i),
                community=f"{64512 + i // 65536}:{i % 65536}",
            )
        )
    return "\n".join(lines) + "\n"


def unsupported_tail(platform, native):
    if platform != "sonic":
        return native + "unsupported-tail-command\n"
    config = json.loads(native)
    last_table = config[next(reversed(config))]
    last_table[next(reversed(last_table))]["unknown"] = "unexpected"
    return json.dumps(config)


def check(kind, size):
    native = generate(kind, size)
    start = perf_counter()
    platform = PROFILES.get(kind, "iosxe")
    document = parse(platform, native)
    decoded = perf_counter()
    rows = document[ROOT]
    for path in CASES[kind][2]:
        rows = rows[path]
    if len(rows) != size:
        raise ValueError("Incorrect decoded row count")
    rendered = translate(platform, document)
    finished = perf_counter()
    # Compare with the independent input in addition to the renderer's typed self-check.
    if platform == "sonic":
        if json.loads(rendered) != json.loads(native):
            raise ValueError("Generated CONFIG_DB entries changed in translation")
    elif [line for line in rendered.splitlines() if line != "!"] != native.splitlines():
        raise ValueError("Generated statements changed in translation")
    try:
        parse(platform, unsupported_tail(platform, native))
    except ConfigError:
        pass
    else:
        raise ValueError("Unsupported tail was accepted")
    return {
        "unsupported_tail_rejected": True,
        "profile": platform,
        "family": kind,
        "entries": size,
        "input_bytes": len(native.encode()),
        "parse_seconds": round(decoded - start, 4),
        "render_and_check_seconds": round(finished - decoded, 4),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--size", type=int, default=5000)
    parser.add_argument(
        "--case",
        choices=sorted(CASES),
        action="append",
        help="Run only this case. May be repeated.",
    )
    args = parser.parse_args()
    print(
        json.dumps(
            {
                "python": host.python_version(),
                "architecture": host.machine(),
                "cases": [check(k, args.size) for k in (args.case or CASES)],
            },
            indent=2,
        )
    )
