"""Counterexamples for the independent Cisco EPC observation reader."""

import json
from pathlib import Path

import pytest

from lab import batch
from lab.c8000v import replay_epc
from opennv_rosetta import ConfigError, capture_setup, parse

ROOT = Path(__file__).resolve().parents[2]


def synthetic():
    lines = ["guest|version|xe-17.18.5|c8000v|autonomous"]
    for point, port, side, size in (
        ("IN1", 1, "in", 5),
        ("OUT2", 2, "out", 10),
        ("REV2", 2, "in", 5),
    ):
        reverse = point == "REV2"
        selector = "reverse" if reverse else "forward"
        iface = f"interface:{port}:{side}"
        prefix = f"config:{point}:"
        params = "|".join(
            prefix + item
            for item in (iface, selector, f"buffer:circular:size:{size}", "limit:duration:60")
        )
        status = f"point:{point}|section|{iface}|buffer:circular|size:{size}|duration:60|status:"
        counts = f"kib:{size * 1024}|statistic|dropped:0|packets:"
        control = "2|2|0|0" if reverse else "0|2|2|0"
        match = "0|0|3|0" if reverse else "3|0|0|0"
        lines.extend(
            [
                f"wire|{point}|warm|1|0|1|0",
                f"{point}|before|empty",
                f"{point}|port|empty",
                f"{point}|hosts|empty",
                f"{point}|buffer|empty",
                f"{point}|limit|empty",
                f"{point}|first-parameters|{params}",
                f"{point}|first-status|{status}inactive",
                f"{point}|second-parameters|{params}",
                f"{point}|second-status|{status}inactive",
                f"{point}|start|transition",
                f"{point}|active|{status}active",
                f"wire|{point}|control|{control}",
                f"{point}|control-count|{counts}0",
                f"wire|{point}|match|{match}",
                f"{point}|match-count|{counts}3",
                f"{point}|stop|transition",
                f"{point}|stopped|{status}inactive",
                f"{point}|final-count|{counts}3",
                f"{point}|clear|empty",
                f"{point}|clear-count|{counts}0",
                f"{point}|remove|empty",
                f"{point}|after|empty",
            ]
        )
    return "\n".join(lines) + "\n"


def test_all_three_synthetic_profiles_and_batch_counts(tmp_path):
    job = batch.Job("c8000v", ("epc",))
    path = tmp_path / "captures/c8000v-epc.psv"
    path.parent.mkdir()
    path.write_text(synthetic())
    assert batch.case_counts(job, tmp_path) == {"passed": 3, "failed": 0}
    path.write_text(synthetic().replace("IN1|after|empty", "IN1|after|point:IN1"))
    assert batch.case_counts(job, tmp_path) == {"passed": 2, "failed": 1}


@pytest.mark.parametrize(
    "before,after,failed",
    [
        ("port|empty", "port|diagnostic", "setup"),
        ("config:IN1:forward", "config:IN1:reverse", "parameters_twice"),
        ("config:IN1:limit:duration:60", "config:IN1:limit:duration:6", "parameters_twice"),
        ("point:IN1|section|interface:1:in", "point:IN1|section|interface:1:out", "inactive_twice"),
        ("status:active", "status:inactive", "active"),
        ("control|0|2|2|0", "control|0|2|1|0", "controls_delivered"),
        ("packets:0", "packets:1", "controls_excluded"),
        ("match|3|0|0|0", "match|3|0|0|1", "matches_delivered"),
        ("packets:3", "packets:2", "matches_counted"),
        ("dropped:0", "dropped:1", "controls_excluded"),
        ("IN1|stop|transition", "IN1|stop|diagnostic", "stopped"),
        ("IN1|final-count|kib:5120", "IN1|final-count|kib:10240", "count_preserved"),
        ("IN1|clear|empty", "IN1|clear|diagnostic", "cleared"),
        ("IN1|after|empty", "IN1|after|unknown", "removed"),
    ],
)
def test_individual_mismatches_do_not_disappear(tmp_path, before, after, failed):
    source = synthetic()
    assert before in source
    path = tmp_path / "trial.psv"
    path.write_text(source.replace(before, after, 1))
    result = replay_epc.summary(path)
    assert not result["IN1"]["passed"] and not result["IN1"]["checks"][failed]
    assert result["OUT2"]["passed"] and result["REV2"]["passed"]


@pytest.mark.parametrize(
    "before,after",
    [
        ("xe-17.18.5", "xe-17.17.1"),
        ("autonomous", "controller-managed"),
        ("wire|REV2|match", "wire|IN1|match"),
        ("IN1|limit|empty\n", ""),
        ("IN1|limit|empty", "IN1|limit|empty|transition"),
        ("IN1|clear|empty", "IN1|clear|PRIVATE-RAW-CANARY"),
        ("IN1|buffer|empty", "IN1|buffer|packets:0"),
        ("packets:0", "packets:0\nIN1|before|empty"),
        ("warm|1|0|1|0", "warm|1|0|1|3"),
        ("REV2|after|empty\n", "REV2|after|empty"),
    ],
)
def test_reject_invalid_or_untrusted_records(tmp_path, before, after):
    path = tmp_path / "sample"
    path.write_text(synthetic().replace(before, after, 1))
    with pytest.raises(ValueError) as exc:
        replay_epc.summary(path)
    assert "CANARY" not in str(exc.value)


