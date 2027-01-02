"""Common SONiC VXLAN tenant mapping cases using stored complete fixtures."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"
CASES = {
    row["id"]: row["native"]
    for row in json.loads((FIXTURES / "research/sonic.json").read_text())
    if row["id"].startswith("sonic-vxlan-")
}


@pytest.mark.parametrize("case_id", ["sonic-vxlan-tunnel", "sonic-vxlan-evpn-vlan"])
def test_keep_the_two_incomplete_maps_rejected_as_in_the_recorded_image(case_id):
    observations = json.loads(
        (FIXTURES / "captures/sonic/vxlan-schema/trial-1/observations.json").read_text()
    )["results"]
    assert observations[case_id] == "rejected-during-load"
    with pytest.raises(ConfigError):
        parse("sonic", CASES[case_id])
    complete = case_id + "-complete-prefixed"
    assert observations[complete] == "accepted"
    model = parse("sonic", CASES[complete])
    assert json.loads(translate("sonic", model)) == json.loads(CASES[complete])


def _two_tenants(second_vni="10200"):
    data = json.loads(CASES["sonic-vxlan-evpn-vlan-complete-prefixed"])
    data["VLAN"]["Vlan200"] = {"vlanid": "200"}
    data["VXLAN_TUNNEL_MAP"]["vtep1|Vlan200"] = {
        "vlan": "Vlan200",
        "vni": second_vni,
    }
    return data


def test_distinct_tenant_vlans_keep_their_own_vni_assignments():
    data = _two_tenants()
    model = parse("sonic", json.dumps(data))
    rows = model[ROOT]["overlays"]["vxlan"]["vlan-vni"]
    assert {(row["vlan"], row["vni"]) for row in rows} == {(120, 10120), (200, 10200)}
    assert json.loads(translate("sonic", model)) == data


def test_distinct_tenant_vlans_cannot_share_one_vni():
    data = _two_tenants(second_vni="10120")
    with pytest.raises(ConfigError, match="duplicate SONiC VLAN/VNI mapping"):
        parse("sonic", json.dumps(data))


def test_vni_swap_is_detected_even_if_both_vlans_and_both_vnis_exist():
    data = _two_tenants()
    before = json.dumps(data)
    rows = data["VXLAN_TUNNEL_MAP"]
    rows["vtep1|Vlan120"]["vni"], rows["vtep1|Vlan200"]["vni"] = "10200", "10120"
    report = check_device("sonic", before, readback=json.dumps(data))
    assert report.comparison == "different" and report.changed_fields
