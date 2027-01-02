"""Complete IOS-family inbound BGP policy must retain independent semantics."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.device_check import check_device
from opennv_rosetta.references import check_references

BASE = Path(__file__).parents[2]
ROUTE_MAP_FRAGMENT = next(
    row["native"]
    for row in json.loads((BASE / "fixtures/research/ios.json").read_text())
    if row["id"] == "ios-bgp-route-map-in"
)
EXPECTED = {
    "local-as": 64512,
    "peer": "192.0.2.2",
    "remote-as": 64513,
    "route-map": "LAB-IN",
    "direction": "in",
    "sequence": 10,
    "action": "permit",
    "prefix-list": "LAB-IN",
    "prefix": "203.0.113.0/24",
    "le": 28,
    "local-preference": 180,
}


def complete(profile):
    return next(
        row["native"]
        for row in json.loads((BASE / f"fixtures/research/{profile}.json").read_text())
        if row["id"] == f"{profile}-bgp-inbound-policy-complete"
    )


def semantic_signature(profile, native):
    device = parse(profile, native)[ROOT]
    bgp = device["routing"]["bgp"]
    peer = next(row for row in bgp["neighbor"] if row["address"] == EXPECTED["peer"])
    controls = peer["config"].get("peer-controls", {})
    route_map = next(
        row for row in device["routing-policy"]["route-map"] if row["name"] == "LAB-IN"
    )
    statement = next(row for row in route_map["statement"] if row["sequence"] == 10)
    prefix_list = next(
        row for row in device["routing-policy"]["prefix-list"] if row["name"] == "LAB-IN"
    )
    rule = next(row for row in prefix_list["rule"] if row["sequence"] == 10)
    return {
        "local-as": bgp["config"]["local-as"],
        "peer": peer["address"],
        "remote-as": peer["config"]["remote-as"],
        "route-map": controls.get("route-map-in") or controls.get("route-map-out"),
        "direction": "in"
        if controls.get("route-map-in")
        else "out"
        if controls.get("route-map-out")
        else None,
        "sequence": statement["sequence"],
        "action": statement["action"],
        "prefix-list": statement["match-ipv4-prefix-list"],
        "prefix": rule["prefix"],
        "le": rule["le"],
        "local-preference": statement.get("local-preference"),
    }


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_complete_inbound_policy_resolves_and_roundtrips(profile):
    with pytest.raises(ConfigError):
        parse(profile, ROUTE_MAP_FRAGMENT)
    native = complete(profile)
    model = parse(profile, native)
    assert not check_references(model)
    assert parse(profile, translate(profile, model)) == model
    assert semantic_signature(profile, native) == EXPECTED


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize(
    ("old", "new", "field", "value"),
    [
        ("route-map LAB-IN in", "route-map LAB-IN out", "direction", "out"),
        (
            "route-map LAB-IN permit 10\n match ip address prefix-list LAB-IN\n"
            " set local-preference 180",
            "route-map LAB-IN deny 10\n match ip address prefix-list LAB-IN",
            "action",
            "deny",
        ),
        (
            "neighbor 192.0.2.2 route-map LAB-IN in",
            "neighbor 192.0.2.3 route-map LAB-IN in",
            "route-map",
            None,
        ),
    ],
)
def test_direction_drop_and_peer_moves_change_expected_semantics(profile, old, new, field, value):
    changed = complete(profile).replace(old, new, 1)
    comparison = check_device(profile, complete(profile), readback=changed)
    assert comparison.comparison == "different"
    assert comparison.changed_fields
    model = parse(profile, changed)
    assert not check_references(model)
    actual = semantic_signature(profile, changed)
    if field == "route-map":
        peer = next(
            row
            for row in model[ROOT]["routing"]["bgp"]["neighbor"]
            if row["address"] == "192.0.2.3"
        )
        assert peer["config"]["peer-controls"]["route-map-in"] == "LAB-IN"
        assert actual["route-map"] != EXPECTED["route-map"]
    else:
        assert actual[field] == value
        assert actual != EXPECTED
