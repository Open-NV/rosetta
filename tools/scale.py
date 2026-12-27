"""Bounded offline scale checks. Run one generated document at a time."""

from __future__ import annotations

import argparse
import json
import platform as host
from ipaddress import IPv4Address, IPv6Address
from time import perf_counter

from opennv_rosetta import ROOT, parse, translate

NESTED = {"nexus-peers": "nxos", "xr-peers": "iosxr"}
PROFILES = {
    **NESTED,
    "classic-communities": "ios",
    "managed-vrf-routes": "iosxe_sdwan",
    "eos-ipv6-prefixes": "eos",
    "sonic-routes": "sonic",
    "vyos-ipv6-routes": "vyos",
}
CASES = {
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
    return {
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
