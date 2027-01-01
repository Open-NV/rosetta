"""Recheck both measured samples, all forwarding transitions and the public CLI."""

import hashlib
import json
import sys
from pathlib import Path

import pytest

from lab import batch
from lab.eos.campaign.run import CampaignError
from lab.eos.fdb.context import portable, probe
from lab.eos.fdb.context.verify_report import validate_report
from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.cli import main
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

BASE = Path(__file__).resolve().parents[2]
TRIAL = BASE / "fixtures/captures/eos/fdb/openconfig"
PIN = "8e894316105050c7e8c4094bd7c8e0b213c05ea197c27c84aae306eda3d0ae8c"


def test_recording_binds_the_image_and_every_transition(tmp_path):
    raw = (TRIAL / "provenance.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == PIN
    meta = json.loads(raw)
    assert meta["removed"] and meta["container"]["network"] == "none"
    assert meta["archive_sha512"] in (BASE / "lab/eos/run.sh").read_text()
    capture = (TRIAL / "observations.json").read_bytes()
    assert meta["artifact_sha256"] == {"observations.json": hashlib.sha256(capture).hexdigest()}
    folder = tmp_path / "captures/fdb-openconfig"
    folder.mkdir(parents=True)
    (folder / "observations.json").write_bytes(capture)
    jobs, _ = batch.arguments(["--eos", "fdb-openconfig", "--plan"])
    result = meta["batch"]["results"]["eos"]
    assert result["exit_code"] == 0 and result["inputs"] == list(jobs[0].args)
    counts = batch.case_counts(jobs[0], tmp_path)
    assert counts == {"passed": 5, "failed": 0}
    assert counts.items() <= result.items()


@pytest.mark.parametrize("mode", ["access", "trunk"])
def test_cli_matches_every_recorded_conversion(mode, tmp_path, capsys, monkeypatch):
    row = json.loads((TRIAL / "observations.json").read_bytes())["conversions"][mode + "-pinned"]
    source = row["platform"]
    path = BASE / "examples" / f"{source}-fdb-{mode}.cfg"
    assert path.read_text() == row["source"]
    monkeypatch.setattr(sys, "argv", ["rosetta", "parse", source, str(path), "--openconfig"])
    main()
    doc = tmp_path / "table.json"
    doc.write_text(capsys.readouterr().out)
    assert json.loads(doc.read_text()) == row["openconfig"]
    args = ["rosetta", "translate", "eos", str(doc), "--openconfig"]
    for original, new in row["rename"].items():
        args.extend(["--rename-interface", f"{original}={new}"])
    monkeypatch.setattr(sys, "argv", args)
    main()
    assert capsys.readouterr().out == row["target"]


@pytest.mark.parametrize(
    "change",
    ["source", "target", "missing", "vlan", "destination", "mode", "stale", "leak", "worker"],
)
def test_changed_translation_or_failed_repeat_cannot_pass(change):
    report = json.loads((TRIAL / "observations.json").read_bytes())
    repeat = report["phases"]["trunk-pinned"]["repeat"]
    if change in {"source", "target"}:
        report["conversions"]["trunk-pinned"][change] += "shutdown\n"
    elif change == "missing":
        del report["phases"]["access-removed"]
    elif change == "vlan":
        repeat["ports"]["show interfaces Ethernet4 switchport"]["Trunking VLANs Enabled"] = "999"
    elif change == "destination":
        repeat["table"]["ports"] = ["Ethernet3"]
    elif change == "mode":
        repeat["ports"]["show interfaces Ethernet3 switchport"]["Operational Mode"] = "down"
    elif change == "stale":
        report["phases"]["trunk-removed"]["repeat"] = repeat
    elif change == "leak":
        repeat["frames"]["received"]["target"]["labsw5"]["untagged"] = 1
    elif change == "worker":
        report["worker_sha256"] = "0" * 64
    with pytest.raises((CampaignError, ConfigError, ValueError)):
        validate_report(report, probe.WORKER, portable=True)


@pytest.mark.parametrize("seconds", [10, 120, 0, 1000000])
def test_recorded_eos_aging_values_transfer_or_stay_native(seconds):
    archive = BASE / "fixtures/captures/eos/mac-aging/trial-1.json"
    cases = json.loads(archive.read_bytes())["cases"]
    (case,) = (
        item for item in cases if item["readback"] == [f"mac address-table aging-time {seconds}"]
    )
    assert case["status"] == "passed" and case["cli_status"] == "accepted"
    text = case["readback"][0] + "\n"
    candidate = parse("eos", text)
    assert translate("eos", candidate) == text
    if seconds in (0, 1000000):
        with pytest.raises(ConfigError):
            to_openconfig(candidate, platform="eos")
        return
    doc = to_openconfig(candidate, platform="eos")
    assert translate("iosxe", from_openconfig(doc, platform="iosxe")) == text
    if seconds == 10:
        with pytest.raises(ConfigError):
            from_openconfig(doc, platform="nxos")


def test_refuse_to_send_unexpected_commands(monkeypatch):
    render = portable.translate
    monkeypatch.setattr(portable, "translate", lambda *args: render(*args) + "shutdown\n")
    with pytest.raises(ValueError, match="Unexpected EOS"):
        portable.build(probe.PHASES)
