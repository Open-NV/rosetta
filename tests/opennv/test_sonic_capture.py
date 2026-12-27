import hashlib
import importlib.util
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
FIXTURES = ROOT / "fixtures" / "research" / "sonic.json"
CAPTURES = ROOT / "fixtures" / "captures" / "sonic"
READBACK_MODULE = ROOT / "lab" / "sonic" / "verify_readback.py"

_SPEC = importlib.util.spec_from_file_location("verify_readback", READBACK_MODULE)
assert _SPEC is not None and _SPEC.loader is not None
_READBACK = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_READBACK)


def _fixture_payloads():
    return {
        row["id"]: json.loads(row["native"])
        for row in json.loads(FIXTURES.read_text(encoding="utf-8"))
    }


def test_actual_sonic_capture_manifest_matches_recorded_batch():
    manifest = json.loads((CAPTURES / "manifest.json").read_text(encoding="utf-8"))
    fixtures = _fixture_payloads()
    # The research collection can grow independently of the frozen lab run.
    expected_ids = {file.stem for file in CAPTURES.glob("*.json") if file.name != "manifest.json"}
    assert expected_ids <= fixtures.keys()
    assert all("macsec" not in table.lower() for key in expected_ids for table in fixtures[key])
    captured_ids = {case["case_id"] for case in manifest["cases"]}

    assert manifest["passed"] == len(expected_ids) == 28
    assert manifest["failed"] == 0
    assert captured_ids == expected_ids
    assert len(captured_ids) == len(manifest["cases"])


def test_each_capture_matches_fixture_and_every_actual_readback_field():
    fixtures = _fixture_payloads()
    manifest = json.loads((CAPTURES / "manifest.json").read_text(encoding="utf-8"))
    digest = manifest["artifact_sha256"]
    assert re.fullmatch(r"[0-9a-f]{64}", digest)

    for case in manifest["cases"]:
        fixture_id = case["case_id"]
        capture = json.loads((CAPTURES / f"{fixture_id}.json").read_text(encoding="utf-8"))
        expected = fixtures[fixture_id]
        staged_bytes = (json.dumps(expected, indent=2) + "\n").encode("utf-8")

        assert capture["schema"] == "opennv-rosetta-sonic-configdb-capture/v1"
        assert capture["case_id"] == fixture_id
        assert capture["status"] == "passed"
        assert capture["artifact"]["sha256"] == digest
        assert capture["artifact"]["config_id"] == manifest["config_id"]
        assert capture["artifact"]["build_label"] == manifest["build_label"]
        assert capture["input_sha256"] == case["input_sha256"]
        assert capture["provenance"]["source_revision"].startswith(
            manifest["build_label"].split("-")[-1]
        )
        assert capture["input_sha256"] == hashlib.sha256(staged_bytes).hexdigest()
        assert capture["expected_config"] == expected
        assert capture["sanitized_readback_config"] == expected
        assert capture["issues"] == []

        provenance = capture["provenance"]
        assert provenance["database"] == "CONFIG_DB"
        assert provenance["redis_database_id"] == 4
        assert provenance["redis_socket"] == "/var/run/redis/redis.sock"
        assert provenance["isolated_container"] == {
            "network": "none",
            "cpus": 1,
            "memory_bytes": 3221225472,
        }
        assert re.fullmatch(r"[0-9a-f]{40}", provenance["source_revision"])


def test_actual_acl_roundtrips_are_included_and_macsec_is_excluded():
    manifest = json.loads((CAPTURES / "manifest.json").read_text(encoding="utf-8"))
    ids = {case["case_id"] for case in manifest["cases"]}

    assert {"sonic-acl-table-rule", "sonic-acl-ipv6"} <= ids
    assert not any("macsec" in fixture_id for fixture_id in ids)


@pytest.mark.parametrize(
    ("expected_value", "actual_value"),
    [(True, 1), (False, 0), (1, 1.0)],
)
def test_readback_requires_strict_json_scalar_types(expected_value, actual_value):
    expected = {"PORT": {"Ethernet0": {"admin_status": expected_value}}}
    actual = {"PORT": {"Ethernet0": {"admin_status": actual_value}}}

    assert _READBACK.compare(expected, actual) == ["PORT:Ethernet0:admin_status:unequal"]


def test_readback_distinguishes_missing_row_from_empty_row():
    expected = {"PORTCHANNEL_MEMBER": {"PortChannel10|Ethernet0": {}}}

    assert _READBACK.compare(expected, {"PORTCHANNEL_MEMBER": {}}) == [
        "PORTCHANNEL_MEMBER:PortChannel10|Ethernet0:missing-row"
    ]
    assert _READBACK.compare(expected, expected) == []


def test_readback_allows_extra_rows_and_fields_outside_provided_fields():
    expected = {"PORT": {"Ethernet0": {"admin_status": "up"}}}
    actual = {
        "PORT": {
            "Ethernet0": {"admin_status": "up", "mtu": "9100"},
            "Ethernet4": {"admin_status": "down"},
        },
        "DEVICE_METADATA": {"localhost": {"hwsku": "synthetic"}},
    }

    assert _READBACK.compare(expected, actual) == []


@pytest.mark.parametrize(
    ("expected", "actual", "issue"),
    [
        ([], {}, "expected:invalid-config"),
        ({}, [], "actual:invalid-config"),
        ({"PORT": []}, {}, "expected:invalid-table"),
        ({"PORT": {"Ethernet0": []}}, {"PORT": {}}, "PORT:invalid-row"),
        (
            {"PORT": {"Ethernet0": {"admin_status": "up"}}},
            {"PORT": {"Ethernet0": []}},
            "PORT:Ethernet0:invalid-row",
        ),
    ],
)
def test_readback_rejects_invalid_shapes_without_raising(expected, actual, issue):
    assert _READBACK.compare(expected, actual) == [issue]
