"""Verify the public evidence and fail closed on changes between cEOS reads."""

import hashlib
import json
import sys
from pathlib import Path

import pytest

from lab import batch
from lab.eos.macsec import portable, probe
from opennv_rosetta.cli import main

BASE = Path(__file__).resolve().parents[2]
EOS = BASE / "fixtures/captures/eos/macsec-portable"
SONIC = BASE / "fixtures/captures/sonic/macsec/parallel.json"
PIN = "e6a23ecdaf59db366d76b78d493d6e0e1849ca774e37f3b4ac052ab103d35b78"


def observations():
    return json.loads((EOS / "observations.json").read_bytes())


def test_parallel_run_matches_public_inputs_and_counts(tmp_path):
    provenance = (EOS / "provenance.json").read_bytes()
    assert hashlib.sha256(provenance).hexdigest() == PIN
    meta = json.loads(provenance)
    assert meta["removed"] and meta["container"]["network"] == "none"
    assert meta["archive_sha512"] in (BASE / "lab/eos/run.sh").read_text()
    assert meta["batch"]["simultaneously_running"] == ["eos", "sonic-macsec"]
    jobs, _ = batch.arguments(["--eos", "macsec-portable", "--sonic-macsec", "--plan"])
    assert len(batch.waves(jobs, 6, 2)) == 1
    for path in (EOS / "observations.json", SONIC):
        assert (
            meta["artifact_sha256"][str(path.relative_to(BASE))]
            == hashlib.sha256(path.read_bytes()).hexdigest()
        )
    eos = tmp_path / "captures/macsec-portable"
    eos.mkdir(parents=True)
    (eos / "observations.json").write_bytes((EOS / "observations.json").read_bytes())
    (tmp_path / "macsec-metadata-result.json").write_bytes(SONIC.read_bytes())
    for job in jobs:
        result = meta["batch"]["results"][job.profile]
        assert result["exit_code"] == 0 and result["inputs"] == list(job.args)
        counts = batch.case_counts(job, tmp_path)
        assert counts == {"passed": 7 if job.profile == "eos" else 4, "failed": 0}
        assert counts.items() <= result.items()


def test_documented_example_matches_commands_and_both_reads(monkeypatch, capsys, tmp_path):
    examples = BASE / "examples"
    trial = observations()["observations"]["nx-sci"]
    source = examples / "nxos-macsec.cfg"
    assert source.read_text() == trial["candidate"]["source"]
    monkeypatch.setattr(sys, "argv", ["rosetta", "parse", "nxos", str(source), "--openconfig"])
    main()
    doc = tmp_path / "policy.json"
    doc.write_text(capsys.readouterr().out)
    assert (
        json.loads(doc.read_text())
        == trial["candidate"]["openconfig"]
        == json.loads((examples / "openconfig-macsec.json").read_bytes())
    )
    monkeypatch.setattr(sys, "argv", ["rosetta", "translate", "eos", str(doc), "--openconfig"])
    main()
    text = capsys.readouterr().out
    assert text == trial["candidate"]["target"] == (examples / "eos-macsec.cfg").read_text()
    assert trial["readback"] == [text.removesuffix(" !\n!\n")] * 2


@pytest.mark.parametrize("problem", ["missing", "changed", "stale", "rejected", "wrong-input"])
def test_a_matched_first_read_is_insufficient(problem):
    report = observations()
    case = report["observations"]["xe"]
    if problem == "missing":
        del report["observations"]["xr"]
    elif problem == "changed":
        case["readback"][1] = case["readback"][0].replace("32", "64")
    elif problem == "stale":
        case["removed"][0] = case["readback"][0]
    elif problem == "rejected":
        case["outcomes"][-1] = "diagnostic"
    else:
        case["candidate"]["source"] = report["observations"]["xr"]["candidate"]["source"]
    if problem in {"changed", "rejected"}:
        assert portable.counts(report) == (6, 7)
    else:
        with pytest.raises(ValueError):
            portable.counts(report)


def test_only_approved_commands_can_reach_the_lab(monkeypatch):
    monkeypatch.setattr(
        portable, "translate", lambda *a: "mac security\n profile LAB\n  key PRIVATE_MARKER\n"
    )
    with pytest.raises(ValueError) as err:
        portable.candidate("xe")
    assert "PRIVATE_MARKER" not in str(err.value)
    with pytest.raises(probe.CampaignError) as err:
        probe.select(
            "mac security\n profile LAB\n  key PRIVATE_MARKER\nend\n", allowed=portable.ALLOWED
        )
    assert "PRIVATE_MARKER" not in str(err.value)
