from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

from opennv_rosetta import parse, translate

ROOT = Path(__file__).parents[2]
MODULE_PATH = ROOT / "lab/sonic/buffer_wred.py"
RUNNER_PATH = ROOT / "lab/sonic/run.sh"
SPEC = importlib.util.spec_from_file_location("sonic_buffer_wred", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
BUFFER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BUFFER)


def _expected():
    return BUFFER.read_plan()["expected_config"]


def test_fixed_plan_is_digest_pinned_and_only_has_allowlisted_buffers_tables():
    plan = BUFFER.read_plan()
    assert plan["case_id"] == "sonic-buffer-wred-v1"
    assert set(plan["expected_config"]) == {
        "BUFFER_POOL",
        "BUFFER_PROFILE",
        "BUFFER_PG",
        "BUFFER_QUEUE",
        "SCHEDULER",
        "WRED_PROFILE",
        "QUEUE",
    }
    model = parse("sonic", json.dumps(plan["expected_config"]))
    assert json.loads(translate("sonic", model)) == plan["expected_config"]
    with pytest.raises(ValueError):
        BUFFER.read_plan(Path(__file__))


def test_shell_entrypoint_reuses_isolation_and_owned_cleanup_guards():
    runner = RUNNER_PATH.read_text(encoding="utf-8")
    assert "buffer-wred) shift; run_buffer_wred" in runner
    assert "trap probe_cleanup EXIT" in runner
    assert 'verify_container_isolation "$cid" "$RUN_TOKEN"' in runner
    assert "--network none --cpus 1 --memory 3g --memory-swap 3g" in runner
    assert 'cleanup_owned_id "$cid" "$RUN_TOKEN"' in runner


def test_mock_console_roundtrip_uses_only_guest_redis_socket_db4_and_cfggen(tmp_path):
    payload = tmp_path / "input.json"
    readback = tmp_path / "readback.json"
    result = tmp_path / "result.json"
    payload.write_text(json.dumps(_expected()), encoding="utf-8")
    commands = []
    actual = json.loads(json.dumps(_expected()))
    actual["DEVICE_METADATA"] = {"localhost": {"hostname": "outside-scope"}}
    actual["BUFFER_POOL"]["LAB_INGRESS"]["unprovided_field"] = "extra"

    def fake(command, timeout):
        commands.append((command, timeout))
        if "EXISTS" in command:
            return "0"
        if "--print-data" in command:
            return json.dumps(actual)
        return ""

    report = BUFFER.roundtrip("a" * 64, payload, readback, result, fake)
    assert report["status"] == "passed"
    assert len(commands) == 5
    assert commands[0][0][1:9] == [
        "exec",
        "a" * 64,
        "redis-cli",
        "-s",
        BUFFER.SOCKET,
        "-n",
        "4",
        "EXISTS",
    ]
    assert set(commands[0][0][9:]) == {
        f"{t}|{key}" for t, rows in _expected().items() for key in rows
    }
    assert commands[1][0][-5:] == ["-n", "4", "SET", "CONFIG_DB_INITIALIZED", "1"]
    assert commands[2][0][1:3] == ["cp", str(payload)]
    assert "sonic-cfggen" in commands[3][0]
    assert commands[3][0][commands[3][0].index("timeout") + 1] == "30s"
    assert all(command[0][0] == "docker" for command in commands)
    assert json.loads(readback.read_text()) == _expected()


def test_capture_exports_only_supplied_rows_and_fields(tmp_path):
    expected = _expected()
    cache = tmp_path / "cache"
    cache.mkdir()
    (cache / f"{BUFFER.CASE_ID}.json").write_text(json.dumps(expected), encoding="utf-8")
    actual = json.loads(json.dumps(expected))
    actual["QUEUE"]["Ethernet0|3-4"]["unrelated"] = "not exported"
    actual["DEVICE_METADATA"] = {"localhost": {"hostname": "not exported"}}
    (cache / f"{BUFFER.CASE_ID}.readback.json").write_text(json.dumps(actual), encoding="utf-8")
    (cache / f"{BUFFER.CASE_ID}.result.json").write_text(
        json.dumps({"status": "passed", "issues": []}), encoding="utf-8"
    )
    output = cache / "capture.json"
    capture = BUFFER.capture(cache, output)
    assert capture["status"] == "passed"
    assert "DEVICE_METADATA" not in capture["sanitized_readback_config"]
    assert "unrelated" not in capture["sanitized_readback_config"]["QUEUE"]["Ethernet0|3-4"]
    assert capture["isolated_container"] == {
        "network": "none",
        "cpus": 1,
        "memory_bytes": 3221225472,
    }


