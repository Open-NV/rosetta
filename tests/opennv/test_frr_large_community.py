"""Strict offline tests for FRR BGP large-community syntax helpers."""

import json
from pathlib import Path

import pytest

from opennv_rosetta.frr_large_community import (
    FrrLargeCommunityConfig,
    LargeCommunityList,
    LargeCommunityListEntry,
    LargeCommunityMatch,
    LargeCommunityRouteMap,
    LargeCommunitySet,
    parse_frr_large_community,
    render_frr_large_community,
    validate_frr_large_community,
)
from opennv_rosetta.model import ConfigError

ROOT = Path(__file__).parents[2]
CASES = json.loads((ROOT / "lab/sonic/largecomm/cases.json").read_text())


@pytest.mark.parametrize(
    "case", [case for case in CASES if case["expect_syntax"]], ids=lambda case: case["id"]
)
def test_positive_probe_cases_roundtrip_canonically(case):
    typed = parse_frr_large_community(case["native"])
    rendered = render_frr_large_community(typed)
    assert parse_frr_large_community(rendered) == typed
    assert render_frr_large_community(parse_frr_large_community(rendered)) == rendered


@pytest.mark.parametrize(
    "case", [case for case in CASES if not case["expect_syntax"]], ids=lambda case: case["id"]
)
def test_negative_probe_controls_fail_closed(case):
    with pytest.raises(ConfigError):
        parse_frr_large_community(case["native"])


def test_definitions_and_route_maps_preserve_order_and_match_kind():
    config = parse_frr_large_community(
        "bgp large-community-list standard LC permit 65000:1:2\n"
        "bgp large-community-list standard LC deny 65000:3:4\n"
        "bgp large-community-list expanded RX permit ^65000:.*$\n"
        "route-map POLICY permit 10\n"
        " match large-community LC exact-match\n"
        " set large-community 65000:8:9 additive\n!\n"
        "route-map POLICY deny 20\n"
        " match large-community 65000:3:4\n!\n"
    )
    assert config.lists[0].entries == (
        LargeCommunityListEntry("permit", "65000:1:2"),
        LargeCommunityListEntry("deny", "65000:3:4"),
    )
    assert config.route_maps[0].match == LargeCommunityMatch("list-ref", "LC", True)
    assert config.route_maps[0].set_action == LargeCommunitySet("add", ("65000:8:9",))
    assert config.route_maps[1].match == LargeCommunityMatch("literal", "65000:3:4", False)


def test_unmatched_safe_text_is_an_opaque_expression_not_a_list_reference():
    parsed = parse_frr_large_community(
        "route-map REGEX permit 10\n match large-community ^65000:.*:7$\n!\n"
    )
    assert parsed.route_maps[0].match == LargeCommunityMatch("expression", "^65000:.*:7$", False)


def test_multiple_additive_members_keep_the_documented_add_operation():
    parsed = parse_frr_large_community(
        "route-map ADD permit 10\n set large-community 65000:1:2 65000:3:4 additive\n!\n"
    )
    assert parsed.route_maps[0].set_action == LargeCommunitySet("add", ("65000:1:2", "65000:3:4"))
    assert parse_frr_large_community(render_frr_large_community(parsed)) == parsed


def test_named_match_reference_and_delete_reference_must_resolve():
    with pytest.raises(ConfigError):
        parse_frr_large_community(
            "route-map POLICY permit 10\n set large-comm-list delete MISSING\n!\n"
        )
    with pytest.raises(ConfigError):
        validate_frr_large_community(
            FrrLargeCommunityConfig(
                route_maps=(
                    LargeCommunityRouteMap(
                        "POLICY", 10, "permit", LargeCommunityMatch("list-ref", "MISSING")
                    ),
                )
            )
        )


