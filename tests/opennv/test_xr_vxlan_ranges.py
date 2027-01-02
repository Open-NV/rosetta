"""IOS XR VXLAN member-VNI ranges retain compact range semantics."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate
from opennv_rosetta.references import check_references

FIXTURES = Path(__file__).parents[2] / "fixtures" / "research" / "iosxr.json"
EXAMPLES = {
    case["id"]: case["native"]
    for case in json.loads(FIXTURES.read_bytes())
    if case["id"].startswith("iosxr-vxlan-")
}
COMPLETE = EXAMPLES["iosxr-vxlan-l2-gateway-complete"]
BARE = EXAMPLES["iosxr-vxlan-l2-gateway"]
RANGE = COMPLETE.replace(
    "member vni 50100 mcast-group 239.1.1.1",
    "member vni 50100-50102 mcast-group 239.1.1.1 239.1.1.3",
).replace("member vni 50100\n", "member vni 50101\n")


def evpn(model):
    return model[ROOT]["xr-evpn"]


def test_complete_native_range_round_trips_and_checks_device():
    model = parse("iosxr", RANGE)
    row = evpn(model)["nve-interface"][0]["member-vni"][0]
    assert row == {
        "id": 50100,
        "end-id": 50102,
        "multicast-group": "239.1.1.1",
        "end-multicast-group": "239.1.1.3",
    }
    output = translate("iosxr", model)
    assert parse("iosxr", output) == model
    assert check_device("iosxr", RANGE, readback=output).comparison == "equivalent-model"


def test_adjacent_ranges_stay_compact_and_overlaps_fail():
    adjacent = RANGE.replace(
        "member vni 50100-50102 mcast-group 239.1.1.1 239.1.1.3\n",
        "member vni 50100-50102 mcast-group 239.1.1.1 239.1.1.3\n"
        " member vni 50103-50104 mcast-group 239.1.1.4 239.1.1.5\n",
    )
    rows = evpn(parse("iosxr", adjacent))["nve-interface"][0]["member-vni"]
    assert [(row["id"], row["end-id"]) for row in rows] == [(50100, 50102), (50103, 50104)]
    overlap = adjacent.replace("50103-50104", "50102-50103")
    with pytest.raises(ConfigError):
        parse("iosxr", overlap)


@pytest.mark.parametrize(
    "native",
    [
        RANGE.replace("239.1.1.1 239.1.1.3", "239.1.1.1 239.1.1.4"),
        RANGE.replace("50100-50102", "50102-50100"),
        RANGE.replace("50100-50102", "50101-50101"),
        RANGE.replace("50100-50102", "50100,50102"),
        RANGE.replace("   member vni 50101", "   member vni 50100-50102"),
        RANGE.replace("50100-50102", "50101"),
        RANGE.replace("239.1.1.1 239.1.1.3", "239.255.255.254 240.0.0.0"),
        RANGE.replace("50100-50102", "1-3"),
        RANGE.replace("50100-50102", "16777215-16777216"),
        RANGE.replace("239.1.1.1 239.1.1.3", "239.1.1.255 239.1.2.0"),
    ],
)
def test_invalid_range_spans_multicast_overlap_and_bounds_fail(native):
    with pytest.raises(ConfigError):
        parse("iosxr", native)


@pytest.mark.parametrize("field,value", [("id", True), ("end-id", "50102"), ("multicast-group", 1)])
def test_structured_member_range_rejects_non_numeric_or_wrong_types(field, value):
    model = parse("iosxr", RANGE)
    row = evpn(model)["nve-interface"][0]["member-vni"][0]
    row[field] = value
    with pytest.raises(ConfigError):
        validate(model)


def test_bridge_membership_is_required_and_mapping_changes_are_detected():
    assert not check_references(parse("iosxr", RANGE))
    missing = RANGE.replace("   member vni 50101", "   member vni 50103")
    with pytest.raises(ConfigError):
        parse("iosxr", missing)
    changed = RANGE.replace("239.1.1.1 239.1.1.3", "239.1.1.2 239.1.1.4")
    report = check_device("iosxr", RANGE, readback=changed)
    assert report.comparison == "different"


def test_incomplete_legacy_vni_example_still_fails_and_range_model_is_not_mutated():
    with pytest.raises(ConfigError):
        parse("iosxr", BARE)
    model = parse("iosxr", RANGE)
    original = deepcopy(model)
    output = translate("iosxr", model)
    assert model == original
    assert parse("iosxr", output) == original


def test_cross_nve_overlap_includes_the_interior_of_a_multicast_range():
    second = (
        "interface Loopback1\n ipv4 address 192.0.2.2/32\n"
        "interface nve 2\n source-interface Loopback1\n"
        " member vni 50200 mcast-group 239.1.1.4\n"
    )
    valid = RANGE.replace("l2vpn\n", second + "l2vpn\n")
    assert not check_references(parse("iosxr", valid))
    for overlap in (valid.replace("239.1.1.4", "239.1.1.2"), valid.replace("50200", "50101")):
        with pytest.raises(ConfigError):
            parse("iosxr", overlap)


def test_large_many_to_one_range_is_one_row_and_retains_its_boundaries():
    source = RANGE.replace("50100-50102", "1-16777215").replace(" 239.1.1.3", "")
    model = parse("iosxr", source)
    rows = evpn(model)["nve-interface"][0]["member-vni"]
    assert rows == [{"id": 1, "end-id": 16777215, "multicast-group": "239.1.1.1"}]
    native = translate("iosxr", model)
    assert "member vni 1-16777215 mcast-group 239.1.1.1\n" in native
    assert parse("iosxr", native) == model


@pytest.mark.parametrize("suffix", ["shared-group", "individual-groups"])
def test_each_bridge_keeps_its_own_vlan_and_vni(suffix):
    native = EXAMPLES["iosxr-vxlan-" + suffix]
    model = parse("iosxr", native)
    assert not check_references(model)
    assert parse("iosxr", translate("iosxr", model)) == model
    evpn_data = evpn(model)
    assert {r["bridge-domain"]: r["member-vni"] for r in evpn_data["bridge-association"]} == {
        "BD-100": 50100,
        "BD-101": 50101,
        "BD-102": 50102,
    }
    (member,) = evpn_data["nve-interface"][0]["member-vni"]
    assert ("end-multicast-group" in member) == (suffix == "individual-groups")
    # Both VLANs and both VNIs still exist after this tenant swap.
    swapped = native.replace("   member vni 50100\n", "   member vni 50101\n").replace(
        "   member vni 50101\n  bridge-domain BD-102", "   member vni 50100\n  bridge-domain BD-102"
    )
    assert not check_references(parse("iosxr", swapped))
    assert check_device("iosxr", native, readback=swapped).comparison == "different"


def test_keep_the_single_member_zero_suffix_and_never_use_it_as_a_range():
    native = EXAMPLES["iosxr-vxlan-single-zero-suffix"]
    model = parse("iosxr", native)
    assert evpn(model)["nve-interface"][0]["member-vni"][0]["end-multicast-group"] == "0.0.0.0"
    assert "mcast-group 239.1.1.1 0.0.0.0\n" in translate("iosxr", model)
    with pytest.raises(ConfigError):
        parse("iosxr", RANGE.replace("239.1.1.3", "0.0.0.0"))


def test_range_split_changes_how_operator_can_edit_membership():
    joined = EXAMPLES["iosxr-vxlan-shared-group"]
    split = joined.replace(
        "50100-50102 mcast-group 239.1.1.1",
        "50100-50101 mcast-group 239.1.1.1\n member vni 50102 mcast-group 239.1.1.1",
    )
    assert parse("iosxr", split)
    assert check_device("iosxr", joined, readback=split).comparison == "different"
