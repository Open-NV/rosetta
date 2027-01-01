"""Check server assignments and dependency failures across CONFIG_DB tables."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.references import check_references

ROOT_DIR = Path(__file__).parents[2]
CASES = {
    r["id"]: r["native"]
    for r in json.loads((ROOT_DIR / "fixtures/research/sonic.json").read_text())
}
OLD_PLANS = json.loads((ROOT_DIR / "lab/sonic/campaign-dhcp-6.json").read_text())[
    "source_fixture_ids"
]
PLANS = [name.replace("dhcp4-", "dhcp4-yang-") for name in OLD_PLANS]
GATE = "dhcp-server-allocation-and-binding-review-required"
BINDING = "DHCP_SERVER_IPV4_BINDING"
MATCH = "DHCP_SERVER_IPV4_MATCH"
VLAN = "DHCP_SERVER_IPV4"


@pytest.mark.parametrize("case_id", PLANS)
def test_named_assignment_roundtrip_and_operational_caveats(case_id):
    native = CASES[case_id]
    model = parse("sonic", native)
    rendered = translate("sonic", model)
    assert json.loads(native) == json.loads(rendered)
    assert model == parse("sonic", rendered)
    issues = check_device("sonic", native, readback=rendered).candidate.issues
    assert GATE in issues
    assert not check_references(model)
    with pytest.raises(ConfigError):
        translate("vyos", model)


def test_target_record_cannot_imply_local_service():
    raw = CASES["sonic-more-dhcp-server-interface-address"]
    model = parse("sonic", raw)
    assert set(model[ROOT]["sonic-dhcp"]) == {"profile", "relay-target"}
    review = check_device("sonic", raw).candidate.issues
    assert "dhcp-relay-target-review-required" in review
    assert GATE not in review


@pytest.mark.parametrize(
    "change",
    [
        "missing-match",
        "duplicate-kind",
        "same-match",
        "empty",
        "three",
        "both",
        "neither",
        "incompatible",
        "gateway",
        "offnet",
        "range",
        "broadcast",
        "mask",
        "name",
    ],
)
def test_match_assignment_rejects_impossible_or_ambiguous_policy(change):
    data = json.loads(CASES["sonic-dhcp4-yang-and-ranges"])
    row = data[BINDING]["Vlan100|DEVICES"]
    if change == "missing-match":
        row["matches"] = ["ABSENT"]
    elif change == "duplicate-kind":
        data[MATCH]["CIRCUIT"]["type"] = "option60"
    elif change == "same-match":
        row["matches"] = ["CLASS", "CLASS"]
    elif change == "empty":
        row["matches"] = []
    elif change == "three":
        row["matches"] = ["CIRCUIT", "CLASS", "OTHER"]
    elif change == "both":
        row["ips"] = ["192.0.2.77"]
    elif change == "neither":
        del row["ranges"]
    elif change == "incompatible":
        data[VLAN]["Vlan100"]["mode"] = "PORT"
    elif change == "range":
        row["ranges"] = ["UNKNOWN"]
    elif change == "mask":
        data[VLAN]["Vlan100"]["netmask"] = "0.0.0.255"
    elif change == "name":
        data[BINDING] = {"Vlan4095|A": row}
    else:
        address = {"offnet": "192.0.3.100", "gateway": "192.0.2.1", "broadcast": "192.0.2.255"}[
            change
        ]
        del row["ranges"]
        row["ips"] = [address]
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(data))


def test_external_references_are_reported_without_disclosing_values():
    raw = json.loads(CASES["sonic-dhcp4-yang-and-ranges"])
    isolated = json.dumps({BINDING: raw[BINDING]})
    refs = check_references(parse("sonic", isolated))
    assert {r.code for r in refs} == {
        "dhcp-binding-server",
        "dhcp-binding-range",
        "dhcp-binding-condition",
    }
    assert "DEVICES" not in repr(refs)


@pytest.mark.parametrize(
    "table,rows,target,unique",
    [
        ("PORT", {"Ethernet0": {"admin_status": "up"}}, "Ethernet0", True),
        ("PORT", {"Ethernet0": {"alias": "Et1"}}, "Et1", True),
        ("PORT", {"Ethernet0": {"alias": "Et1"}}, "Ethernet0", False),
        ("PORT", {"Ethernet0": {"alias": "Et1"}, "Ethernet4": {"alias": "Et1"}}, "Et1", False),
        ("PORTCHANNEL", {"PortChannel1": {"admin_status": "up"}}, "PortChannel1", True),
        ("PORT", {"Ethernet4": {"alias": "Et2"}}, "Et1", False),
    ],
)
def test_circuit_id_requires_exactly_one_match(table, rows, target, unique):
    data = {table: rows, MATCH: {"CLASSIFIER": {"type": "circuit_id", "value": target}}}
    issues = check_references(parse("sonic", json.dumps(data)))
    assert ("dhcp-binding-circuit-id" in {r.code for r in issues}) is not unique


@pytest.mark.parametrize("case_id", OLD_PLANS)
def test_previously_stored_rows_are_preserved_as_rejections(case_id):
    path = ROOT_DIR / "fixtures/captures/sonic/campaigns/sonic-dhcp-6" / (case_id + ".json")
    capture = json.loads(path.read_text())
    assert capture["status"] == "passed"
    assert capture["sanitized_readback_config"] == json.loads(CASES[case_id])
    with pytest.raises(ConfigError):
        parse("sonic", CASES[case_id])


@pytest.mark.parametrize("case_id", PLANS)
def test_typed_render_equals_live_config_db_fields(case_id):
    path = ROOT_DIR / "fixtures/captures/sonic/campaigns/sonic-dhcp-yang-20" / (case_id + ".json")
    capture = json.loads(path.read_text())
    assert capture["status"] == "passed"
    observed = capture["sanitized_readback_config"]
    model = parse("sonic", CASES[case_id])
    assert json.loads(translate("sonic", model)) == observed
    assert parse("sonic", json.dumps(observed)) == model