def test_strict_readback_mismatch_is_retained_without_observed_value(tmp_path):
    expected = _expected()
    cache = tmp_path / "cache"
    cache.mkdir()
    (cache / f"{BUFFER.CASE_ID}.json").write_text(json.dumps(expected), encoding="utf-8")
    actual = json.loads(json.dumps(expected))
    actual["WRED_PROFILE"]["LAB_WRED"]["ecn"] = "ecn_all"
    (cache / f"{BUFFER.CASE_ID}.readback.json").write_text(json.dumps(actual), encoding="utf-8")
    issues = BUFFER.compare(expected, actual)
    (cache / f"{BUFFER.CASE_ID}.result.json").write_text(
        json.dumps({"status": "failed", "issues": issues}), encoding="utf-8"
    )
    report = BUFFER.capture(cache, cache / "capture.json")
    assert report["status"] == "failed"
    assert report["issues"] == ["WRED_PROFILE:LAB_WRED:ecn:unequal"]
    assert "ecn_all" not in json.dumps(report)


def test_plan_tampering_and_output_collisions_fail_closed(tmp_path):
    plan_path = tmp_path / "plan.json"
    plan = json.loads(BUFFER.PLAN.read_text(encoding="utf-8"))
    plan["expected_config"]["DEVICE_METADATA"] = {"localhost": {"hostname": "bad"}}
    plan_path.write_text(json.dumps(plan), encoding="utf-8")
    with pytest.raises(ValueError):
        BUFFER.read_plan(plan_path)
    expected_path = tmp_path / "exists.json"
    expected_path.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError):
        BUFFER.roundtrip(
            "a" * 64, expected_path, tmp_path / "readback", tmp_path / "result", lambda *_: ""
        )


@pytest.mark.parametrize("response", ["1", "9", "", "ERR no socket"])
def test_collision_stops_before_any_write(tmp_path, response):
    path = tmp_path / "input.json"
    path.write_text(json.dumps(_expected()))

    def query(command, timeout):
        assert "EXISTS" in command
        return response

    with pytest.raises(ValueError, match="collision"):
        BUFFER.roundtrip("a" * 64, path, tmp_path / "readback", tmp_path / "result", query)


def test_tampered_input_aborts_before_guest_contact(tmp_path):
    path = tmp_path / "input.json"
    path.write_text('{"LAB":{"unexpected":"x"}}')
    with pytest.raises(ValueError, match="differs"):
        BUFFER.roundtrip(
            "a" * 64,
            path,
            tmp_path / "readback",
            tmp_path / "result",
            lambda *_: pytest.fail("guest accessed"),
        )


def test_standalone_guest_identity_requires_owned_run_and_no_port_bindings(monkeypatch):
    good = f"/opennv-rosetta-lab {BUFFER.EXPECTED_IMAGE} lab-sonic 10-11-12 0 none false 0 1000000000 3221225472 3221225472"
    reply = good
    monkeypatch.setattr(BUFFER, "_command", lambda *_: reply)
    BUFFER._check_container("b" * 64, "10-11-12")
    for reply in [
        good.replace("10-11-12", "10-11-99"),
        good.replace("0 none", "1 none"),
        good.replace("none", "bridge"),
    ]:
        with pytest.raises(ValueError, match="isolation"):
            BUFFER._check_container("b" * 64, "10-11-12")


def test_prepare_cli_pins_image_and_rejects_reused_output(monkeypatch, tmp_path):
    plan = BUFFER.read_plan()
    cache = tmp_path / "trial"
    argv = [
        "buffer_wred.py",
        "prepare",
        plan["artifact_sha256"],
        plan["image_config_id"],
        str(cache),
    ]
    monkeypatch.setattr(BUFFER.sys, "argv", argv[:-1])
    assert BUFFER.main() == 2
    monkeypatch.setattr(BUFFER.sys, "argv", [*argv[:3], "sha256:" + "0" * 64, str(cache)])
    assert BUFFER.main() == 1 and not cache.exists()
    monkeypatch.setattr(BUFFER.sys, "argv", argv)
    assert BUFFER.main() == 0
    assert json.loads((cache / f"{BUFFER.CASE_ID}.json").read_text()) == plan["expected_config"]
    assert BUFFER.main() == 1


def test_vs_readback_matches_entire_buffer_case_and_pinned_image():
    import hashlib

    path = ROOT / "fixtures/captures/sonic/buffers/trial-1.json"
    record = json.loads(path.read_text())
    plan = BUFFER.read_plan()
    assert record["status"] == "passed" and record["issues"] == []
    assert record["database"] == "CONFIG_DB" and record["redis_database_id"] == 4
    for name in ("source_revision", "artifact_sha256", "image_config_id"):
        assert record[name] == plan[name]
    observed = record["sanitized_readback_config"]
    assert observed == record["expected_config"] == plan["expected_config"]
    raw = json.dumps(plan["expected_config"], indent=2) + "\n"
    assert hashlib.sha256(raw.encode()).hexdigest() == record["input_sha256"]
    model = parse("sonic", json.dumps(observed))
    assert model == parse("sonic", raw)
    assert json.loads(translate("sonic", model)) == observed