def test_neighbor_as_and_send_large_roundtrip_without_daemon_or_shell_behavior():
    config = parse_frr_large_community(
        "router bgp 65000\n"
        " neighbor 192.0.2.2 remote-as 65001\n"
        " neighbor 192.0.2.2 send-community large\n!\n"
    )
    rendered = render_frr_large_community(config)
    assert "neighbor 192.0.2.2 send-community large" in rendered
    assert parse_frr_large_community(rendered) == config


@pytest.mark.parametrize(
    "text",
    [
        "bgp large-community-list standard LC permit 4294967296:1:1\n",
        "bgp large-community-list standard LC permit 1:2\n",
        "bgp large-community-list standard LC permit 1:2:3;do-something\n",
        "bgp large-community-list expanded RX permit .*;router bgp 1\n",
        "route-map P permit 0\n set large-community none\n!\n",
        "route-map P permit 1\n set large-community 1:2:3 additive 1:2:4\n!\n",
        "route-map P permit 1\n set large-community 1:2:3 1:2:3\n!\n",
        "route-map P permit 1\n match large-community 1:2:3 exact-match unexpected\n!\n",
        "router bgp 65000\n neighbor 192.0.2.2 send-community standard\n!\n",
        "router bgp 65000\n neighbor 192.0.2.2 remote-as 65001\n"
        " neighbor 192.0.2.2 remote-as 65002\n!\n",
        "route-map P permit 1\n set large-comm-list delete additive\n!\n",
    ],
)
def test_unsafe_or_ambiguous_native_text_is_rejected(text):
    with pytest.raises(ConfigError):
        parse_frr_large_community(text)


@pytest.mark.parametrize(
    "config",
    [
        FrrLargeCommunityConfig(lists=[LargeCommunityList("LC", "standard", ())]),
        FrrLargeCommunityConfig(
            lists=(
                LargeCommunityList("LC", "standard", (LargeCommunityListEntry("permit", "1:2:3"),)),
            ),
            route_maps=(
                LargeCommunityRouteMap(
                    "P", True, "permit", set_action=LargeCommunitySet("replace", ("1:2:3",))
                ),
            ),
        ),
        FrrLargeCommunityConfig(
            route_maps=(
                LargeCommunityRouteMap(
                    "P", 1, "permit", set_action=LargeCommunitySet("add", ("1:2:3", "1:2:3"))
                ),
            )
        ),
        FrrLargeCommunityConfig(
            route_maps=(
                LargeCommunityRouteMap(
                    "P", 1, "permit", set_action=LargeCommunitySet("delete", (), "MISSING")
                ),
            )
        ),
        FrrLargeCommunityConfig(local_as=True),
    ],
)
def test_malformed_typed_values_never_escape_as_python_errors(config):
    with pytest.raises(ConfigError):
        validate_frr_large_community(config)


def test_parser_and_renderer_reject_wrong_root_types():
    with pytest.raises(ConfigError):
        parse_frr_large_community(None)
    with pytest.raises(ConfigError):
        render_frr_large_community({})


@pytest.mark.parametrize(
    "native",
    [
        "route-map LC permit 1\n match large-community MISSING",
        "route-map LC permit 1\n match large-community 1:2",
        "route-map LC permit 1\n match large-community 1:2:03",
        "route-map LC deny 1\n set large-community 1:2:3",
        "router bgp 64512\n neighbor 192.0.2.2 remote-as 64513\n neighbor 192.0.2.2 large",
        "bgp large-community-list standard S permit 1:2:3\nbgp large-community-list standard S permit 1:2:3",
        "router bgp 64512\n neighbor fe80::1%eth0 remote-as 64513",
    ],
)
def test_parser_does_not_reinterpret_incomplete_commands(native):
    with pytest.raises(ConfigError):
        parse_frr_large_community(native)


def test_external_expression_cannot_become_a_literal():
    mismatch = LargeCommunityMatch("expression", "1:2:3", True)
    group = LargeCommunityRouteMap("LC", 1, "permit", mismatch)
    with pytest.raises(ConfigError):
        render_frr_large_community(FrrLargeCommunityConfig(route_maps=(group,)))
