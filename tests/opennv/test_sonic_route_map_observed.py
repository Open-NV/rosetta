"""Observed SONiC ROUTE_MAP set actions, including full-device and schema checks."""

import json
from pathlib import Path

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.route_map import RouteMaps, render, validate_maps

CASES = Path(__file__).resolve().parents[2] / "fixtures/captures/sonic/campaigns/sonic-extra-20"


def captured(name):
    envelope = json.loads((CASES / f"sonic-route-map-set-{name}.json").read_text())
    return envelope["expected_config"]["ROUTE_MAP"], envelope["sanitized_readback_config"][
        "ROUTE_MAP"
    ]


@pytest.mark.parametrize("name", ["med", "community"])
def test_observed_route_map_rows_project_and_render_losslessly(name):
    expected, readback = captured(name)
    maps = RouteMaps()
    for key, fields in expected.items():
        assert maps.sonic(key, fields)
    policy = maps.data()
    validate_maps(policy)
    rendered = {}
    render("sonic", policy, rendered)
    assert rendered["ROUTE_MAP"] == expected == readback


def test_med_has_integer_model_value_and_canonical_native_string():
    maps = RouteMaps()
    assert maps.sonic("LAB-MED|10", {"route_operation": "permit", "set_med": "70"})
    assert maps.data()["route-map"] == [
        {
            "name": "LAB-MED",
            "statement": [
                {
                    "sequence": 10,
                    "action": "permit",
                    "sonic-actions": {"profile": "sonic", "med": 70},
                }
            ],
        }
    ]
    rendered = {}
    render("sonic", maps.data(), rendered)
    assert rendered == {"ROUTE_MAP": {"LAB-MED|10": {"route_operation": "permit", "set_med": "70"}}}


def test_community_replacement_preserves_native_order_and_is_not_additive():
    maps = RouteMaps()
    values = ["64512:120", "64512:121"]
    assert maps.sonic(
        "LAB-COMMUNITY|10", {"route_operation": "permit", "set_community_inline": values}
    )
    row = maps.data()["route-map"][0]["statement"][0]
    assert row["sonic-actions"] == {"profile": "sonic", "community-inline": values}
    assert "add-community" not in row
    rendered = {}
    render("sonic", maps.data(), rendered)
    assert rendered["ROUTE_MAP"]["LAB-COMMUNITY|10"]["set_community_inline"] == values


@pytest.mark.parametrize(
    "key,fields",
    [
        ("LAB|0", {"route_operation": "permit"}),
        ("LAB|65536", {"route_operation": "permit"}),
        ("|10", {"route_operation": "permit"}),
        ("LAB|10", {"route_operation": ["permit"]}),
        ("LAB|10", {"route_operation": "accept"}),
        ("LAB|10", {"route_operation": "permit", "set_med": 70}),
        ("LAB|10", {"route_operation": "permit", "set_med": "070"}),
        ("LAB|10", {"route_operation": "permit", "set_med": "4294967296"}),
        ("LAB|10", {"route_operation": "permit", "set_community_inline": "64512:1"}),
        ("LAB|10", {"route_operation": "permit", "set_community_inline": []}),
        ("LAB|10", {"route_operation": "permit", "set_community_inline": [12]}),
        ("LAB|10", {"route_operation": "permit", "set_community_inline": ["64512:1", "bad"]}),
        (
            "LAB|10",
            {"route_operation": "permit", "set_community_inline": ["64512:1"], "unknown": "x"},
        ),
    ],
)
def test_invalid_observed_fields_fail_closed(key, fields):
    maps = RouteMaps()
    with pytest.raises(ConfigError):
        consumed = maps.sonic(key, fields)
        if not consumed:
            raise ConfigError("Unsupported SONiC route-map fields")


def test_unknown_fields_do_not_get_claimed_by_route_map_owner():
    maps = RouteMaps()
    assert not maps.sonic(
        "LAB|10", {"route_operation": "permit", "set_med": "70", "match_unknown": "x"}
    )


def test_deny_with_set_actions_and_cross_platform_render_are_rejected():
    maps = RouteMaps()
    assert maps.sonic("LAB|10", {"route_operation": "deny", "set_med": "70"})
    with pytest.raises(ConfigError):
        validate_maps(maps.data())

    maps = RouteMaps()
    assert maps.sonic("LAB|10", {"route_operation": "permit", "set_med": "70"})
    with pytest.raises(ConfigError):
        render("iosxe", maps.data())


@pytest.mark.parametrize("name", ["med", "community"])
def test_device_matches_recorded_rows_but_needs_attachment_review(name):
    from opennv_rosetta import check_device, parse, translate

    prior, returned = captured(name)
    native = json.dumps({"ROUTE_MAP": prior})
    device = parse("sonic", native)
    assert json.loads(translate("sonic", device)) == {"ROUTE_MAP": returned}
    report = check_device("sonic", native, readback=json.dumps({"ROUTE_MAP": returned}))
    assert report.candidate.round_trip and not report.passed_offline_checks
    assert "sonic-route-map-attachment-and-advertisement-review-required" in report.candidate.issues
    for other in ("ios", "iosxe", "iosxr", "iosxe_sdwan", "eos", "nxos", "vyos"):
        with pytest.raises(ConfigError):
            translate(other, device)


def test_changing_community_order_is_visible_and_append_cannot_be_mixed():
    from opennv_rosetta import ROOT, check_device, parse, translate

    fields = {
        "route_operation": "permit",
        "set_local_pref": "100",
        "set_med": "0",
        "set_community_inline": ["64512:2", "64512:1"],
    }
    row = {"ROUTE_MAP": {"LAB|10": fields}}
    native = json.dumps(row)
    model = parse("sonic", native)
    assert json.loads(translate("sonic", model)) == row
    fields["set_community_inline"].reverse()
    assert check_device("sonic", native, readback=json.dumps(row)).comparison == "different"
    model[ROOT]["routing-policy"]["route-map"][0]["statement"][0]["add-community"] = "64512:4"
    with pytest.raises(ConfigError):
        translate("sonic", model)
