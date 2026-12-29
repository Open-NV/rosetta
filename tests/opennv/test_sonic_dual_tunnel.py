"""Focused SONiC dual-tunnel overlay fixtures and adversarial validation."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, check_device, parse, translate

ROOT = Path(__file__).resolve().parents[2]
INPUTS = ROOT / "fixtures/research/sonic.json"
CASES = json.loads(INPUTS.read_text(encoding="utf-8"))
POSITIVE = [case for case in CASES if case["id"].startswith("sonic-fabric-peer-")]
assert len(POSITIVE) == 10
NEGATIVE = [
    {
        "id": "missing-vlan-leaf",
        "native": json.dumps(
            {
                "VLAN": {"Vlan120": {"vlanid": "120"}},
                "VXLAN_TUNNEL": {"vtep1": {"src_ip": "192.0.2.20"}},
                "VXLAN_TUNNEL_MAP": {"vtep1|Vlan120": {"vni": "10120"}},
            }
        ),
    },
    {
        "id": "dangling-tunnel-reference",
        "native": json.dumps(
            {
                "VLAN": {"Vlan120": {"vlanid": "120"}},
                "VXLAN_TUNNEL": {"vtep1": {"src_ip": "192.0.2.20"}},
                "VXLAN_TUNNEL_MAP": {
                    "vtep2|map_10120_Vlan120": {"vlan": "Vlan120", "vni": "10120"}
                },
            }
        ),
    },
]


@pytest.mark.parametrize("case", POSITIVE, ids=lambda case: case["id"])
def test_new_overlay_variants_parse_translate_and_round_trip(case):
    source = case["native"]
    native = json.loads(source)
    assert all(
        isinstance(value, str)
        for table in native.values()
        for row in table.values()
        for value in row.values()
    )

    model = parse("sonic", source)
    rendered = json.loads(translate("sonic", model))
    assert rendered == native
    assert parse("sonic", json.dumps(rendered)) == model

    checked = check_device("sonic", source, readback=json.dumps(rendered))
    assert checked.candidate.round_trip
    assert checked.comparison == "equivalent-model"
    if case["id"] == "sonic-fabric-peer-numeric-vlan-map-values":
        assert not checked.passed_offline_checks
        assert checked.candidate.issues == ("sonic-vxlan-numeric-vlan-release-review-required",)
    else:
        assert checked.passed_offline_checks
        assert checked.candidate.issues == ()
    assert checked.readback is not None and checked.readback.round_trip


@pytest.mark.parametrize("case", NEGATIVE, ids=lambda case: case["id"])
def test_new_adversarial_overlay_variants_fail_closed(case):
    with pytest.raises(ConfigError):
        parse("sonic", case["native"])
    checked = check_device("sonic", case["native"])
    assert not checked.passed_offline_checks
    assert "invalid-or-unsupported-configuration" in checked.candidate.issues


@pytest.mark.parametrize(
    "patch",
    [
        {"VXLAN_TUNNEL": {"vtep3": {"src_ip": "192.0.2.3"}}},
        {"VXLAN_TUNNEL_MAP": {"vtep1|map_0_Vlan120": {"vlan": "Vlan120", "vni": "0"}}},
        {
            "VXLAN_TUNNEL_MAP": {
                "vtep1|map_16777216_Vlan120": {"vlan": "Vlan120", "vni": "16777216"}
            }
        },
        {"VXLAN_TUNNEL": {"vtep1": {"src_ip": "192.0.2.20", "dst_ip": "2001:db8::20"}}},
    ],
    ids=["third-tunnel", "zero-vni", "vni-overflow", "mixed-family-endpoints"],
)
def test_adversarial_limit_boundary_and_family_variants_are_rejected(patch):
    native = json.loads(POSITIVE[0]["native"])
    for table, rows in patch.items():
        native.setdefault(table, {}).update(rows)
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(native))


def test_l3_vni_without_matching_vlan_interface_association_is_rejected():
    native = json.loads(
        next(case["native"] for case in POSITIVE if case["id"].endswith("l3-vni-association"))
    )
    native["VLAN_INTERFACE"].pop("Vlan214")
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(native))
