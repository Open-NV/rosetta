#!/usr/bin/env python3
"""Bounded and value-sanitized SONiC VS buffer/WRED trial support."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable

PLAN = Path(__file__).with_name("buffer-wred-plan.json")
EXPECTED_ARTIFACT = "70edc08645b119c226d217b0be2265e79af7dd9c52c23e5317e5d214f29b7f15"
EXPECTED_IMAGE = "sha256:dd6f7b5f5c96daf6bf7c4ad39420b291f21a09178dff1e4865166fe00a180934"
EXPECTED_PLAN_SHA256 = "54274b99a24d0df0340102cdf9955d6216764d4f22ac9cb5081df07836a9b518"
CASE_ID = "sonic-buffer-wred-v1"
SOCKET = "/var/run/redis/redis.sock"


def read_plan(path: Path = PLAN) -> dict[str, Any]:
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != EXPECTED_PLAN_SHA256:
        raise ValueError("plan digest mismatch")
    plan = json.loads(raw.decode("utf-8"))
    if (
        not isinstance(plan, dict)
        or plan.get("schema") != "opennv-rosetta-sonic-buffer-wred/v1"
        or plan.get("case_id") != CASE_ID
        or plan.get("artifact_sha256") != EXPECTED_ARTIFACT
        or plan.get("image_config_id") != EXPECTED_IMAGE
        or plan.get("source_revision") != "cbd805516d447590cbfaa934ee0a444a66673b2f"
    ):
        raise ValueError("plan provenance mismatch")
    config = plan.get("expected_config")
    required = {
        "BUFFER_POOL",
        "BUFFER_PROFILE",
        "BUFFER_PG",
        "BUFFER_QUEUE",
        "SCHEDULER",
        "WRED_PROFILE",
        "QUEUE",
    }
    if not isinstance(config, dict) or set(config) != required:
        raise ValueError("plan table set mismatch")
    if any(not isinstance(rows, dict) or not rows for rows in config.values()):
        raise ValueError("plan table rows invalid")
    encoded = json.dumps(config).lower()
    if any(term in encoded for term in ("password", "secret", "auth_key", "private_key", "macsec")):
        raise ValueError("credential-like value excluded")
    return plan


def compare(expected: dict[str, Any], actual: Any) -> list[str]:
    issues: list[str] = []
    if not isinstance(actual, dict):
        return ["readback:invalid-config"]
    for table, rows in expected.items():
        observed_rows = actual.get(table)
        if not isinstance(observed_rows, dict):
            issues.append(f"{table}:missing-table")
            continue
        for key, fields in rows.items():
            observed = observed_rows.get(key)
            if not isinstance(observed, dict):
                issues.append(f"{table}:{key}:missing-row")
                continue
            for name, value in fields.items():
                if name not in observed:
                    issues.append(f"{table}:{key}:{name}:missing-field")
                elif type(value) is not type(observed[name]) or value != observed[name]:
                    issues.append(f"{table}:{key}:{name}:unequal")
    return issues


def project(expected: dict[str, Any], actual: Any) -> dict[str, Any]:
    result: dict[str, Any] = {}
    if not isinstance(actual, dict):
        return result
    for table, rows in expected.items():
        observed_rows = actual.get(table)
        if not isinstance(observed_rows, dict):
            continue
        for key, fields in rows.items():
            observed = observed_rows.get(key)
            if not isinstance(observed, dict):
                continue
            kept = {
                name: observed[name]
                for name, value in fields.items()
                if name in observed
                and type(value) is type(observed[name])
                and value == observed[name]
            }
            if kept:
                result.setdefault(table, {})[key] = kept
    return result


def _command(command: list[str], timeout: int) -> str:
    completed = subprocess.run(
        command, capture_output=True, text=True, timeout=timeout, check=False
    )
    if completed.returncode:
        raise RuntimeError("command failed")
    return completed.stdout


def _check_container(container_id: str, run_token: str):
    if not re.fullmatch(r"[0-9]+-[0-9]+-[0-9]+", run_token):
        raise ValueError("missing owned run token")
    if not re.fullmatch(r"[a-f0-9]{64}", container_id):
        raise ValueError("container id invalid")
    summary = _command(
        [
            "docker",
            "inspect",
            "--format",
            '{{.Name}} {{.Image}} {{index .Config.Labels "opennv.rosetta.owner"}} '
            '{{index .Config.Labels "opennv.rosetta.run"}} {{len .HostConfig.PortBindings}} '
            "{{.HostConfig.NetworkMode}} {{.HostConfig.Privileged}} {{len .Mounts}} "
            "{{.HostConfig.NanoCpus}} {{.HostConfig.Memory}} {{.HostConfig.MemorySwap}}",
            container_id,
        ],
        10,
    )
    if summary.strip() != (
        f"/opennv-rosetta-lab {EXPECTED_IMAGE} lab-sonic {run_token} 0 none false 0 "
        "1000000000 3221225472 3221225472"
    ):
        raise ValueError("wrong guest or missing isolation")


def roundtrip(
    container_id: str,
    payload_path: Path,
    readback_path: Path,
    result_path: Path,
    runner: Callable[[list[str], int], str] = _command,
    *,
    run_token: str = "",
) -> dict[str, Any]:
    if not re.fullmatch(r"[a-f0-9]{12,64}", container_id):
        raise ValueError("container id invalid")
    plan = read_plan()
    expected = plan["expected_config"]
    if not payload_path.is_file() or any(path.exists() for path in (readback_path, result_path)):
        raise ValueError("result path already exists")
    if json.loads(payload_path.read_text()) != expected:
        raise ValueError("input differs from pinned case")
    if runner is _command:
        _check_container(container_id, run_token)
    guest_path = f"/tmp/{CASE_ID}.json"
    # Every Redis command is executed in the disposable guest on its private CONFIG_DB socket.
    keys = [f"{table}|{key}" for table, rows in expected.items() for key in rows]
    conflicts = runner(
        ["docker", "exec", container_id, "redis-cli", "-s", SOCKET, "-n", "4", "EXISTS", *keys], 10
    )
    if conflicts.strip() != "0":
        raise ValueError("collision or inconclusive CONFIG_DB preflight")
    runner(
        [
            "docker",
            "exec",
            container_id,
            "redis-cli",
            "-s",
            SOCKET,
            "-n",
            "4",
            "SET",
            "CONFIG_DB_INITIALIZED",
            "1",
        ],
        10,
    )
    runner(["docker", "cp", str(payload_path), f"{container_id}:{guest_path}"], 60)
    runner(
        [
            "docker",
            "exec",
            container_id,
            "timeout",
            "30s",
            "sonic-cfggen",
            "-j",
            guest_path,
            "--write-to-db",
        ],
        40,
    )
    observed_text = runner(
        ["docker", "exec", container_id, "timeout", "30s", "sonic-cfggen", "-d", "--print-data"], 40
    )
    actual = json.loads(observed_text)
    # Keep no unrelated values, even in the local evidence directory. A missing
    # or unequal field is represented by its absence in the approved projection.
    actual = project(expected, actual)
    issues = compare(expected, actual)
    result = {
        "case_id": CASE_ID,
        "status": "passed" if not issues else "failed",
        "provided_fields": sum(
            len(fields) for rows in expected.values() for fields in rows.values()
        ),
        "issues": issues,
        "comparison": "strict JSON equality on supplied fields; extra rows allowed",
    }
    readback_path.write_text(json.dumps(actual, indent=2) + "\n", encoding="utf-8")
    result_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def capture(
    cache_dir: Path,
    output_path: Path,
) -> dict[str, Any]:
    plan = read_plan()
    expected_path = cache_dir / f"{CASE_ID}.json"
    actual_path = cache_dir / f"{CASE_ID}.readback.json"
    result_path = cache_dir / f"{CASE_ID}.result.json"
    expected = json.loads(expected_path.read_text(encoding="utf-8"))
    if expected != plan["expected_config"]:
        raise ValueError("saved input differs from pinned case")
    actual = json.loads(actual_path.read_text(encoding="utf-8"))
    result = json.loads(result_path.read_text(encoding="utf-8"))
    issues = compare(expected, actual)
    if (
        result.get("status") != ("passed" if not issues else "failed")
        or result.get("issues") != issues
    ):
        raise ValueError("stored result does not match readback")
    digest = hashlib.sha256((json.dumps(expected, indent=2) + "\n").encode()).hexdigest()
    report = {
        "schema": "opennv-rosetta-sonic-buffer-wred-capture/v1",
        "case_id": CASE_ID,
        "status": result["status"],
        "input_sha256": digest,
        "artifact_sha256": plan["artifact_sha256"],
        "image_config_id": plan["image_config_id"],
        "source_revision": plan["source_revision"],
        "database": "CONFIG_DB",
        "redis_database_id": 4,
        "isolated_container": {"network": "none", "cpus": 1, "memory_bytes": 3221225472},
        "expected_config": expected,
        "sanitized_readback_config": project(expected, actual),
        "issues": issues,
    }
    if output_path.exists():
        raise ValueError("capture output exists")
    output_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> int:
    if len(sys.argv) < 2:
        return 2
    action = sys.argv[1]
    try:
        if action == "prepare" and len(sys.argv) == 5:
            plan = read_plan()
            artifact_sha, image_id, cache_arg = sys.argv[2:]
            if artifact_sha != plan["artifact_sha256"] or image_id != plan["image_config_id"]:
                raise ValueError("image provenance mismatch")
            cache = Path(cache_arg)
            cache.mkdir(parents=True, exist_ok=False)
            path = cache / f"{CASE_ID}.json"
            path.write_text(json.dumps(plan["expected_config"], indent=2) + "\n", encoding="utf-8")
            print("Prepared fixed synthetic buffer/WRED case.")
            return 0
        if action == "roundtrip" and len(sys.argv) == 7:
            result = roundtrip(
                sys.argv[2], *(Path(item) for item in sys.argv[4:]), run_token=sys.argv[3]
            )
            print(f"{CASE_ID}: {result['status']} ({len(result['issues'])} mismatch(es)).")
            return 0 if result["status"] == "passed" else 1
        if action == "capture" and len(sys.argv) == 4:
            report = capture(Path(sys.argv[2]), Path(sys.argv[3]))
            print(f"Sanitized capture: {report['status']}.")
            return 0 if report["status"] == "passed" else 1
    except (
        OSError,
        UnicodeError,
        json.JSONDecodeError,
        ValueError,
        RuntimeError,
        subprocess.TimeoutExpired,
    ):
        print("SONiC buffer/WRED trial failed validation or a bounded command.", file=sys.stderr)
        return 1
    print("Invalid SONiC buffer/WRED command.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
