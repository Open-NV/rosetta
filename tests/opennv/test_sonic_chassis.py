"""Offline scope checks for SONiC hardware settings."""

import json
from pathlib import Path

import pytest

from lab.sonic.export_campaign import safe_fixture
from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.sonic_paths import validate

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "lab/sonic"
PLAN = json.loads((LAB / "campaign-chassis-9.json").read_text())
THERMAL = json.loads((LAB / "campaign-thermal-4.json").read_text())
CASES = {
    item["id"]: item for item in json.loads((ROOT / "fixtures/research/sonic.json").read_text())
}
PORT = {
    "core_index": "0",
    "core_port_index": "65535",
    "num_voq": "8",
    "speed": "800000",
    "switch_id": "65535",
    "system_port_id": "4294967295",
}
KEY = "linecard02|asic0|Ethernet8"


def native(table, name, fields):
    return json.dumps({table: {name: fields}})


def test_complete_fixed_plan_pins_image_and_resource_limits():
    previous = json.loads((LAB / "campaign-flex-30.json").read_text())
    assert PLAN["campaign_id"] == "sonic-chassis-9"
    for key in ("artifact_sha256", "image_config_id", "build_label", "source_revision", "limits"):
        assert PLAN[key] == THERMAL[key] == previous[key]
    assert len(set(PLAN["source_fixture_ids"])) == len(PLAN["source_fixture_ids"]) == 9
    assert THERMAL["campaign_id"] == "sonic-thermal-4"
    ids = PLAN["source_fixture_ids"] + THERMAL["source_fixture_ids"]
    assert len(ids) == len(set(ids)) == 13
    assert set(ids) == {k for k in CASES if k.startswith("sonic-chassis-")}


@pytest.mark.parametrize("name", PLAN["source_fixture_ids"] + THERMAL["source_fixture_ids"])
def test_plan_inputs_are_in_schema_and_roundtrip_exactly(name):
    case = CASES[name]
    assert safe_fixture(case)
    payload = case["native"]
    result = validate(payload)
    assert result.unverified_tables == result.unverified_fields == result.invalid_fields == 0
    model = parse("sonic", payload)
    assert model["opennv-rosetta:device"]["sonic-chassis"]["profile"] == "sonic"
    assert json.loads(translate("sonic", model)) == json.loads(payload)


@pytest.mark.parametrize(
    "field,value",
    [
        ("core_index", "8"),
        ("core_port_index", "65536"),
        ("num_voq", "0"),
        ("num_voq", "9"),
        ("speed", "0"),
        ("speed", "800001"),
        ("switch_id", "-1"),
        ("system_port_id", "4294967296"),
        ("speed", True),
        ("speed", 100),
        ("speed", "01000"),
        ("field", "1"),
        ("switch_id", "１２"),
        ("switch_id", "1\n"),
    ],
)
def test_unknown_or_out_of_range_fields(field, value):
    with pytest.raises(ConfigError):
        parse("sonic", native("SYSTEM_PORT", KEY, {**PORT, field: value}))


@pytest.mark.parametrize(
    "badkey",
    [
        "linecard01|asic100|Ethernet1",
        "host|asic1|PortChannel0",
        "host|asic|Ethernet1",
        "host||Ethernet1",
        "host|asic3|Ethernet0|other",
        "a" * 64 + "|asic3|Ethernet0",
        "|asic1|Ethernet0",
    ],
)
def test_unqualified_system_port_keys(badkey):
    with pytest.raises(ConfigError):
        parse("sonic", native("SYSTEM_PORT", badkey, PORT))


def test_multiple_namespaces_and_unique_global_ids():
    good = native("SYSTEM_PORT", KEY, PORT)
    assert json.loads(translate("sonic", parse("sonic", good))) == json.loads(good)
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps({"SYSTEM_PORT": {KEY: PORT, "linecard01|asic1|Ethernet8": PORT}}))
    partial = PORT.copy()
    del partial["speed"]
    with pytest.raises(ConfigError):
        parse("sonic", native("SYSTEM_PORT", KEY, partial))


@pytest.mark.parametrize(
    "name,fields",
    [
        ("FABRIC-CARD0", {"power_on_delay": "1"}),
        ("DPU0", {"graceful_shutdown_timeout": "0"}),
        ("LINE-CARD1", {"admin_status": "enable"}),
        ("HOST", {"admin_status": "up"}),
        ("SWITCH-HOST", {"power_on_delay": "4294967296"}),
        ("DPU", {"admin_status": "down"}),
        ("SWITCH-HOST", {"power-on-delay": "15"}),
    ],
)
def test_module_scope(name, fields):
    with pytest.raises(ConfigError):
        parse("sonic", native("CHASSIS_MODULE", name, fields))


def test_zero_timeout_is_distinct_from_omitted_fields_and_can_only_appear_on_host():
    data = native("CHASSIS_MODULE", "SWITCH-HOST", {"graceful_shutdown_timeout": "0"})
    model = parse("sonic", data)
    assert json.loads(translate("sonic", model)) == json.loads(data)
    model["opennv-rosetta:device"]["sonic-chassis"]["module"][0]["name"] = "LINE-CARD2"
    with pytest.raises(ConfigError):
        translate("sonic", model)


@pytest.mark.parametrize("value", ["0", "1000", "-1", "10 ", "1.0", "1e2", "", None, "９", True])
def test_invalid_poll_interval(value):
    with pytest.raises(ConfigError):
        parse("sonic", native("ASIC_SENSORS", "ASIC_SENSORS_POLLER_INTERVAL", {"interval": value}))


def test_all_three_tables_can_coexist_without_inventing_defaults():
    data = {
        "CHASSIS_MODULE": {"DPU3": {"admin_status": "down"}},
        "ASIC_SENSORS": {"ASIC_SENSORS_POLLER_STATUS": {"admin_status": "disable"}},
        "SYSTEM_PORT": {KEY: PORT},
    }
    model = parse("sonic", json.dumps(data))
    assert json.loads(translate("sonic", model)) == data
    poller = model["opennv-rosetta:device"]["sonic-chassis"]["thermal-poller"]
    assert poller == {"enabled": False}
    poller["enabled"] = 0
    with pytest.raises(ConfigError):
        translate("sonic", model)


def test_each_checked_in_vs_capture_matches_the_tested_input():
    import hashlib

    from lab.sonic.export_campaign import canonical_input

    folder = ROOT / "fixtures/captures/sonic/campaigns" / PLAN["campaign_id"]
    manifest = json.loads((folder / "manifest.json").read_text())
    for key in (
        "artifact_sha256",
        "image_config_id",
        "build_label",
        "source_revision",
        "campaign_id",
    ):
        assert manifest[key] == PLAN[key]
    assert manifest["failed"] == 0 and manifest["passed"] == 9
    assert [c["case_id"] for c in manifest["cases"]] == PLAN["source_fixture_ids"]
    for entry in manifest["cases"]:
        name = entry["case_id"]
        payload = json.loads(CASES[name]["native"])
        capture = json.loads((folder / (name + ".json")).read_text())
        assert capture["status"] == entry["status"] == "passed" and not capture["issues"]
        assert (
            capture["input_sha256"]
            == entry["input_sha256"]
            == hashlib.sha256(canonical_input(payload)).hexdigest()
        )
        assert capture["expected_config"] == payload == capture["sanitized_readback_config"]
        assert capture["artifact"]["sha256"] == PLAN["artifact_sha256"]
