#!/usr/bin/env python3
"""Export a completed SONiC campaign into a new, isolated capture directory.

The input readbacks remain in the private runner cache. This exporter writes
only fixture-selected rows and fields, preserves JSON scalar types, and refuses
to overwrite an existing campaign directory or frozen capture.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "fixtures" / "research" / "sonic.json"
CAPTURES = ROOT / "fixtures" / "captures" / "sonic"
VERIFY_PATH = Path(__file__).with_name("verify_readback.py")
ARTIFACT_ENDPOINT = (
    "https://sonic-build.azurewebsites.net/api/sonic/artifacts?branchName=master"
    "&platform=vs&target=target/docker-sonic-vs.gz"
)


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def canonical_input(payload: dict[str, Any]) -> bytes:
    return (json.dumps(payload, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def project_readback(expected: dict[str, Any], actual: Any) -> dict[str, Any]:
    """Keep only fixture-provided paths, copying observed JSON values verbatim."""
    projected: dict[str, Any] = {}
    if not isinstance(actual, dict):
        return projected
    for table, rows in expected.items():
        actual_rows = actual.get(table)
        if not isinstance(actual_rows, dict):
            continue
        for key, fields in rows.items():
            observed = actual_rows.get(key)
            if not isinstance(observed, dict):
                continue
            kept = {field: observed[field] for field in fields if field in observed}
            if kept:
                projected.setdefault(table, {})[key] = kept
            elif not fields and key in actual_rows:
                projected.setdefault(table, {})[key] = {}
    return projected


def load_compare():
    spec = importlib.util.spec_from_file_location("sonic_verify_readback", VERIFY_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError("Could not load readback verifier")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.compare


def safe_fixture(row: dict[str, Any]) -> dict[str, Any]:
    if not re.fullmatch(r"sonic-[a-z0-9-]+", row.get("id", "")):
        raise ValueError("invalid fixture id")
    payload = json.loads(row["native"])
    if not isinstance(payload, dict) or any("macsec" in str(key).lower() for key in payload):
        raise ValueError("unsupported fixture payload")
    encoded = json.dumps(payload).lower()
    if any(marker in encoded for marker in ("password", "secret", "auth_key", "private_key")):
        raise ValueError("credential-like fixture excluded")
    return payload


def main() -> int:
    if len(sys.argv) != 4:
        print("usage: export_campaign.py CAMPAIGN.json PRIVATE_CACHE OUTPUT_DIR", file=sys.stderr)
        return 2
    campaign_path, cache_arg, output_arg = map(Path, sys.argv[1:])
    cache = cache_arg.expanduser().resolve()
    output = output_arg.expanduser().resolve()
    try:
        campaign = read_json(campaign_path)
        fixtures = read_json(FIXTURES)
    except (OSError, UnicodeError, json.JSONDecodeError):
        print("Campaign or fixture JSON could not be read.", file=sys.stderr)
        return 2
    if campaign.get("schema") != "opennv-rosetta-sonic-campaign/v1":
        print("Unsupported campaign schema.", file=sys.stderr)
        return 2
    campaign_id = campaign.get("campaign_id", "")
    ids = campaign.get("source_fixture_ids")
    artifact_sha = campaign.get("artifact_sha256", "")
    config_id = campaign.get("image_config_id", "")
    build_label = campaign.get("build_label", "")
    source_revision = campaign.get("source_revision", "")
    if (
        not re.fullmatch(r"sonic-[a-z0-9-]+", campaign_id)
        or not re.fullmatch(r"[0-9a-f]{64}", artifact_sha)
        or not re.fullmatch(r"sha256:[0-9a-f]{64}", config_id)
        or not re.fullmatch(r"[0-9a-f]{40}", source_revision)
        or not isinstance(ids, list)
        or len(ids) != len(set(ids))
    ):
        print("Campaign metadata is invalid.", file=sys.stderr)
        return 2
    allowed_output = (CAPTURES / "campaigns").resolve()
    if not output.is_relative_to(allowed_output):
        print(
            "Campaign output must stay under fixtures/captures/sonic/campaigns/.", file=sys.stderr
        )
        return 2
    existing_manifest = CAPTURES / "manifest.json"
    frozen_ids: set[str] = set()
    try:
        frozen_ids = {case["case_id"] for case in read_json(existing_manifest)["cases"]}
    except (OSError, KeyError, TypeError, json.JSONDecodeError):
        print("Frozen capture manifest could not be read.", file=sys.stderr)
        return 2
    by_id = {row.get("id"): row for row in fixtures if isinstance(row, dict)}
    if any(fixture_id in frozen_ids for fixture_id in ids):
        print("Campaign overlaps the frozen capture set; refusing export.", file=sys.stderr)
        return 2
    if output.exists():
        print("Campaign output directory exists; refusing to overwrite it.", file=sys.stderr)
        return 2

    compare = load_compare()
    cases: list[dict[str, Any]] = []
    outputs: list[tuple[Path, dict[str, Any]]] = []
    for fixture_id in ids:
        row = by_id.get(fixture_id)
        if row is None:
            print("Campaign references an unknown fixture ID.", file=sys.stderr)
            return 2
        try:
            expected = safe_fixture(row)
            payload_path = cache / f"{fixture_id}.json"
            readback_path = cache / f"{fixture_id}.readback.json"
            result_path = cache / f"{fixture_id}.result.json"
            staged = read_json(payload_path)
            actual = read_json(readback_path)
            runner_result = read_json(result_path)
            issues = compare(expected, actual)
            if staged != expected:
                issues.append("input:fixture-changed")
            if runner_result.get("status") != "passed":
                issues.append("runner:reported-failed")
            if runner_result.get("issues"):
                issues.extend(f"runner:{issue}" for issue in runner_result["issues"])
            input_hash = hashlib.sha256(canonical_input(expected)).hexdigest()
            sanitized = project_readback(expected, actual)
            status = "passed" if not issues else "failed"
            capture = {
                "schema": "opennv-rosetta-sonic-configdb-capture/v1",
                "case_id": fixture_id,
                "status": status,
                "input_sha256": input_hash,
                "artifact": {
                    "endpoint": ARTIFACT_ENDPOINT,
                    "branch": "master",
                    "target": "docker-sonic-vs.gz",
                    "sha256": artifact_sha,
                    "image_tag": "docker-sonic-vs:latest",
                    "platform_notice": "linux/amd64 image run under linux/arm64 host emulation",
                    "build_label": build_label,
                    "config_id": config_id,
                },
                "provenance": {
                    "source_repository": "sonic-net/sonic-buildimage",
                    "source_revision": source_revision,
                    "db_config_source": (
                        f"https://github.com/sonic-net/sonic-buildimage/blob/{source_revision}/"
                        "platform/vs/docker-sonic-vs/database_config.json"
                    ),
                    "database": "CONFIG_DB",
                    "redis_database_id": 4,
                    "redis_socket": "/var/run/redis/redis.sock",
                    "isolated_container": {
                        "network": "none",
                        "cpus": 1,
                        "memory_bytes": 3221225472,
                    },
                    "campaign_id": campaign_id,
                    "source_fixture_id": fixture_id,
                    "normalization": "JSON parser types preserved; no coercion",
                },
                "expected_config": expected,
                "sanitized_readback_config": sanitized,
                "issues": issues,
            }
            outputs.append((output / f"{fixture_id}.json", capture))
            cases.append({"case_id": fixture_id, "status": status, "input_sha256": input_hash})
        except (OSError, UnicodeError, json.JSONDecodeError, ValueError, TypeError, AttributeError):
            issue = "capture:invalid-or-missing-data"
            capture = {
                "schema": "opennv-rosetta-sonic-configdb-capture/v1",
                "case_id": fixture_id,
                "status": "failed",
                "input_sha256": None,
                "artifact": {
                    "endpoint": ARTIFACT_ENDPOINT,
                    "branch": "master",
                    "target": "docker-sonic-vs.gz",
                    "sha256": artifact_sha,
                    "image_tag": "docker-sonic-vs:latest",
                    "build_label": build_label,
                    "config_id": config_id,
                },
                "provenance": {
                    "source_repository": "sonic-net/sonic-buildimage",
                    "source_revision": source_revision,
                    "campaign_id": campaign_id,
                    "source_fixture_id": fixture_id,
                },
                "expected_config": None,
                "sanitized_readback_config": {},
                "issues": [issue],
            }
            outputs.append((output / f"{fixture_id}.json", capture))
            cases.append({"case_id": fixture_id, "status": "failed", "issues": [issue]})

    manifest = {
        "schema": "opennv-rosetta-sonic-campaign-manifest/v1",
        "campaign_id": campaign_id,
        "artifact_sha256": artifact_sha,
        "image_config_id": config_id,
        "build_label": build_label,
        "source_revision": source_revision,
        "passed": sum(case["status"] == "passed" for case in cases),
        "failed": sum(case["status"] == "failed" for case in cases),
        "cases": cases,
    }
    output.mkdir(parents=True, exist_ok=False)
    for path, capture in outputs:
        path.write_text(json.dumps(capture, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (output / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        f"Exported campaign into {output}: {manifest['passed']} passed, {manifest['failed']} failed."
    )
    return 0 if manifest["failed"] == 0 and manifest["passed"] == len(ids) else 1


if __name__ == "__main__":
    raise SystemExit(main())
