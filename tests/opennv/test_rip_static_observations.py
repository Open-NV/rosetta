"""Verify independently committed RIP redistribution policy observations."""

import json
from datetime import datetime
from hashlib import sha256
from pathlib import Path

import pytest

from opennv_rosetta import check_device, parse
from opennv_rosetta.references import check_references

ROOT = Path(__file__).resolve().parents[2]
PINS = {
    ("eos", 1): "5e5de1ab7f9303f496093ce01578a4d66d82249237cc1103d638447be1e49b5b",
    ("eos", 2): "6231aca65546bb8873cef32edf9b7b94abeb8c7c6105714e6b39c3aebba636d6",
    ("eos", 3): "64ab9e4dbe21700a31a3a62e571c395e24506967a3cd4c9ad64df70f89ff9cb5",
    ("eos", 4): "8ca21044d043770569cef193fc5b3a051babc6a5230f5fc8a9be7bca24aa8302",
    ("vyos", 1): "fb7e5a27418abc90bfb0fb36ac091af3b3e9ccd608240a42f4d3ee090accb2dd",
    ("vyos", 2): "243c4d74618a364b479efc0f3eb04768b196fa34117f280a8f73a0afbcb7fd9e",
}


@pytest.mark.parametrize("platform,trial", PINS)
def test_serial_redistribution_trial(platform, trial):
    directory = ROOT / f"fixtures/captures/{platform}/rip-static/trial-{trial}"
    raw = (directory / "provenance.json").read_bytes()
    assert sha256(raw).hexdigest() == PINS[(platform, trial)]
    meta = json.loads(raw)
    assert meta["trial"] == trial and meta["platform"] == platform
    assert datetime.fromisoformat(meta["started_utc"]) < datetime.fromisoformat(
        meta["finished_utc"]
    )
    assert meta["container"] == {
        "network": "none",
        "cpu_limit": 1,
        "memory_limit_bytes": 3221225472,
        "mounts": 0 if platform == "eos" else 3,
    }
    assert meta["removed"] is True
    assert all(
        meta[k] is False for k in ("route_export_tested", "forwarding_tested", "startup_saved")
    )
    assert meta["artifact_sha256"] == {
        p.name: sha256(p.read_bytes()).hexdigest()
        for p in directory.iterdir()
        if p.name != "provenance.json"
    }
    rows = json.loads((ROOT / f"fixtures/research/{platform}.json").read_bytes())
    native = {
        row["id"]: row["native"]
        for row in rows
        if "-rip-static-redistribution-rfc5737-" in row["id"]
    }
    assert set(native) == {f"{platform}-rip-static-redistribution-rfc5737-{n}" for n in (24, 25)}
    assert meta["candidate_sha256"] == {
        key: sha256(value.encode("ascii")).hexdigest() for key, value in native.items()
    }
    for candidate in native.values():
        assert not check_references(parse(platform, candidate))
        assert (
            "redistribution-route-export-review-required"
            in check_device(platform, candidate).candidate.issues
        )
    if platform == "eos":
        _check_eos(directory, meta, native)
    else:
        _check_vyos(directory, meta, native)


def _check_vyos(directory, meta, native):
    from lab.vyos.rip import report
    from lab.vyos.rip_static import bundle, probe

    assert meta["image"] == report.ISO and meta["iso_sha256"] == report.ISO_SHA
    assert meta["signature_verified"] is True
    result = json.loads((directory / "trial.json").read_bytes())
    if meta["trial"] == 1:
        assert (
            result["archive_sha256"]
            == "77d8a4f096327293c45ca1737f45db0d471d5a6cb4c3f78d0e60da8ed9e98eae"
        )
        assert meta["exit_status"] == 1 and result["status"] == "fail"
        assert result["reason"] == "readback" and result["last_step"] == "started"
        assert result["readback_statements"] == result["commits_confirmed"] == 0
        assert not list(directory.glob("*.set"))
        return
    assert result["archive_sha256"] == sha256(bundle.archive()).hexdigest()
    assert result["candidate_sha256"] == meta["candidate_sha256"]
    assert result["observations"]["route_export_or_neighbor_behavior_tested"] is False
    assert result["commits_confirmed"] == 2 and result["readback_statements"] == 20
    assert result["omitted_interface_parents"] == result["fixture_cases"] == list(native)
    assert result["status"] == "pass" and meta["exit_status"] == 0
    for index, cid in enumerate(result["fixture_cases"]):
        observed = (directory / f"case-{24 + index}.set").read_text()
        expected = probe.CASE_EXPECTED[index]
        assert probe.base._all_set_lines(observed) == expected[:2] + expected[3:]
        assert check_device("vyos", native[cid], readback=observed).comparison == "different"
        trimmed = (
            "\n".join(line for i, line in enumerate(native[cid].splitlines()) if i != 2) + "\n"
        )
        assert check_device("vyos", trimmed, readback=observed).comparison == "equivalent-model"
        assert (
            check_device(
                "vyos", native[cid], readback=(directory / f"case-{25 - index}.set").read_text()
            ).comparison
            != "equivalent-model"
        )


