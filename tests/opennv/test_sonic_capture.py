import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).parents[2]
FIXTURES = ROOT / "fixtures" / "research" / "sonic.json"
CAPTURES = ROOT / "fixtures" / "captures" / "sonic"


def _fixture_payloads():
    return {
        row["id"]: json.loads(row["native"])
        for row in json.loads(FIXTURES.read_text(encoding="utf-8"))
    }


def test_actual_sonic_capture_manifest_covers_every_safe_fixture():
    manifest = json.loads((CAPTURES / "manifest.json").read_text(encoding="utf-8"))
    fixtures = _fixture_payloads()
    expected_ids = {
        fixture_id
        for fixture_id, payload in fixtures.items()
        if not any("macsec" in table.lower() for table in payload)
    }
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