def test_requested_setups_match_the_three_independent_canonical_examples():
    cases = {
        c["id"]: c["native"]
        for c in json.loads((ROOT / "fixtures/research/iosxe.json").read_text())
    }
    for point in replay_epc.POINTS:
        native = replay_epc.setup(point)
        with pytest.raises(ConfigError):
            parse("iosxe", native)
        tree = capture_setup.parse("iosxe", native)
        assert capture_setup.render("iosxe", tree) == cases["iosxe-epc-c8000v-" + point.lower()]


def test_clear_prompt_needs_the_zero_count_and_cannot_appear_on_other_steps(tmp_path):
    path = tmp_path / "observations"
    text = synthetic().replace("clear|empty", "clear|confirmed-clear|transition")
    path.write_text(text)
    assert replay_epc.summary(path)["IN1"]["checks"]["cleared"]
    path.write_text(text.replace("clear-count|kib:5120", "clear-count|kib:10240"))
    assert not replay_epc.summary(path)["IN1"]["checks"]["cleared"]
    path.write_text(text.replace("stop|transition", "stop|confirmed-clear|transition"))
    with pytest.raises(ValueError):
        replay_epc.summary(path)


def test_unknown_status_lines_keep_full_verification_open(tmp_path):
    path = tmp_path / "observations"
    path.write_text(synthetic().replace("active|point:IN1", "active|unknown|point:IN1"))
    result = replay_epc.summary(path)["IN1"]
    assert result["unclassified_lines"] == {"active": 1}
    assert result["traffic_counts_matched"] and not result["passed"]


def test_first_attempt_is_only_a_prefix_and_does_not_prove_a_positive_match():
    path = ROOT / "fixtures/captures/iosxe/c8000v-epc/trial-1/partial.txt"
    with pytest.raises(ValueError):
        replay_epc.summary(path)
    lines = path.read_text().splitlines()
    assert len(lines) == 16
    assert lines[0].split("|") == replay_epc.VERSION
    records = {
        key: replay_epc._read("IN1", key, line.split("|"))
        for key, line in zip(replay_epc.ROWS[:15], lines[1:], strict=True)
    }
    assert (
        records["first-parameters"]
        == records["second-parameters"]
        == [
            "config:IN1:interface:1:in",
            "config:IN1:forward",
            "config:IN1:buffer:size:5:circular",
            "config:IN1:limit:duration:60",
        ]
    )
    assert records["control"] == [0, 2, 2, 0]
    assert records["control-count"] == [
        "kib:5120",
        "statistic",
        "packets:0",
        "dropped:0",
        "statistic",
    ]
    assert records["match"] == [3, 0, 0, 0] and "match-count" not in records


def test_second_attempt_measured_counts_and_retained_unexplained_parameter():
    trial = ROOT / "fixtures/captures/iosxe/c8000v-epc/trial-2"
    path = trial / "observations.psv"
    report = replay_epc.summary(path)
    assert set(report) == {"IN1", "OUT2", "REV2"}
    for name, result in report.items():
        assert result["traffic_counts_matched"] and not result["passed"]
        expected = {"all_lines_classified"}
        if name == "REV2":
            expected.add("parameters_twice")
            assert result["unclassified_lines"]["second-parameters"] == 1
        assert {k for k, v in result["checks"].items() if not v} == expected
        assert result["unclassified_lines"]["active"] > 0
        assert (trial / (name.lower() + "-setup.txt")).read_text() == replay_epc.setup(name)
    assert "config:REV2:other" in path.read_text()
    # The selection counters must not hide a regression in the filters.
    assert path.read_text().count("confirmed-clear") == 3


@pytest.mark.parametrize("attempt", [1, 2])
def test_live_trials_pin_artifacts_and_guest_identity(attempt):
    from hashlib import sha256

    base = ROOT / "fixtures/captures/iosxe"
    trial = base / f"c8000v-epc/trial-{attempt}"
    info = json.loads((trial / "provenance.json").read_bytes())
    prior = json.loads((base / "c8000v-levels/trial-2/provenance.json").read_bytes())
    for key in ("platform", "release", "image", "image_sha512", "resources"):
        assert info[key] == prior[key]
    assert info["started_utc"] < info["ended_utc"]
    assert info["artifact_sha256"] == {
        f.name: sha256(f.read_bytes()).hexdigest()
        for f in trial.iterdir()
        if f.name != "provenance.json"
    }
    assert {"lab/c8000v/run-c8000v-epc.exp", "lab/c8000v/epc_peer.py"} <= set(info["runner_sha256"])
