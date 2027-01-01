from __future__ import annotations

import hashlib
import io
import json
import zipfile
from pathlib import Path

import pytest

from lab.vyos.bridgeisolation import bundle, probe, report

ROOT = Path(__file__).resolve().parents[2]


def transcript(values=("1 1", "1 1", "0 0", "1 1"), ending="cleanup\ncomplete\n"):
    names = ("baseline", "one_isolated", "both_isolated", "restored")
    digest = hashlib.sha256(bundle.archive()).hexdigest()
    boot = f"start {digest}\nlogin\nshell\nverified\nstarted\n"
    return (
        boot
        + "".join(f"{name} {value}\n" for name, value in zip(names, values, strict=True))
        + ending
        + "exit 0\n"
    )


def test_candidate_and_probe_stages_are_synchronized():
    assert (ROOT / "lab/vyos/bridgeisolation/candidate.set").read_text("ascii") == probe.CANDIDATE
    assert probe.ISOLATE_A == "set interfaces bridge br70 member interface eth0 isolated"
    assert probe.ISOLATE_B == "set interfaces bridge br70 member interface eth1 isolated"
    assert probe.REMOVE_A.endswith("eth0 isolated") and probe.REMOVE_B.endswith("eth1 isolated")


def test_bundle_is_deterministic_and_closed():
    payload = bundle.archive()
    assert payload == bundle.archive()
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        assert archive.namelist() == ["__main__.py", "fixed.py"]
        assert archive.read("__main__.py") == (bundle.ROOT / "probe.py").read_bytes()


def test_report_matches_expected_bidirectional_delivery():
    result = report.decode(transcript(), 0)
    assert result["status"] == "matched"
    assert result["mismatch"] == 0
    assert result["observations"]["both_isolated"] == [0, 0]


def test_report_preserves_delivery_mismatch_and_incomplete_run():
    result = report.decode(transcript(values=("1 1", "0 1", "1 0", "1 1")), 0)
    assert result["status"] == "mismatch"
    assert result["mismatches"] == ["one_isolated", "both_isolated"]
    incomplete = report.decode(transcript().replace("complete\nexit 0\n", ""), 0)
    assert incomplete["status"] == "failed"


def test_report_rejects_unordered_or_unallowlisted_events():
    valid = transcript()
    with pytest.raises(ValueError):
        report.decode(valid.replace("baseline 1 1", "baseline 1 1\ninternal data"), 0)
    with pytest.raises(ValueError):
        report.decode(valid.replace("both_isolated 0 0", "fail secret-value"), 1)
    with pytest.raises(ValueError):
        report.decode(valid.replace("baseline 1 1", "one_isolated 1 1"), 0)


def test_saved_guest_trial_matches_the_checked_in_probe_and_report():
    saved = json.loads((ROOT / "fixtures/captures/vyos/bridgeisolation/trial-1.json").read_bytes())
    assert saved.pop("capture_time_utc").endswith("+00:00")
    assert saved == report.decode(transcript(), 0)
    assert saved["observations"] == {
        "baseline": [1, 1],
        "one_isolated": [1, 1],
        "both_isolated": [0, 0],
        "restored": [1, 1],
    }


def test_runner_wiring_uses_four_guest_links_and_bounded_event_set():
    launcher = (ROOT / "lab/vyos/run-container.py").read_text("utf-8")
    container = (ROOT / "lab/vyos/run-container.sh").read_text("utf-8")
    expect = (ROOT / "lab/vyos/macsec/run.exp").read_text("utf-8")
    assert '"bridgeisolation"' in launcher
    assert "bridgeisolation" in container
    assert "bridgeisolation" in expect
    assert "one_isolated|both_isolated|restored" in expect
    assert 'str(Path(__file__).parent / guest_probe / "report.py")' in launcher


def test_batch_rechecks_observations_and_rejects_stale_or_inconsistent_results(tmp_path):
    from lab import batch

    jobs, _ = batch.arguments(["--vyos", "bridgeisolation", "--plan"])
    assert len(jobs) == 1
    folder = tmp_path / "captures"
    folder.mkdir()
    trial = folder / "trial.json"
    good = report.decode(transcript(), 0)
    trial.write_text(json.dumps(good))
    assert batch.case_counts(jobs[0], tmp_path) == {"passed": 4, "failed": 0}
    bad = report.decode(transcript(("1 1", "1 1", "1 0", "1 1")), 0)
    trial.write_text(json.dumps(bad))
    assert batch.case_counts(jobs[0], tmp_path) == {"passed": 3, "failed": 1}
    for change in [
        {"observations": {}},
        {"exit_code": 1},
        {"probe_sha256": "0" * 64},
        {"status": "failed"},
        {"observations": bad["observations"]},
        {"observations": {**good["observations"], "one_isolated": [True, False]}},
    ]:
        trial.write_text(json.dumps({**good, **change}))
        with pytest.raises(ValueError):
            batch.case_counts(jobs[0], tmp_path)
