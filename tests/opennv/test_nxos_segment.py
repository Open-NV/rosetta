"""Strict NX-OS segment routing projection tests."""

import pytest

from opennv_rosetta import ConfigError, check_device, parse, translate, validate

CASES = [
    """segment-routing
 mpls
  global-block 17000 24999
 !
""",
    """segment-routing
 srv6
  locators
   locator edge-a
    prefix 2001:db8:100::/64
   !
  !
 !
""",
    """segment-routing
 traffic-engineering
  pcc
   source-address ipv4 192.0.2.10
  !
  pce-address ipv4 192.0.2.20 precedence 10
  policy LAB-POLICY
   color 42 endpoint 198.51.100.42
   candidate-paths
    preference 100
     explicit segment-list LAB-POLICY
      index 1 mpls label 16042
      index 2 mpls label 16043
    !
   !
  !
 !
""",
]


@pytest.mark.parametrize("native", CASES)
def test_typed_roundtrip(native):
    data = parse("nxos", native)
    assert parse("nxos", translate("nxos", data)) == data
    with pytest.raises(ConfigError):
        translate("ios", data)


def test_invalid_parents_duplicates_and_label_indices_rejected():
    for native in [
        "segment-routing\n mpls\n  global-block 17000 24999\n  nope yes\n",
        "segment-routing\n mpls\n  global-block 17000 24999\n  global-block 18000 25000\n",
        "segment-routing\n traffic-engineering\n  pce-address ipv4 192.0.2.20 precedence 0\n",
        "segment-routing\n srv6\n  locators\n   locator x\n    prefix 2001:db8::/129\n",
        "segment-routing\n traffic-engineering\n  policy p\n   color 1 endpoint 198.51.100.1\n   candidate-paths\n    preference 1\n     explicit segment-list p\n      index 2 mpls label 16001\n",
    ]:
        with pytest.raises(ConfigError):
            parse("nxos", native)


def test_empty_and_truncated_segment_routing_blocks_reject():
    incomplete = [
        "segment-routing\n",
        "segment-routing\n mpls\n",
        "segment-routing\n srv6\n",
        "segment-routing\n srv6\n  locators\n",
        "segment-routing\n srv6\n  locators\n   locator edge-a\n",
        "segment-routing\n traffic-engineering\n",
        "segment-routing\n traffic-engineering\n  pcc\n",
        "segment-routing\n traffic-engineering\n  policy P\n",
        "segment-routing\n traffic-engineering\n  policy P\n   color 1 endpoint 198.51.100.1\n",
        "segment-routing\n traffic-engineering\n  policy P\n   candidate-paths\n",
        "segment-routing\n traffic-engineering\n  policy P\n   candidate-paths\n    preference 100\n",
        "segment-routing\n traffic-engineering\n  policy P\n   candidate-paths\n    preference 100\n     explicit segment-list P\n",
        "segment-routing\n traffic-engineering\n  on-demand color 7\n",
        "segment-routing\n traffic-engineering\n  on-demand color 7\n   candidate-paths\n",
        "segment-routing\n traffic-engineering\n  on-demand color 7\n   candidate-paths\n    preference 100\n",
        "segment-routing\n traffic-engineering\n  on-demand color 7\n   candidate-paths\n    preference 100\n     dynamic\n",
    ]
    for native in incomplete:
        with pytest.raises(ConfigError):
            parse("nxos", native)


def test_valid_segment_routing_plus_truncated_block_rejects():
    valid = "segment-routing\n mpls\n  global-block 17000 24999\n"
    incomplete = [
        "segment-routing\n",
        "segment-routing\n srv6\n  locators\n   locator lost-prefix\n",
        "segment-routing\n traffic-engineering\n  pcc\n",
        "segment-routing\n traffic-engineering\n  policy P\n   candidate-paths\n",
        "segment-routing\n traffic-engineering\n  on-demand color 8\n   candidate-paths\n    preference 100\n",
    ]
    for tail in incomplete:
        with pytest.raises(ConfigError):
            parse("nxos", valid + tail)


def test_segment_routing_wrong_nesting_rejects_instead_of_leaking():
    for tail in [
        "segment-routing\n traffic-engineering\n  policy P\n   candidate-paths\n    preference 100\n     explicit segment-list P\n      pcc\n       source-address ipv4 192.0.2.1\n",
        "segment-routing\n srv6\n  locators\n   locator x\n    prefix 2001:db8::/64\n    mpls\n     global-block 17000 24999\n",
    ]:
        with pytest.raises(ConfigError):
            parse("nxos", tail)


