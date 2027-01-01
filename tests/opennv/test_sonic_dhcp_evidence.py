"""Replay the three separate checks of a SONiC DHCP candidate."""

import hashlib
import json
from copy import deepcopy
from pathlib import Path

import pytest

from lab.sonic import dhcp_schema as lab
from lab.sonic import feature_schema
from lab.sonic.export_campaign import canonical_input
from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate
from opennv_rosetta.references import check_references

FIXTURES = Path(__file__).parents[2] / "fixtures"
DB = FIXTURES / "captures/sonic"
PLAN = json.loads(lab.PLAN.read_bytes())
CAMPAIGN = DB / "campaigns" / PLAN["campaign_id"]
SCHEMA = json.loads((DB / "dhcp/dhcp-schema.json").read_bytes())
GEN = json.loads((DB / "dhcp/dhcp-gen.json").read_bytes())
CASES = lab.cases()
RESEARCH = {
    r["id"]: json.loads(r["native"])
    for r in json.loads((FIXTURES / "research/sonic.json").read_bytes())
    if r["id"].startswith("sonic-dhcp4-risk-")
}
BAD_FIELDS = {
    "up",
    "down",
    "csv-customized-options",
    "csv-ips",
    "csv-matches",
    "csv-range",
    "csv-ranges",
}
RISK = {
    "equal-priority": ("ambiguous-match", "match-equal-priority"),
    "multi-prefix": ("multiple-prefixes", "match-multiple-prefixes"),
    "partial-overlap": ("partial-overlap", "match-partial-overlap"),
    "overlapping-prefixes": ("ambiguous-prefix", "pool-ambiguous-prefix"),
    "no-address": (None, "server-ipv4-interface-missing"),
    "off-subnet": (None, "pool-outside-interface-prefix"),
    "no-port-member": (None, "port-outside-serving-vlan"),
    "no-circuit-member": (None, "circuit-outside-serving-vlan"),
}


def risk_codes(config):
    raw = json.dumps(config)
    report = check_device("sonic", raw, readback=raw)
    assert not report.passed_offline_checks
    assert "dhcp-server-allocation-and-binding-review-required" in report.candidate.issues
    return {
        code.removeprefix("sonic-dhcp-")
        for code in report.candidate.issues
        if code.startswith("sonic-dhcp-")
    }


def test_all_results_are_bound_to_the_suite_and_sources():
    assert set(CASES) == set(PLAN["source_fixture_ids"]) | {
        "control-" + k for k in BAD_FIELDS | RISK.keys()
    }
    expected_generator = {
        k: v for k, v in CASES.items() if k.removeprefix("control-") not in BAD_FIELDS
    }
    for capture, sources, items in (
        (GEN, lab.FILES, expected_generator),
        (SCHEMA, lab.MODELS, CASES),
    ):
        assert capture["hashes"] == sources
        assert capture["guest_sha256"] == lab.digest(lab.GUEST)
        assert (
            capture["worker_sha256"]
            == hashlib.sha256(feature_schema.WORKER.read_bytes()).hexdigest()
        )
        assert capture["image_config_id"] == feature_schema.IMAGE_PIN == PLAN["image_config_id"]
        assert capture["network"] == "none"
        assert not capture["daemons_started"] and not capture["config_db_applied"]
        assert capture["cases_sha256"] == lab.digest(
            json.dumps(items, sort_keys=True, separators=(",", ":"))
        )
        assert set(capture["results"]) == set(items)
    manifest = json.loads((CAMPAIGN / "manifest.json").read_bytes())
    assert manifest["image_config_id"] == PLAN["image_config_id"]
    assert [r["case_id"] for r in manifest["cases"]] == PLAN["source_fixture_ids"]
    assert manifest["passed"] == 20 and manifest["failed"] == 0


@pytest.mark.parametrize("key", PLAN["source_fixture_ids"])
def test_storage_schema_and_generation_are_independent(key):
    candidate = CASES[key]
    record = json.loads((CAMPAIGN / (key + ".json")).read_bytes())
    assert record["status"] == "passed" and not record["issues"]
    assert record["expected_config"] == record["sanitized_readback_config"] == candidate
    assert record["input_sha256"] == hashlib.sha256(canonical_input(candidate)).hexdigest()
    assert SCHEMA["results"][key] == "accepted"
    model = parse("sonic", json.dumps(candidate))
    assert not check_references(model)
    assert json.loads(translate("sonic", model)) == candidate
    # The database, schema and pool checks all miss the option catalog restriction.
    expected = {"option-unsupported"} if key.endswith("-custom-port") else set()
    assert risk_codes(candidate) == expected
    generated = GEN["results"][key]
    assert (generated["pools"] == 0) == key.endswith("-disabled")
    assert generated["exclusion"] == ("fallback" in key)
    if key.endswith("-shared-pool"):
        assert generated["classes"] == 1
    if key.endswith("-fallback-reversed"):
        assert generated == GEN["results"]["sonic-dhcp4-yang-fallback"]


