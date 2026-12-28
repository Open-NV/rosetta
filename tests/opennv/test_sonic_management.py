"""Typed SONiC management singleton and capture replay coverage."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.sonic.export_campaign import canonical_input, safe_fixture
from opennv_rosetta import ConfigError, check_device, parse, translate
from opennv_rosetta.profiles import render as render_extensions
from opennv_rosetta.sonic_paths import validate as validate_native

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "lab/sonic"
PLAN = json.loads((LAB / "campaign-management-9.json").read_text(encoding="utf-8"))
CASES = {
    item["id"]: item
    for item in json.loads((ROOT / "fixtures/research/sonic.json").read_text(encoding="utf-8"))
}
ECMP_PLAN = json.loads((LAB / "campaign-ecmp-ra-9.json").read_text(encoding="utf-8"))


def native(table: str, row: str, fields: dict) -> str:
    return json.dumps({table: {row: fields}})


def test_fixed_plan_pins_image_limits_and_management_only_inputs():
    previous = json.loads((LAB / "campaign-chassis-9.json").read_text(encoding="utf-8"))
    assert PLAN["campaign_id"] == "sonic-management-9"
    for key in ("artifact_sha256", "image_config_id", "build_label", "source_revision", "limits"):
        assert PLAN[key] == previous[key]
    assert len(PLAN["source_fixture_ids"]) == len(set(PLAN["source_fixture_ids"])) == 9
    assert set(PLAN["source_fixture_ids"]) == {
        fixture_id
        for fixture_id in CASES
        if fixture_id.startswith("sonic-mgmt-") and fixture_id != "sonic-mgmt-vrf-state"
    }
    assert PLAN["excluded"] == ["MACsec fixtures"]


@pytest.mark.parametrize("fixture_id", PLAN["source_fixture_ids"])
def test_research_fragments_validate_project_and_round_trip(fixture_id: str):
    case = CASES[fixture_id]
    payload = safe_fixture(case)
    result = validate_native(case["native"])
    assert result.unverified_tables == result.unverified_fields == result.invalid_fields == 0
    model = parse("sonic", case["native"])
    assert "sonic-management" in model["opennv-rosetta:device"]
    assert json.loads(translate("sonic", model)) == payload
    check = check_device("sonic", case["native"], readback=case["native"])
    assert check.comparison == "identical"
    assert check.readback is not None and check.readback.round_trip


def test_certificate_extension_review_is_exposed_as_an_issue():
    payload = native("RESTAPI", "config", {"log_level": "info"})
    payload_obj = json.loads(payload)
    payload_obj["RESTAPI"]["certs"] = {"server_crt": "/etc/sonic/lab/server.cer"}
    result = check_device("sonic", json.dumps(payload_obj))
    assert "sonic-certificate-extension-schema-review-required" in result.candidate.issues
    assert "sonic-certificate-files-and-permissions-unverified" in result.candidate.issues
    assert not result.passed_offline_checks


@pytest.mark.parametrize(
    "table,row,fields",
    [
        ("MGMT_VRF_CONFIG", "vrf_global", {"mgmtVrfEnabled": True}),
        ("GNMI", "gnmi", {"client_auth": 1}),
        ("GNMI", "gnmi", {"port": 57400}),
        ("SSH_SERVER", "POLICIES", {"ports": [22, 2222]}),
        ("RESTAPI", "config", {"allow_insecure": None}),
    ],
)
def test_config_db_values_require_native_string_types(table, row, fields):
    with pytest.raises(ConfigError):
        parse("sonic", native(table, row, fields))


@pytest.mark.parametrize(
    "table,row,fields",
    [
        ("MGMT_VRF_CONFIG", "vrf_global", {"mgmtVrfEnabled": "true", "extra": "x"}),
        ("SSH_SERVER", "POLICIES", {"unexpected": "x"}),
        ("GNMI", "unknown", {"port": "57400"}),
        ("unknown-table", "row", {"field": "value"}),
        ("RESTAPI", "config", {"log_level": "debug"}),
        ("GNMI", "gnmi", {"user_auth": "certificate"}),
    ],
)
def test_unknown_fields_rows_and_enum_names_are_rejected(table, row, fields):
    with pytest.raises(ConfigError):
        parse("sonic", native(table, row, fields))


@pytest.mark.parametrize(
    "table,row,fields",
    [
        ("SSH_SERVER", "POLICIES", {"authentication_retries": "0"}),
        ("SSH_SERVER", "POLICIES", {"authentication_retries": "101"}),
        ("SSH_SERVER", "POLICIES", {"login_timeout": "601"}),
        ("SSH_SERVER", "POLICIES", {"max_sessions": "101"}),
        ("SSH_SERVER", "POLICIES", {"inactivity_timeout": "35001"}),
        ("GNMI", "gnmi", {"port": "0"}),
        ("GNMI", "gnmi", {"port": "65536"}),
        ("GNMI", "gnmi", {"log_level": "101"}),
        ("GNMI", "gnmi", {"crl_expire_duration": "4294967296"}),
        ("GNMI", "gnmi", {"port": "057400"}),
    ],
)
def test_scalar_numeric_ranges_are_enforced(table, row, fields):
    with pytest.raises(ConfigError):
        parse("sonic", native(table, row, fields))


@pytest.mark.parametrize("ports", ["", "0", "65536", "22,22", "22, 2222", "22,"])
def test_ssh_port_lists_reject_empty_invalid_and_duplicate_values(ports: str):
    with pytest.raises(ConfigError):
        parse("sonic", native("SSH_SERVER", "POLICIES", {"ports": ports}))


def test_ssh_ports_preserve_explicit_order_and_zero_session_boundary():
    payload = native(
        "SSH_SERVER",
        "POLICIES",
        {"ports": "2222,22", "max_sessions": "0", "inactivity_timeout": "0"},
    )
    model = parse("sonic", payload)
    ssh = model["opennv-rosetta:device"]["sonic-management"]["ssh"]
    assert ssh["ports"] == [2222, 22]
    assert ssh["max-sessions"] == ssh["inactivity-timeout"] == 0
    assert json.loads(translate("sonic", model)) == json.loads(payload)


def test_management_vrf_pair_requires_enabled_vrf_but_missing_vrf_is_reviewed():
    service = {"GNMI": {"gnmi": {"vrf": "mgmt"}}}
    model = parse("sonic", json.dumps(service))
    check = check_device("sonic", json.dumps(service))
    assert "sonic-management-vrf-prerequisite-unverified" in check.candidate.issues
    assert parse(
        "sonic",
        json.dumps({"MGMT_VRF_CONFIG": {"vrf_global": {"mgmtVrfEnabled": "true"}}, **service}),
    )
    disabled = {
        "MGMT_VRF_CONFIG": {"vrf_global": {"mgmtVrfEnabled": "false"}},
        **service,
    }
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(disabled))
    assert model["opennv-rosetta:device"]["sonic-management"]["gnmi"]["vrf"] == "mgmt"


def test_singleton_row_merge_collision_is_rejected():
    payload = native("SSH_SERVER", "POLICIES", {"ports": "22"})
    device = parse("sonic", payload)["opennv-rosetta:device"]
    existing = json.dumps({"SSH_SERVER": {"other-row": {"ports": "2222"}}})
    with pytest.raises(ConfigError, match="Duplicate SONiC table"):
        render_extensions("sonic", device, existing)


@pytest.mark.parametrize("fixture_id", ECMP_PLAN["source_fixture_ids"])
def test_ecmp_and_router_advertisement_preflight(fixture_id):
    case = CASES[fixture_id]
    payload = safe_fixture(case)
    result = validate_native(case["native"])
    assert result.unverified_tables == result.unverified_fields == result.invalid_fields == 0
    model = parse("sonic", case["native"])
    assert json.loads(translate("sonic", model)) == payload
    checked = check_device("sonic", case["native"]).candidate
    assert checked.round_trip and not checked.unresolved
    assert "sonic-fg-ecmp-pinned-yang-max-next-hops-required" not in checked.issues


@pytest.mark.parametrize("plan", [PLAN, ECMP_PLAN], ids=["management", "ecmp-ra"])
def test_campaign_capture_provenance_and_replay_match_all_nine_inputs(plan):
    capture_dir = ROOT / "fixtures/captures/sonic/campaigns" / plan["campaign_id"]
    assert plan["limits"] == PLAN["limits"]
    assert len(plan["source_fixture_ids"]) == len(set(plan["source_fixture_ids"])) == 9
    manifest = json.loads((capture_dir / "manifest.json").read_text(encoding="utf-8"))
    for key in (
        "artifact_sha256",
        "image_config_id",
        "build_label",
        "source_revision",
        "campaign_id",
    ):
        assert manifest[key] == plan[key]
    assert manifest["failed"] == 0 and manifest["passed"] == 9
    assert [entry["case_id"] for entry in manifest["cases"]] == plan["source_fixture_ids"]

    for entry in manifest["cases"]:
        fixture_id = entry["case_id"]
        expected = safe_fixture(CASES[fixture_id])
        capture = json.loads((capture_dir / f"{fixture_id}.json").read_text(encoding="utf-8"))
        assert capture["status"] == entry["status"] == "passed"
        assert capture["issues"] == []
        digest = hashlib.sha256(canonical_input(expected)).hexdigest()
        assert capture["input_sha256"] == entry["input_sha256"] == digest
        assert capture["expected_config"] == expected == capture["sanitized_readback_config"]
        assert capture["artifact"]["sha256"] == plan["artifact_sha256"]
        provenance = capture["provenance"]
        assert provenance["campaign_id"] == plan["campaign_id"]
        assert provenance["source_fixture_id"] == fixture_id
        assert provenance["source_revision"] == plan["source_revision"]
        assert provenance["database"] == "CONFIG_DB"
        assert provenance["isolated_container"]["network"] == "none"
        observed = json.dumps(capture["sanitized_readback_config"])
        assert parse("sonic", observed) == parse("sonic", CASES[fixture_id]["native"])
        assert json.loads(translate("sonic", parse("sonic", observed))) == expected
