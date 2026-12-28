"""Cross-feature replay of Ethernet tunnel, IS-IS, monitoring and FlowSpec cases."""

import json
from itertools import product
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, merge, parse, translate
from opennv_rosetta.render import normalized

ROOT = Path(__file__).resolve().parents[2]

# Every case whose typed model changed or was added by the transit work.
CASE_IDS = {
    "eos": (
        "eos-bgp-flow-spec-interface-enable",
        "eos-bgp-flowspec-family",
        "eos-bmp-active-vrf",
        "eos-bmp-lab-passive-keepalive",
        "eos-bmp-local-rib-and-addpath",
        "eos-bmp-passive-address",
        "eos-bmp-station-bestpath-override",
        "eos-bmp-station-keepalive",
        "eos-flowspec-af-typed",
        "eos-flowspec-mixed-family",
        "eos-isis-overload-dual-stack",
        "eos-isis-passive-metric",
        "eos-isis-router-passive",
    ),
    "ios": (
        "ios-dmvpn-mgre-hub-ethernet",
        "ios-dmvpn-mgre-spoke",
        "ios-dmvpn-mgre-spoke-static-hub",
        "ios-dmvpn-nhrp-mgre-base",
    ),
    "iosxe": (
        "iosxe-autonomous-dmvpn-mgre-spoke",
        "iosxe-bgp-flowspec",
        "iosxe-dmvpn-mgre-hub-ethernet",
        "iosxe-dmvpn-mgre-spoke-nhs-nbma",
        "iosxe-flowspec-af-typed",
    ),
    "iosxr": ("iosxr-bgp-flowspec-af", "iosxr-flowspec-af-typed"),
    "nxos": (
        "nxos-isis-dual-stack-overload",
        "nxos-isis-ipv4-interface",
        "nxos-isis-ipv6-family",
    ),
    "vyos": (
        "vyos-dmvpn-mgre-hub-ethernet",
        "vyos-dmvpn-mgre-spoke-static-nhs",
        "vyos-dmvpn-nhrp-spoke",
        "vyos-flowspec-af-typed",
        "vyos-geneve-admin-disabled",
        "vyos-geneve-bridge-vrf-disable",
        "vyos-geneve-custom-port-mtu",
        "vyos-geneve-explicit-unicast-mac",
        "vyos-geneve-ipv4-bridge",
        "vyos-geneve-ipv6-underlay-dual-stack",
        "vyos-geneve-vni-high-boundary",
        "vyos-geneve-vni-low-boundary",
        "vyos-geneve-vni-zero",
        "vyos-geneve-vrf-address",
        "vyos-gretap-explicit-mtu-bridge",
        "vyos-gretap-ipv4-bridge",
        "vyos-gretap-l2-address-and-mtu",
        "vyos-ip6gretap-dual-stack-inner-addresses",
        "vyos-ip6gretap-ipv6-bridge",
        "vyos-ip6gretap-vrf-disable",
        "vyos-more-geneve-basic",
        "vyos-phase3-bgp-flowspec-family",
        "vyos-phase3-dmvpn-nhrp-hub",
        "vyos-phase3-dmvpn-nhrp-spoke",
    ),
}


SUPPORTING = {
    "ios": ("ios-rip-v2", "ios-loopback-host-route"),
    "iosxe": ("iosxe-rip-ethernet-extranet", "iosxe-loopback-host-route"),
    "iosxr": ("iosxr-loopback-dual-stack-secondary", "iosxr-routed-ethernet-loopback"),
    "nxos": ("nxos-ipv6-static-route", "nxos-loopback-host-route"),
    "eos": ("eos-static-route", "eos-loopback-description"),
}


def load_cases():
    result = {}
    for platform, identifiers in CASE_IDS.items():
        native_rows = json.loads((ROOT / f"fixtures/research/{platform}.json").read_text())
        native_by_id = {row["id"]: row["native"] for row in native_rows}
        baseline = json.loads((ROOT / f"fixtures/baseline/{platform}.json").read_text())
        for identifier in identifiers + SUPPORTING.get(platform, ()):
            model = baseline[identifier]["typed"]
            assert identifier in native_by_id and model is not None
            result[identifier] = (platform, native_by_id[identifier].rstrip() + "\n", model)
    assert sum(map(len, CASE_IDS.values())) == 51
    return result


CASES = load_cases()


@pytest.mark.parametrize("identifier", tuple(CASES), ids=tuple(CASES))
def test_each_upgraded_case_accepts_crlf_and_rejects_unknown_trailer(identifier):
    platform, native, expected = CASES[identifier]
    crlf = native.replace("\n", "\r\n")
    actual = parse(platform, crlf)
    assert normalized(actual) == normalized(expected)
    trailer = ("set " if platform == "vyos" else "") + "unknown-transit-test-directive\r\n"
    with pytest.raises(ConfigError):
        parse(platform, crlf + trailer)


# The two fixtures deliberately overlap at GigabitEthernet1 with different primary addresses.
SHARED_WAN = ("iosxe-autonomous-dmvpn-mgre-spoke", "iosxe-rip-ethernet-extranet")


def test_two_primary_addresses_on_the_same_wan_port_fail_in_both_orders():
    for order in (SHARED_WAN, reversed(SHARED_WAN)):
        with pytest.raises(ConfigError, match="primary IPv4 address"):
            parse("iosxe", "".join(CASES[key][1] for key in order))


def compositions():
    # Preserve each command boundary even in older samples lacking a final newline.
    for profile, support in SUPPORTING.items():
        for case, companion in product(CASE_IDS[profile], support):
            if (case, companion) != SHARED_WAN:
                yield profile, (case, companion)
    yield (
        "eos",
        (
            "eos-flowspec-mixed-family",
            "eos-bmp-lab-passive-keepalive",
            "eos-isis-overload-dual-stack",
        ),
    )
    for nhrp, flow in product(
        [case for case in CASE_IDS["iosxe"] if "dmvpn" in case],
        ["iosxe-bgp-flowspec", "iosxe-flowspec-af-typed"],
    ):
        yield "iosxe", (nhrp, flow)
    tunnels = [case for case in CASE_IDS["vyos"] if any(t in case for t in ("geneve", "gretap"))]
    nhrp = [case for case in CASE_IDS["vyos"] if "dmvpn" in case]
    for tunnel, hub in product(tunnels, nhrp):
        yield "vyos", (tunnel, hub, "vyos-flowspec-af-typed")
    for hub in nhrp:
        yield "vyos", (hub, "vyos-phase3-bgp-flowspec-family")


@pytest.mark.parametrize(
    "platform,identifiers", [pytest.param(os, ids, id="+".join(ids)) for os, ids in compositions()]
)
def test_independent_sections_match_merged_models_in_each_order(platform, identifiers):
    pieces = [CASES[identifier] for identifier in identifiers]
    expected = pieces[0][2]
    for _, _, model in pieces[1:]:
        expected = merge(model, expected)
    for order in (pieces, reversed(pieces)):
        native = "".join(piece[1] for piece in order)
        actual = parse(platform, native)
        assert normalized(actual) == normalized(expected)
        rendered = translate(platform, actual)
        assert normalized(parse(platform, rendered)) == normalized(expected)
