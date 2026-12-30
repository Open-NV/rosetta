"""Replay the exact cEOS declarations, readback deltas and controlled omissions."""

import csv
import hashlib
import json
from datetime import datetime
from pathlib import Path

import pytest

from lab.eos.management import probe
from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.device_check import check_device
from opennv_rosetta.eos_roles import validate

BASE = Path(__file__).resolve().parents[2]
TRIALS = BASE / "fixtures/captures/eos/management-declarations"
INPUTS = {row["id"]: row for row in json.loads((BASE / "fixtures/research/eos.json").read_bytes())}
ROLE_ID = "eos-custom-role-lab-observer-"
CONSOLE_ID = "eos-aaa-console-local-method-list"
PROMPT = "prompt"


def native(key):
    return INPUTS[key]["native"]


@pytest.mark.parametrize(
    "case",
    [
        ROLE_ID + "basic",
        ROLE_ID + "insert-15",
        "eos-custom-role-mode-regex",
        "eos-custom-role-all-modes",
        CONSOLE_ID,
        "eos-aaa-local-fallback",
    ],
)
def test_reviewed_native_vectors_keep_all_terms(case):
    fragment = native(case)
    assert INPUTS[case]["source"].startswith("https://www.arista.com/en/um-eos/eos-user-security")
    candidate = parse("eos", fragment)
    assert translate("eos", candidate) == fragment
    assert check_device("eos", fragment).candidate.issues == (
        "aaa-access-review-required"
        if case.startswith("eos-aaa")
        else "eos-custom-role-assignment-and-command-authorization-review-required",
    )


def replay(observations):
    basic = native(ROLE_ID + "basic").splitlines()
    inserted = native(ROLE_ID + "insert-15").splitlines()
    console = native(CONSOLE_ID).splitlines()
    assert basic == [probe.ROLE, *["   " + s for s in probe.RULES]]
    assert inserted == basic[:2] + ["   " + probe.INSERT] + basic[2:]
    assert console == [probe.CONSOLE]
    assert probe.DEFAULT == native("eos-aaa-local-fallback").rstrip()
    assert probe.PHASES["files"] == (("management file-systems", "nfs crash: /exports/crash"),)
    expected = {
        "role": basic,
        "insert": inserted,
        "methods": console + inserted,
        "files": console + inserted,
        "restore": [],
    }
    assert list(observations["phases"]) == list(probe.PHASES) == list(expected)
    assert observations["baseline"] == {"selected": [], "unknown": 0}
    assert observations["complete"] is True
    assert observations["plan_sha256"] == probe.signature()
    for stage, selected in expected.items():
        outcomes = [[PROMPT] * len(block) for block in probe.PHASES[stage]]
        if stage == "files":
            outcomes = [["prompt", "diagnostic"]]
        assert observations["phases"][stage] == {
            "outcomes": outcomes,
            "immediate": {"selected": selected, "unknown": 0},
            "repeat": {"selected": selected, "unknown": 0},
        }
        if selected:
            config = "\n".join(selected) + "\n"
            projected = parse("eos", config)
            assert parse("eos", translate("eos", projected)) == projected
            assert probe.DEFAULT not in selected


@pytest.mark.parametrize("trial", [1, 2])
def test_fresh_guest_repeatable_readback_and_diagnostics(trial):
    folder = TRIALS / f"trial-{trial}"
    manifest = json.loads((folder / "provenance.json").read_bytes())
    artifact = (folder / "observations.json").read_bytes()
    assert manifest["trial"] == trial
    assert manifest["version"] == "cEOSarm-lab 4.35.8M"
    assert manifest["plan_sha256"] == probe.signature()
    assert manifest["artifact_sha256"] == {
        "observations.json": hashlib.sha256(artifact).hexdigest()
    }
    assert manifest["exit_status"] == 0 and manifest["removed"] is True
    assert manifest["container"] == {
        "network": "none",
        "cpu_limit": 1,
        "memory_limit_bytes": 3221225472,
        "mounts": 0,
    }
    assert all(
        manifest[field] is False
        for field in (
            "user_created",
            "role_assigned",
            "login_tested",
            "file_access_tested",
            "startup_saved",
        )
    )
    assert manifest["archive_sha512"] in (BASE / "lab/eos/run.sh").read_text()
    assert len(manifest["archive_sha512"]) == 128
    assert set(manifest["runner_sha256"]) == {
        "lab/eos/" + s
        for s in ("run.sh", "cli_session.py", "management/probe.py", "campaign/run.py")
    }
    replay(json.loads(artifact))
    source = "../" + (folder / "provenance.json").relative_to(BASE).as_posix()
    with (BASE / "inventory/virtual-evidence.psv").open() as stream:
        evidence = [
            (r["feature"], r["evidence"])
            for r in csv.DictReader(stream, delimiter="|")
            if r["source"] == source
        ]
    assert sorted(evidence) == sorted(
        [
            ("AAA method lists", "local-readback"),
            ("AAA method lists", "local-mismatch"),
            ("Local users and RBAC", "local-readback"),
            ("File services", "local-rejection"),
        ]
    )


def test_no_overlap_between_trials_and_identical_input_builds():
    facts = [json.loads((TRIALS / f"trial-{n}/provenance.json").read_bytes()) for n in (1, 2)]
    stamps = [
        datetime.fromisoformat(row[key].replace("Z", "+00:00"))
        for row in facts
        for key in ("started_utc", "finished_utc")
    ]
    assert len(set(stamps)) == 4 and stamps == sorted(stamps)
    for key in (
        "archive_sha512",
        "docker_image_id",
        "runner_revision",
        "runner_sha256",
        "artifact_sha256",
    ):
        assert facts[0][key] == facts[1][key]


@pytest.mark.parametrize(
    "change", ["reorder", "omit", "duplicate", "unexpected", "missing-diagnostic"]
)
def test_replay_cannot_promote_inconsistent_snapshots(change):
    data = json.loads((TRIALS / "trial-1/observations.json").read_bytes())
    target = data["phases"]["methods"]["repeat"]
    if change == "reorder":
        target["selected"].reverse()
    elif change == "omit":
        target["selected"].pop()
    elif change == "duplicate":
        target["selected"].append(probe.CONSOLE)
    elif change == "unexpected":
        target["unknown"] = 1
    else:
        data["phases"]["files"]["outcomes"][0][1] = PROMPT
    with pytest.raises(AssertionError):
        replay(data)


@pytest.mark.parametrize(
    "extra",
    [
        {"mode-regex": "exec"},
        {"mode-regex": "unknown"},
        {"mode": []},
        {"action": {}},
    ],
)
def test_typed_rule_cannot_silently_change_modes_or_attributes(extra):
    rule = {"sequence": 10, "action": "deny", "command": "reload", **extra}
    with pytest.raises(ConfigError):
        validate({"profile": "eos", "role": [{"name": "LAB", "rule": [rule]}]})
