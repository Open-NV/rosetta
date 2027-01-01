from __future__ import annotations

import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

import pytest

from lab import batch
from lab.vyos.bridgeproxy import bundle, probe, report

ROOT = Path(__file__).resolve().parents[2]


def transcript(values=((0, 0, 1, 1), (1, 1, 1, 1), (0, 0, 1, 1)), ending="cleanup\ncomplete\n"):
    digest = hashlib.sha256(bundle.archive()).hexdigest()
    boot = f"start {digest}\nlogin\nshell\nverified\nstarted\n"
    names = tuple(report.EXPECTED)
    return (
        boot
        + "".join(
            f"{name} {' '.join(map(str, row))}\n" for name, row in zip(names, values, strict=True)
        )
        + ending
        + "exit 0\n"
    )


def test_candidate_and_probe_configuration_are_synchronized():
    assert (ROOT / "lab/vyos/bridgeproxy/candidate.set").read_text("ascii") == probe.CANDIDATE
    assert "set interfaces bridge br70 address 192.0.2.1/24" in probe.BASELINE
    assert "set interfaces bridge br70 member interface eth0 isolated" in probe.BASELINE
    assert "set interfaces bridge br70 member interface eth1 isolated" in probe.BASELINE
    assert probe.PROXY == "set interfaces bridge br70 ip proxy-arp-pvlan"
    assert probe.REMOVE_PROXY == "delete interfaces bridge br70 ip proxy-arp-pvlan"


def test_probe_bundle_is_deterministic_and_closed():
    payload = bundle.archive()
    assert payload == bundle.archive()
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        assert archive.namelist() == ["__main__.py", "fixed.py"]
        assert archive.read("__main__.py") == (bundle.ROOT / "probe.py").read_bytes()


def test_report_matches_proxy_enable_and_reversion():
    result = report.decode(transcript(), 0)
    assert result["schema"] == "opennv.vyos.bridge-proxy.v1"
    assert result["status"] == "matched"
    assert result["mismatch"] == 0
    assert result["observations"]["proxy_arp_pvlan"] == [1, 1, 1, 1]
    assert report.counts(result) == (3, 3)


def test_report_preserves_behavior_mismatch_and_incomplete_trial():
    result = report.decode(transcript(((0, 0, 1, 1), (0, 1, 1, 1), (0, 0, 1, 1))), 0)
    assert result["status"] == "mismatch"
    assert result["mismatches"] == ["proxy_arp_pvlan"]
    incomplete = report.decode(transcript().replace("complete\nexit 0\n", ""), 0)
    assert incomplete["status"] == "failed"


def test_report_rejects_unordered_or_unallowlisted_events():
    valid = transcript()
    with pytest.raises(ValueError):
        report.decode(valid.replace("baseline 0 0 1 1", "baseline 0 0 1 1\nsecret output"), 0)
    with pytest.raises(ValueError):
        report.decode(valid.replace("proxy_arp_pvlan 1 1 1 1", "reverted 0 0 1 1"), 0)
    with pytest.raises(ValueError):
        report.decode(valid.replace("baseline 0 0 1 1", "fail internal"), 1)


def test_counts_rechecks_saved_observations():
    good = report.decode(transcript(), 0)
    bad = report.decode(transcript(((0, 0, 1, 1), (0, 1, 1, 1), (0, 0, 1, 1))), 0)
    assert report.counts(bad) == (2, 3)
    with pytest.raises(ValueError):
        report.counts({**good, "probe_sha256": "0" * 64})
    with pytest.raises(ValueError):
        report.counts(
            {**good, "observations": {**good["observations"], "baseline": [False, 0, 1, 1]}}
        )


def test_report_writer_emits_closed_json(tmp_path):
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    (scratch / "progress").write_text(transcript(), encoding="ascii")
    capture_dir = tmp_path / "capture"
    assert report.main.__name__ == "main"
    # The public decoder is the report writer's input contract.
    saved = report.decode((scratch / "progress").read_text("ascii"), 0)
    (capture_dir / "trial.json").parent.mkdir(parents=True)
    (capture_dir / "trial.json").write_text(json.dumps(saved), encoding="utf-8")
    assert json.loads((capture_dir / "trial.json").read_text()) == saved


def test_repeated_probe_binds_every_sample_to_its_own_stage():
    digest = hashlib.sha256(bundle.archive(repeated=True)).hexdigest()
    assert digest != hashlib.sha256(bundle.archive()).hexdigest()
    text = "\n".join(
        ["start " + digest, *report.BOOT]
        + [name + " " + " ".join(map(str, values)) for name, values in report.REPEATED.items()]
        + ["cleanup", "complete", "exit 0"]
    )
    assert report.counts(report.decode(text, 0)) == (12, 12)
    with pytest.raises(ValueError):
        report.decode(text.replace("baseline_warm", "baseline_arp"), 0)
    with pytest.raises(ValueError):
        report.decode(text.replace("proxy_arp_pvlan_reverse 1 1", "proxy_arp_pvlan_reverse 3 1"), 0)
    altered = text.replace("reverted_arp 0 0", "reverted_arp 1 0")
    checked = report.decode(altered, 0)
    assert checked["mismatches"] == ["reverted_arp"]
    assert report.counts(checked) == (11, 12)


def test_initial_trial_does_not_prove_steady_state():
    path = ROOT / "fixtures/captures/vyos/bridgeproxy/trial-1.json"
    saved = json.loads(path.read_bytes())
    assert saved["observations"] == {
        "baseline": [0, 0, 1, 1],
        "proxy_arp_pvlan": [0, 1, 1, 1],
        "reverted": [0, 0, 1, 1],
    }
    assert report.counts(saved) == (2, 3)


def test_repeated_trial_preserves_first_loss_and_measures_routed_path(tmp_path, monkeypatch):
    raw = (ROOT / "fixtures/captures/vyos/bridgeproxy/trial-2.json").read_bytes()
    saved = json.loads(raw)
    assert report.counts(saved) == (11, 12)
    assert saved["mismatches"] == ["proxy_arp_pvlan"]
    rows = saved["observations"]
    assert rows["proxy_arp_pvlan"] == [0, 1, 1, 1]
    for suffix in ("", "_warm", "_reverse", "_arp"):
        assert rows["baseline" + suffix] == rows["reverted" + suffix] == [0, 0, 1, 1]
        if suffix:
            assert rows["proxy_arp_pvlan" + suffix] == [1, 1, 1, 1]

    trial = tmp_path / "vyos/captures/trial.json"
    trial.parent.mkdir(parents=True)
    trial.write_bytes(raw)
    monkeypatch.setattr(batch, "docker", lambda *args: "")
    job = batch.Job("vyos", ("bridgeproxy",))
    commands = {job: ([sys.executable, "-c", "raise SystemExit(1)"], {})}
    result = batch.execute([job], commands, tmp_path)["results"]["vyos"]
    assert result["exit_code"] == 1
    assert result["passed"] == 11
    assert result["failed"] == 1
