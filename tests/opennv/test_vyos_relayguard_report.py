from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from lab.vyos.relayguard import report

LAB = Path(__file__).resolve().parents[2] / "lab/vyos/relayguard"
SHA = hashlib.sha256(report.bundle.guest_source()).hexdigest()
PREAMBLE = f"start {SHA}\nlogin\nshell\nverified\nstarted\n"
MASK = "32,32,16,16,16,32"
OBSERVATIONS = (
    f"readback forward {MASK}\nobserved forward 2 3\n"
    f"readback discard {MASK}\nobserved discard 2 0\n"
    f"readback restore {MASK}\nobserved restore 2 3\n"
)
SUCCESS = PREAMBLE + OBSERVATIONS + "cleanup\nexit 0\n"


def scratch_for(tmp_path: Path, text: str) -> Path:
    scratch = tmp_path / "scratch"
    scratch.mkdir(parents=True, exist_ok=True)
    (scratch / "probe.py").write_bytes(report.bundle.guest_source())
    (scratch / "progress").write_text(text, encoding="ascii")
    return scratch


def test_candidates_are_pinned_and_readback_masks_restore_exact_commands():
    forward = report.candidate_bytes("forward")
    discard = report.candidate_bytes("discard")
    assert len(forward.splitlines()) == len(discard.splitlines()) == 6
    assert forward[: -len(b"forward\n")] == discard[: -len(b"discard\n")]
    assert report.decode_readback("forward", MASK).splitlines()[-1].endswith("'forward'")
    assert report.decode_readback("discard", MASK).splitlines()[-1].endswith("'discard'")
    assert report.decode_readback("restore", MASK) == report.decode_readback("forward", MASK)


def test_complete_forward_discard_restore_trial_is_accepted(tmp_path):
    scratch = scratch_for(tmp_path, SUCCESS)
    result = report.build_report(scratch, 0)
    assert result["status"] == "pass"
    assert result["reason"] is None
    assert result["last_step"] == "complete"
    assert result["configuration_restored"]
    assert result["host_network_or_uplink_used"] is False
    assert [step["phase"] for step in result["steps"]] == ["forward", "discard", "restore"]
    assert [(s["untagged_requests"], s["option_82_requests"]) for s in result["steps"]] == [
        (2, 3),
        (2, 0),
        (2, 3),
    ]
    assert set(result["readbacks"]) == {"forward", "discard", "restore"}


def test_failure_accepts_partial_prefix_and_bounded_final_observation(tmp_path):
    text = (
        PREAMBLE
        + f"readback forward {MASK}\nobserved forward 2 3\n"
        + f"readback discard {MASK}\nobserved discard 1 3\nfail observation\n"
    )
    result = report.decode_progress(text, SHA, 1)
    assert result["status"] == "fail"
    assert result["reason"] == "observation"
    assert result["last_step"] == "fail"
    assert [step["phase"] for step in result["steps"]] == ["forward", "discard"]
    assert result["steps"][-1]["untagged_requests"] == 1
    assert result["steps"][-1]["option_82_requests"] == 3


@pytest.mark.parametrize(
    "text, code",
    [
        (SUCCESS.replace("start " + SHA, "start " + "a" * 64), 0),
        (SUCCESS.replace("verified\n", ""), 0),
        ("start " + SHA + "\n" + OBSERVATIONS + "cleanup\nexit 0\n", 0),
        (SUCCESS.replace("readback discard", "readback forward"), 0),
        (SUCCESS.replace("observed discard 2 0", "observed discard 2 1"), 0),
        (SUCCESS.replace("observed forward 2 3", "observed forward 3 3"), 0),
        (SUCCESS.replace("observed restore 2 3", "observed restore 2 4"), 0),
        (SUCCESS.replace(MASK, "00,32,16,16,16,32", 1), 0),
        (SUCCESS.replace(MASK, "64,32,16,16,16,32", 1), 0),
        (SUCCESS.replace("cleanup\n", "cleanup\ncleanup\n"), 0),
        (SUCCESS + "extra\n", 0),
        (SUCCESS.replace("exit 0", "exit 1"), 0),
        (PREAMBLE + "fail not_allowed\n", 1),
        (PREAMBLE + "fail observation\nfail server\n", 1),
        (PREAMBLE + "fail observation\n", 0),
        (PREAMBLE + "readback forward " + MASK + "\nobserved forward 2 3\nfail server\n", 0),
        (
            PREAMBLE
            + f"readback forward {MASK}\nobserved forward 1 3\n"
            + f"readback discard {MASK}\nobserved discard 2 0\nfail server\n",
            1,
        ),
        (
            PREAMBLE
            + f"readback forward {MASK}\nobserved forward 2 3\nobserved discard 0 0\nfail server\n",
            1,
        ),
    ],
)
def test_rejects_invalid_sequences_and_observation_combinations(text, code):
    with pytest.raises(ValueError):
        report.decode_progress(text, SHA, code)


@pytest.mark.parametrize("control, relayed", [(3, 0), (0, 4)])
def test_failed_last_observation_cannot_escape_packet_count_bounds(control, relayed):
    text = (
        PREAMBLE
        + f"readback forward {MASK}\nobserved forward {control} {relayed}\nfail observation\n"
    )
    with pytest.raises(ValueError):
        report.decode_progress(text, SHA, 1)


def test_nonzero_exit_with_bounded_incomplete_prefix_is_reported(tmp_path):
    scratch = scratch_for(tmp_path, PREAMBLE + "readback forward " + MASK + "\nfail readback\n")
    result = report.build_report(scratch, 1)
    assert result["status"] == "fail"
    assert result["reason"] == "readback"
    assert set(result["readbacks"]) == {"forward"}


def test_probe_digest_and_progress_size_are_enforced(tmp_path):
    scratch = scratch_for(tmp_path, SUCCESS)
    (scratch / "probe.py").write_text("different", encoding="ascii")
    with pytest.raises(ValueError):
        report.build_report(scratch, 0)
    scratch = scratch_for(tmp_path / "second", SUCCESS)
    (scratch / "progress").write_text(SUCCESS + "x" * 2050, encoding="ascii")
    with pytest.raises(ValueError):
        report.build_report(scratch, 0)


def test_cli_exports_each_validated_readback(tmp_path):
    scratch = scratch_for(tmp_path, SUCCESS)
    out = tmp_path / "out"
    completed = subprocess.run(
        [sys.executable, str(LAB / "report.py"), str(scratch), str(out), "0"],
        capture_output=True,
        check=False,
        timeout=5,
    )
    assert completed.returncode == 0
    assert not completed.stderr
    assert set(json.loads((out / "trial.json").read_text())["candidate_sha256"]) == {
        "forward",
        "discard",
    }
    for phase in ("forward", "discard", "restore"):
        assert (out / phase / "candidate.set").is_file()
        assert (out / phase / "running-readback.set").is_file()
    assert (out / "restore" / "candidate.set").read_bytes() == report.candidate_bytes("forward")
