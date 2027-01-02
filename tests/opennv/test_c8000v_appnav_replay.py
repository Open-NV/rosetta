"""Fail-closed checks for the selected C8000V AppNav projection."""

import pytest

from lab.c8000v.replay_appnav import replay

IDS = [
    "acg",
    "acg-ip",
    "sng",
    "sng-ip",
    "class",
    "match",
    "policy",
    "policy-class",
    "policy-distribute",
    "context",
    "context-acg",
    "context-sng",
    "context-policy",
    "interface",
    "intercept",
]


def projection(statuses=None, first=(), repeat=()):
    statuses = statuses or {item: "accepted" for item in IDS}
    rows = [f"command|{item}|{statuses[item]}" for item in IDS]
    rows += [f"read|first|{','.join(first)}", f"read|repeat|{','.join(repeat)}"]
    return "\n".join(rows) + "\n"


def test_success_keeps_cli_acceptance_separate_from_repeat_readback():
    result = replay(projection(first=("acg",), repeat=("acg", "acg-ip")))
    assert result["by_status"]["accepted"] == IDS
    assert result["readback"] == {"first": ["acg"], "repeat": ["acg", "acg-ip"]}


@pytest.mark.parametrize("bad", ["", "command|bogus|accepted\n", "command|acg|maybe\n"])
def test_invalid_projection_rejected(bad):
    with pytest.raises(ValueError):
        replay(bad)


def test_rejected_parent_preserves_decision_and_skips_its_children():
    states = {item: "accepted" for item in IDS}
    states.update({"acg": "rejected", "acg-ip": "skipped"})
    result = replay(projection(states))
    assert result["by_status"]["rejected"] == ["acg"]
    assert result["by_status"]["skipped"] == ["acg-ip"]


def test_child_after_rejected_parent_is_not_allowed_to_claim_acceptance():
    states = {item: "accepted" for item in IDS}
    states["acg"] = "rejected"
    with pytest.raises(ValueError):
        replay(projection(states))


def test_plan_drift_and_raw_log_material_rejected(monkeypatch, tmp_path):
    from lab.c8000v import replay_appnav

    changed = tmp_path / "appnav.psv"
    changed.write_text("changed\n")
    monkeypatch.setattr(replay_appnav, "PLAN", changed)
    with pytest.raises(ValueError):
        replay(projection())
    with pytest.raises(ValueError):
        replay(projection() + "ROSETTA-C8000V(config)# secret\n")


def test_cannot_skip_a_global_probe_or_claim_its_child():
    states = dict.fromkeys(IDS, "accepted")
    states.update({"acg": "skipped", "acg-ip": "skipped"})
    with pytest.raises(ValueError):
        replay(projection(states))


def test_scheduler_counts_only_repeated_matches_on_appnav_commands(tmp_path):
    from lab import batch

    jobs, _ = batch.arguments(["--iosxe", "appnav", "--plan"])
    assert len(jobs) == 1
    folder = tmp_path / "captures"
    folder.mkdir()
    states = dict.fromkeys(IDS, "accepted")
    states.update({"class": "rejected", "match": "skipped"})
    (folder / "c8000v-appnav.psv").write_text(
        projection(states, first=("interface", "acg", "sng"), repeat=("interface", "sng"))
    )
    assert batch.case_counts(jobs[0], tmp_path) == {
        "matched_twice": 1,
        "accepted_without_two_matches": 11,
        "rejected": 1,
        "skipped": 1,
        "unchanged": 0,
        "error": 0,
    }


def test_disposable_guest_probes_only_children_of_accepted_sections(tmp_path):
    import shutil
    import subprocess

    from lab.c8000v.replay_appnav import PLAN

    if not shutil.which("tclsh"):
        pytest.skip("Tcl is required for the offline branch test")
    source = PLAN.with_name("run-c8000v-appnav.exp").read_text()
    shutil.copy(PLAN, tmp_path / PLAN.name)
    script = tmp_path / "offline.tcl"
    script.write_text(
        source.replace("/captures/", "./").replace("after 2000", "after 0")
        + """
proc appnav_probe {id command before enters} {
    if {$id eq "policy-class"} {return [list rejected $before]}
    if {$id eq "class"} {return [list unchanged $before]}
    if {$id eq "acg"} {return [list error $before]}
    if {$id in {policy-distribute match acg-ip}} {exit 55}
    return [list accepted config]
}
proc appnav_readback {allowed} {return [list interface intercept]}
proc checked_command {args} {}
set capture result
appnav_run
"""
    )
    subprocess.run(["tclsh", script.name], cwd=tmp_path, timeout=5, check=True)
    result = replay((tmp_path / "result").read_text())
    assert result["by_status"]["skipped"] == ["acg-ip", "match", "policy-distribute"]
    assert result["readback"]["repeat"] == ["interface", "intercept"]


def test_171805_did_not_retain_any_appnav_settings():
    import hashlib
    import json

    from lab import batch
    from tools.runner_history import inputs

    root = batch.ROOT / "fixtures/captures/iosxe/c8000v-appnav"
    raw = (root / "projection.psv").read_bytes()
    info = json.loads((root / "provenance.json").read_text())
    assert info["capture_sha256"] == hashlib.sha256(raw).hexdigest()
    assert info["outcome"] == "local-rejection" and info["removed"]
    assert info["network"] == "none"
    assert len(list(inputs([("appnav/provenance.json", info)]))) == 7
    result = replay(raw.decode("ascii"))
    assert result["by_status"]["rejected"] == [
        "acg",
        "sng",
        "class",
        "policy",
        "context",
        "intercept",
    ]
    assert result["by_status"]["accepted"] == ["interface"]
    assert len(result["by_status"]["skipped"]) == 8
    assert result["readback"] == {"first": ["interface"], "repeat": ["interface"]}
    assert info["summary"]["matched_twice"] == 0
    assert info["summary"]["rejected"] == 6 and info["summary"]["skipped"] == 8