@pytest.mark.parametrize("suffix", sorted(BAD_FIELDS))
def test_previously_storable_fields_fail_guest_and_parser(suffix):
    key = "control-" + suffix
    assert SCHEMA["results"][key] == "rejected-during-load"
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(CASES[key]))


@pytest.mark.parametrize("suffix", sorted(RISK))
def test_valid_schema_does_not_imply_a_usable_pool(suffix):
    key = "control-" + suffix
    assert SCHEMA["results"][key] == "accepted"
    assert RESEARCH["sonic-dhcp4-risk-" + suffix] == CASES[key]
    outcome, issue = RISK[suffix]
    actual = GEN["results"][key]
    issues = risk_codes(CASES[key])
    assert issue in issues
    if outcome:
        assert outcome == actual
    else:
        assert actual["pools"] == 0 and "no-usable-pool" in issues


def test_allocation_review_groups_by_vlan_and_uses_inclusive_ranges():
    sample = deepcopy(CASES["sonic-dhcp4-yang-two-access-ports"])
    port = sample[lab.SERVER + "_PORT"]["Vlan100|Ethernet4"]
    port["ips"] = ["192.0.2.52"]
    assert "port-overlap-review-required" in risk_codes(sample)
    port["ips"] = ["192.0.2.53"]
    assert not risk_codes(sample)
    record = deepcopy(CASES["sonic-dhcp4-yang-multi-address"])
    record[lab.SERVER + "_PORT"]["Vlan100|Ethernet0"]["ips"] = ["192.0.2.9"]
    assert "pool-includes-interface-address" in risk_codes(record)
    record = deepcopy(CASES["sonic-dhcp4-yang-no-gateway"])
    record[lab.SERVER + "_PORT"]["Vlan100|Ethernet0"]["ips"] = ["192.0.2.255"]
    assert "pool-reserved-address" in risk_codes(record)
    record[lab.SERVER]["Vlan100"]["netmask"] = "255.255.0.0"
    assert "interface-netmask-mismatch" in risk_codes(record)


def test_value_aliases_and_normalized_ranges_are_compared_by_meaning():
    sample = deepcopy(CASES["sonic-dhcp4-yang-independent-classes"])
    sample[lab.MATCH]["SECOND"]["value"] = sample[lab.MATCH]["CLASS"]["value"]
    assert "match-equal-priority" in risk_codes(sample)
    cfg = deepcopy(CASES["sonic-dhcp4-yang-shared-pool"])
    ranges = cfg[lab.SERVER + "_RANGE"]
    ranges["A"] = {"range": ["192.0.2.100", "192.0.2.119"]}
    ranges["B"] = {"range": ["192.0.2.120", "192.0.2.130"]}
    cfg[lab.BINDING]["Vlan100|MORE"]["ranges"] = ["A", "B", "VOICE"]
    assert not risk_codes(cfg)
    ranges["B"]["range"][0] = "192.0.2.121"
    assert "match-partial-overlap" in risk_codes(cfg)


@pytest.mark.parametrize("state", ["up", "down", True, "", None])
def test_typed_state_cannot_bypass_loader(state):
    cfg = parse("sonic", json.dumps(CASES["sonic-dhcp4-yang-port-ips"]))
    cfg[ROOT]["sonic-dhcp"]["vlan-server"][0]["state"] = state
    with pytest.raises(ConfigError):
        validate(cfg)


def test_vendor_class_limit_is_in_encoded_bytes():
    cfg = deepcopy(CASES["sonic-dhcp4-yang-option60-address"])
    cfg[lab.MATCH]["CLASS"]["value"] = "é" * 127 + "x"
    raw = json.dumps(cfg)
    model = parse("sonic", raw)
    assert json.loads(translate("sonic", model)) == cfg
    cfg[lab.MATCH]["CLASS"]["value"] = "é" * 128
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(cfg))
    row = model[ROOT]["sonic-dhcp"]["match-condition"][0]
    row["value"] = "é" * 128
    with pytest.raises(ConfigError):
        validate(model)


def test_documented_port_example_matches_the_guest_input():
    doc = (FIXTURES.parent / "docs/sonic-dhcp.md").read_text()
    assert (
        json.loads(doc.split("```json\n", 1)[1].split("```", 1)[0])
        == CASES["sonic-dhcp4-yang-port-ips"]
    )


def test_full_circuit_id_counts_the_switch_name_and_separator():
    cfg = deepcopy(CASES["sonic-dhcp4-yang-alias"])
    cfg["DEVICE_METADATA"] = {"localhost": {"hostname": "switch0"}}
    for value, overflow in (("é" * 123 + "x", False), ("é" * 124, True)):
        cfg["PORT"]["Ethernet0"]["alias"] = value
        cfg[lab.MATCH]["CIRCUIT"]["value"] = value
        assert ("circuit-id-payload-too-long" in risk_codes(cfg)) is overflow