def test_strict_dict_validation_rejects_cross_profile_and_duplicate_rows():
    with pytest.raises(ConfigError):
        validate({"profile": "ios", "srgb": {"start": 16000, "end": 23999}})
    data = {
        "profile": "nxos",
        "srgb": {"start": 16000, "end": 23999},
        "locator": [
            {"name": "x", "prefix": "2001:db8::/64"},
            {"name": "x", "prefix": "2001:db8:1::/64"},
        ],
    }
    with pytest.raises(ConfigError):
        validate(data)


def test_explicit_list_name_is_preserved_and_ipv6_policy_endpoint_roundtrips():
    native = """segment-routing
 traffic-engineering
  policy V6-PATH
   color 77 endpoint 2001:db8:77::1
   candidate-paths
    preference 9
     explicit segment-list TRANSPORT-A
      index 1 mpls label 17001
"""
    data = parse("nxos", native)
    assert (
        data["opennv-rosetta:device"]["nxos-segment"]["policy"][0]["segment-list"] == "TRANSPORT-A"
    )
    output = translate("nxos", data)
    assert "explicit segment-list TRANSPORT-A" in output
    assert parse("nxos", output) == data


def test_duplicate_on_demand_color_and_wrong_parent_segment_are_rejected():
    duplicate = """segment-routing
 traffic-engineering
  on-demand color 7
   candidate-paths
    preference 10
     dynamic
      pcep
  on-demand color 7
   candidate-paths
    preference 20
     dynamic
      pcep
"""
    wrong_parent = """segment-routing
 traffic-engineering
  policy P
   color 7 endpoint 198.51.100.7
   candidate-paths
    preference 10
     explicit segment-list P
   other-parent
    index 1 mpls label 17007
"""
    for native in (duplicate, wrong_parent):
        with pytest.raises(ConfigError):
            parse("nxos", native)


def test_noncanonical_addresses_and_mixed_srv6_mpls_are_rejected():
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": "nxos",
                "policy": [
                    {
                        "name": "P",
                        "color": 1,
                        "endpoint": "2001:0DB8::1",
                        "preference": 1,
                        "segment-list": "P",
                        "segments": [16001],
                    }
                ],
            }
        )
    with pytest.raises(ConfigError):
        parse(
            "nxos",
            "segment-routing\n mpls\n  global-block 16000 23999\nsegment-routing\n srv6\n  locators\n   locator X\n    prefix 2001:db8::/64\n",
        )


def test_review_flags_cover_platform_and_pce():
    result = check_device("nxos", CASES[-1])
    assert (
        "nxos-segment-routing-platform-release-and-underlay-review-required"
        in result.candidate.issues
    )


def test_existing_sourced_segment_fixtures_round_trip():
    import json
    from pathlib import Path

    rows = json.loads((Path(__file__).parents[2] / "fixtures/research/nxos.json").read_text())
    names = {
        "nxos-sr-mpls-feature",
        "nxos-srv6-locator",
        "nxos-srte-dynamic-pcep",
        "nxos-bgp-link-state-peer-af",
    }
    for row in rows:
        if row["id"] in names:
            data = parse("nxos", row["native"])
            assert parse("nxos", translate("nxos", data)) == data


def test_nexus_research_roundtrip():
    import json
    from pathlib import Path

    wanted = {
        "nxos-srgb",
        "nxos-srgb-alt",
        "nxos-srv6-locator-a",
        "nxos-srv6-locator-b",
        "nxos-srte-pcc",
        "nxos-srte-pce-primary",
        "nxos-srte-pce-backup",
        "nxos-srte-policy-one",
        "nxos-srte-policy-two",
        "nxos-srte-policy-three",
        "nxos-srte-pce-policy",
        "nxos-srgb-srte-policy",
        "nxos-srte-pcep-ondemand",
        "nxos-bgp-link-state-peer",
    }
    rows = [
        r
        for r in json.loads((Path(__file__).parents[2] / "fixtures/research/nxos.json").read_text())
        if r["id"] in wanted
    ]
    assert {row["id"] for row in rows} == wanted
    for row in rows:
        data = parse("nxos", row["native"])
        assert parse("nxos", translate("nxos", data)) == data, row["id"]


def test_unsupported_bgp_ls_and_fast_reroute_forms_are_not_passthrough():
    for native in [
        "segment-routing\n traffic-engineering\n  on-demand color 5\n   candidate-paths\n    preference 10\n     dynamic\n      unknown-pce\n",
        "router bgp 64512\n address-family link-state\n neighbor 192.0.2.2\n  address-family link-state\n",
        "router ospf LAB\n fast-reroute per-prefix ti-lfa\n",
    ]:
        with pytest.raises(ConfigError):
            parse("nxos", native)
