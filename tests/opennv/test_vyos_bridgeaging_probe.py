from __future__ import annotations

import hashlib

import pytest

from lab.vyos.bridgeaging import bundle, probe, report


def boot(progress: list[str]) -> str:
    return "\n".join(
        [
            "start " + hashlib.sha256(bundle.archive()).hexdigest(),
            "login",
            "shell",
            "verified",
            "started",
            *progress,
        ]
    )


def success(zero="absent") -> str:
    return boot(
        [
            "ROSETTA_PREFLIGHT",
            "ROSETTA_SET_OK",
            "ROSETTA_COMMITTED",
            "ROSETTA_READBACK " + ",".join("0" for _ in probe.CANDIDATE.splitlines()),
            "ROSETTA_TOPOLOGY",
            "ROSETTA_CLOCK 100",
            "ROSETTA_SYSFS 50 10 1000 100",
            "ROSETTA_SYSFS 51 300 30000 100",
            "ROSETTA_SYSFS 52 0 0 100",
            "ROSETTA_PING 50 1",
            "ROSETTA_FDB 50 present",
            "ROSETTA_AGED 50 absent 10100",
            "ROSETTA_PING 52 1",
            "ROSETTA_FDB 52 " + zero,
            "ROSETTA_CLEANUP",
            "ROSETTA_COMPLETE",
            "exit " + ("1" if zero == "present" else "0"),
        ]
    )


def test_bundle_is_deterministic_and_only_contains_probe_and_fixed_helper():
    payload = bundle.archive()
    assert payload == bundle.archive()
    import io
    import zipfile

    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        assert archive.namelist() == ["__main__.py", "fixed.py"]
        assert archive.read("__main__.py") == (bundle.ROOT / "probe.py").read_bytes()


def test_readback_masks_are_publicly_roundtrippable_and_reject_drift():
    lines = probe.CANDIDATE.splitlines()
    mask = probe.encode_readback(lines)
    assert report.decode_mask(mask) == "\n".join(lines) + "\n"
    quoted = [line.replace("br50", "'br50'") for line in lines]
    assert probe.encode_readback(quoted) != mask
    with pytest.raises(probe.Failed):
        probe.encode_readback([*lines[:-1], "set interfaces bridge br52 aging 9"])
    with pytest.raises(probe.Failed):
        probe.encode_readback([*lines, "set interfaces bridge br50 aging 11"])


def test_success_reports_separate_scopes_and_observed_zero_behavior():
    result, files = report.decode(success(), 0)
    assert result["status"] == "matched"
    assert result["evidence"]["br50"] == {
        "aging_seconds": 10,
        "sysfs_clock_t": 1000,
        "user_hz": 100,
        "fdb": "aged_out",
        "elapsed_ms": 10100,
    }
    assert result["evidence"]["br51"] == {
        "aging_seconds": 300,
        "sysfs_clock_t": 30000,
        "user_hz": 100,
    }
    assert result["evidence"]["br52"]["fdb"] == "absent"
    assert files["running-readback.set"].splitlines() == probe.CANDIDATE.splitlines()
    from pathlib import Path

    assert (Path(__file__).resolve().parents[2] / "lab/vyos/bridgeaging/candidate.set").read_text(
        "ascii"
    ) == probe.CANDIDATE
    mismatch, _ = report.decode(success("present"), 1)
    assert mismatch["status"] == "mismatch"
    assert mismatch["evidence"]["br52"]["fdb"] == "present"


def test_invalid_scope_timing_or_marker_order_is_rejected():
    with pytest.raises(ValueError):
        report.decode(
            success().replace("ROSETTA_SYSFS 51 300 30000 100", "ROSETTA_SYSFS 51 300 29999 100"), 0
        )
    with pytest.raises(ValueError):
        report.decode(
            success().replace("ROSETTA_AGED 50 absent 10100", "ROSETTA_AGED 50 absent 500"), 0
        )
    with pytest.raises(ValueError):
        report.decode(success().replace("ROSETTA_PING 52 1\n", ""), 0)


def test_fixed_guest_failure_and_boot_failures_are_closed():
    failed = report.decode(boot(["ROSETTA_FAIL sysfs"]), 1)[0]
    assert failed["status"] == "incomplete" and failed["reason"] == "sysfs"
    after_commit = report.decode(
        boot(["ROSETTA_PREFLIGHT", "ROSETTA_SET_OK", "ROSETTA_COMMITTED", "ROSETTA_FAIL show"]), 1
    )[0]
    assert after_commit["status"] == "incomplete" and after_commit["reason"] == "show"
    boot_failed = "\n".join(
        ["start " + hashlib.sha256(bundle.archive()).hexdigest(), "login", "shell", "fail digest"]
    )
    assert report.decode(boot_failed, 1)[0]["reason"] == "digest"
    with pytest.raises(ValueError):
        report.decode(boot(["ROSETTA_FAIL shell"]), 1)


@pytest.mark.parametrize("key,state", [("ifname", ""), ("dev", "reachable"), ("ifname", "stale")])
def test_dynamic_fdb_rows(monkeypatch, key, state):
    import json

    peer = "02:00:00:00:50:02"
    entry = {"mac": peer, key: "eth0", "master": "br50", "flags": ["master"], "state": state}

    def lookup(rows):
        monkeypatch.setattr(probe, "run", lambda *args: json.dumps(rows))
        return probe.fdb("br50", "eth0", peer)

    assert lookup([entry])
    assert not lookup([{**entry, "mac": "02:00:00:00:50:03"}])
    for malformed in (
        [entry, entry],
        [{**entry, "state": "permanent"}],
        [{**entry, "flags": ["static"]}],
        [{**entry, "master": "br52"}],
        [{**entry, "dev": "eth1"}],
        [{**entry, "ifname": "eth1"}],
        [{"mac": peer}],
        [{}],
        {},
    ):
        with pytest.raises(probe.Failed):
            lookup(malformed)
