"""Generate and verify independent Ethernet handoffs with overlapping VRF prefixes.

This is a parser stress test. It makes no claim about platform capacity or
reachability. Run from the project root with Rosetta installed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from ipaddress import IPv4Address

from opennv_rosetta import ROOT, parse, translate
from opennv_rosetta.references import require_resolved
from opennv_rosetta.render import normalized

PLATFORMS = ("ios", "iosxe", "iosxe_sdwan")
VRFS = ("101", "202")


def _bound(profile, pairs):
    if profile not in PLATFORMS or type(pairs) is not int or not 1 <= pairs <= 250:
        raise ValueError("Expected an IOS profile and 1 to 250 pairs of Ethernet handoffs")


def generate(profile: str, pairs: int) -> str:
    """Two VRFs deliberately reuse every subnet, destination and next hop."""
    _bound(profile, pairs)
    rows = []
    classic = profile == "ios"
    for vrf in VRFS:
        if classic:
            rows.extend([f"ip vrf {vrf}", f" rd 64512:{vrf}", "!"])
        else:
            rows.extend(
                [
                    f"vrf definition {vrf}",
                    f" rd 64512:{vrf}",
                    " address-family ipv4",
                    " exit-address-family",
                    "!",
                ]
            )
    rows.extend(["interface GigabitEthernet1", " description Synthetic Ethernet trunk", "!"])
    for index in range(pairs):
        link = IPv4Address("198.18.0.0") + 4 * index
        for partner, vrf in enumerate(VRFS):
            track = index * 2 + partner + 1
            vlan = track + 100
            port = f"GigabitEthernet1.{vlan}"
            rows.extend(
                [
                    f"interface {port}",
                    f" encapsulation dot1Q {vlan}",
                    (" ip" if classic else "") + f" vrf forwarding {vrf}",
                    f" ip address {link + 1} 255.255.255.252",
                    "!",
                    f"track {track} interface {port} line-protocol",
                    "!",
                ]
            )
            distance = "" if profile == "iosxe_sdwan" else f" {index + 1}"
            rows.append(
                f"ip route vrf {vrf} 198.19.{index}.0 255.255.255.0 {link + 2}{distance} track {track}"
            )
    return "\n".join(rows) + "\n"


def verify_bindings(profile: str, pairs: int, model: dict) -> None:
    """Reconstruct the expected attachments from VRF and prefix, independently of order."""
    _bound(profile, pairs)
    require_resolved(model)
    data = model[ROOT]
    interfaces = {r["name"]: r["config"] for r in data["interfaces"]["interface"]}
    links = {r["id"]: r for r in data["system"]["config"]["interface-track"]}
    routes = data["routing"]["vrf-static-route"]
    expected_ids = set(range(1, 2 * pairs + 1))
    if set(links) != expected_ids or len(routes) != len(links) or len(interfaces) != len(links) + 1:
        raise ValueError("Unexpected tracking, route or interface count")
    if "GigabitEthernet1" not in interfaces:
        raise ValueError("Missing parent Ethernet handoff")
    for route in routes:
        prefix = route["prefix"]
        slot = int(prefix.split(".")[2])
        vrf = route["vrf"]
        number = slot * 2 + VRFS.index(vrf) + 1
        if route.get("track") != number or number not in expected_ids:
            raise ValueError("Wrong or repeated object for partner route")
        expected_ids.remove(number)
        port = f"GigabitEthernet1.{100 + number}"
        config = interfaces.get(port, {})
        network = f"198.18.{slot // 64}.{4 * (slot % 64)}"
        options = {} if profile == "iosxe_sdwan" else {"distance": slot + 1}
        if (
            links[number]["mode"] != "line-protocol"
            or links[number]["interface"] != port
            or config.get("vrf") != vrf
            or config.get("dot1q") != {"outer-id": 100 + number}
            or config.get("address") != [f"{IPv4Address(network) + 1}/30"]
            or route
            != {
                "vrf": vrf,
                "prefix": f"198.19.{slot}.0/24",
                "next-hop": str(IPv4Address(network) + 2),
                "profile": profile,
                "track": number,
                **options,
            }
        ):
            raise ValueError("Unexpected Ethernet, VRF, tracking or route association")
    if expected_ids:
        raise ValueError("Route missing from at least one partner")


def exercise(profile: str, pairs: int = 250) -> dict:
    source = generate(profile, pairs)
    before = parse(profile, source)
    verify_bindings(profile, pairs, before)
    rendered = translate(profile, before)
    after = parse(profile, rendered)
    verify_bindings(profile, pairs, after)
    if normalized(before) != normalized(after):
        raise ValueError("Configuration changed during round trip")
    return {
        "profile": profile,
        "routes": pairs * 2,
        "distinct_prefixes": pairs,
        "vrfs": len(VRFS),
        "source_sha256": hashlib.sha256(source.encode("ascii")).hexdigest(),
        "rendered_sha256": hashlib.sha256(rendered.encode("ascii")).hexdigest(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pairs", default=250, type=int, help="Shared destination count (1 to 250)"
    )
    parser.add_argument(
        "--native",
        choices=PLATFORMS,
        help="Print one synthetic input instead of verifying all profiles",
    )
    args = parser.parse_args()
    if not 1 <= args.pairs <= 250:
        parser.error("Expected 1 to 250 pairs")
    if args.native:
        print(generate(args.native, args.pairs), end="")
    else:
        print(json.dumps([exercise(p, args.pairs) for p in PLATFORMS], indent=2))


if __name__ == "__main__":
    main()