def _check_eos(directory, meta, native):
    from lab.eos.rip.static_probe import load_cases

    assert meta["version"] == "cEOSarm-lab 4.35.8M"
    report = json.loads((directory / "observations.json").read_bytes())
    assert report["serial_cli_only"] and report["network_mode"] == "none"
    assert report["traffic_generated"] is report["raw_cli_output_retained"] is False
    rows = report["candidate_cases"]
    for row, plan in zip(rows, load_cases(), strict=False):
        assert (
            row["id"] == plan["id"]
            and row["candidate_sha256"] == meta["candidate_sha256"][row["id"]]
        )
        assert row["baseline"]["status"] == "clear"
        assert row["expected_readback"] == plan["expected"] == native[row["id"]].splitlines()
    if meta["trial"] == 1:
        assert meta["exit_status"] == 1 and report["overall_status"] == "mismatches"
        (case,) = rows
        assert case["routing_setup"] == [{"index": 0, "status": "cli_rejected"}]
        assert case["commands"] == [] and case["readback"]["status"] == "different"
        return
    if meta["trial"] == 2:
        assert meta["exit_status"] == 1 and report["overall_status"] == "mismatches"
        (case,) = rows
        assert case["routing_setup"] == [
            {"index": 0, "status": "unavailable_command", "unavailable_retries": 6}
        ]
        assert case["commands"] == [] and case["readback"]["status"] == "different"
        return
    if meta["trial"] == 3:
        assert meta["exit_status"] == 1 and report["overall_status"] == "mismatches"
        (case,) = rows
        assert case["cleanup_verified"] is True and case["readback"]["extra_count"] == 1
        assert case["readback"]["missing_lines"] == [] and case["readback"]["status"] == "different"
        assert sorted(case["readback"]["matched_lines"]) == sorted(case["expected_readback"])
        return
    assert meta["exit_status"] == 0 and report["overall_status"] == "passed"
    for row, plan in zip(rows, load_cases(), strict=True):
        assert row["status"] == "passed" and row["cleanup_verified"] is True
        assert row["ip_routing_after_cleanup"] == report["ip_routing_initial"]
        assert len(row["commands"]) == len(plan["steps"])
        assert all(
            r["status"] == "accepted"
            for k in ("routing_setup", "commands", "cleanup")
            for r in row[k]
        )
        observed = row["readback"]
        assert (
            observed["status"] == "matched-with-rip-shutdown"
            and not observed["missing_lines"]
            and observed["extra_count"] == 1
        )
        assert observed["additional_settings"] == [{"scope": "router", "command": "shutdown"}]
        projection = (directory / ("selected-" + row["id"][-2:] + ".cfg")).read_text()
        assert projection.splitlines() == observed["matched_lines"] + [" shutdown"]
        assert "router rip\n" in projection
        source = native[row["id"]]
        result = check_device("eos", source, readback=projection)
        assert result.comparison == "different"
        assert "eos-rip-static-export-process-enable-review-required" in result.candidate.issues
        assert (
            check_device("eos", source + " shutdown\n", readback=projection).comparison
            == "equivalent-model"
        )
        assert (
            check_device("eos", source + " no shutdown\n", readback=projection).comparison
            == "different"
        )
        assert sorted(observed["matched_lines"]) == sorted(plan["expected"])
