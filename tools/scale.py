"""Bounded offline scale checks. Run one generated document at a time."""

from __future__ import annotations

import argparse
import json
import platform as host
from ipaddress import IPv4Address
from time import perf_counter

from opennv_rosetta import ROOT, parse, translate

NESTED = {"nexus-peers": "nxos", "xr-peers": "iosxr"}
CASES = {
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
    lines.extend(template.format(index=i + 1, addr=IPv4Address(base + i)) for i in range(size))
    return "\n".join(lines) + "\n"


def check(kind, size):
    native = generate(kind, size)
    start = perf_counter()
    platform = NESTED.get(kind, "iosxe")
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
    if [line for line in rendered.splitlines() if line != "!"] != native.splitlines():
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
    args = parser.parse_args()
    print(
        json.dumps(
            {
                "python": host.python_version(),
                "architecture": host.machine(),
                "cases": [check(k, args.size) for k in CASES],
            },
            indent=2,
        )
    )
