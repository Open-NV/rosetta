import importlib.util
import json
from pathlib import Path

import pytest

from lab.eos.campaign.run import CampaignError

MODULE = Path(__file__).parents[2] / "lab/eos/banners/probe.py"
SPEC = importlib.util.spec_from_file_location("eos_banner_probe", MODULE)
probe = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(probe)


def good_report():
    expected = probe.expected_states()
    return {
        "plan_sha256": probe.signature(),
        "preflight": True,
        "phases": {
            name: {
                "entered": list(steps),
                "immediate": dict(expected[name]),
                "repeat": dict(expected[name]),
            }
            for name, steps in probe.PHASES.items()
        },
        "complete": True,
        "verified": False,
    }


def test_replay_of_original_capture_without_derived_verdict():
    path = MODULE.parents[3] / "fixtures/captures/eos/banners/observations.json"
    report = json.loads(path.read_text())
    assert "verified" not in report
    assert probe.verified(report)


def test_verified_accepts_all_expected_phase_states():
    assert probe.verified(good_report())


@pytest.mark.parametrize(
    "mutate",
    [
        lambda report: report.update(plan_sha256="0" * 64),
        lambda report: report.update(preflight=False),
        lambda report: report.update(complete=False),
        lambda report: report["phases"].pop("restore"),
        lambda report: report["phases"]["initial"]["entered"].reverse(),
        lambda report: report["phases"]["replace-login"]["immediate"].update(login="login-a"),
        lambda report: report["phases"]["clear-motd"]["repeat"].update(motd="motd-a"),
        lambda report: report["phases"]["initial"].pop("repeat"),
        lambda report: report.update(private_banner="must not export"),
    ],
)
def test_verified_rejects_report_mutations(mutate):
    report = good_report()
    mutate(report)
    assert not probe.verified(report)


class FakeCli:
    hostname = "ROSETTA-EOS"

    def __init__(self, _cid, _deadline):
        self.state = {kind: "absent" for kind in probe.KINDS}

    def command(self, command, _mode, retries=0):
        assert retries == 0
        if command == "show running-config":
            lines = []
            for kind in probe.KINDS:
                key = self.state[kind]
                if key != "absent":
                    lines.extend([f"banner {kind}", *probe.LINES[key], "EOF"])
            return "\n".join(lines)
        return ""

    def close(self):
        pass


def fake_apply(cli, key):
    kind = key.partition("-")[0]
    cli.state[kind] = key if key in probe.LINES else "absent"


def run_offline(monkeypatch, tmp_path, wrong_phase=None):
    monkeypatch.setattr(probe, "verify_owned_container", lambda _cid: None)
    monkeypatch.setattr(probe, "CampaignCli", FakeCli)
    monkeypatch.setattr(probe, "apply", fake_apply)
    monkeypatch.setattr(probe.time, "sleep", lambda _seconds: None)
    if wrong_phase:
        original = fake_apply

        def apply_with_mismatch(cli, key):
            original(cli, key)
            if key == wrong_phase:
                cli.state[key.partition("-")[0]] = "absent"

        monkeypatch.setattr(probe, "apply", apply_with_mismatch)
    output = tmp_path / "report.json"
    cid = "a" * 64
    return output, lambda: probe.run(cid, output)


def test_run_writes_verified_sanitized_report(monkeypatch, tmp_path):
    output, invoke = run_offline(monkeypatch, tmp_path)
    invoke()
    report = json.loads(output.read_text())
    assert report["complete"] is True
    assert report["verified"] is True
    assert probe.verified(report)
    assert "ROSETTA LAB ACCESS" not in output.read_text()


def test_run_writes_mismatch_report_then_raises(monkeypatch, tmp_path):
    output, invoke = run_offline(monkeypatch, tmp_path, wrong_phase="login-b")
    with pytest.raises(CampaignError, match="mismatched sanitized readback"):
        invoke()
    report = json.loads(output.read_text())
    assert report["complete"] is True
    assert report["verified"] is False
    assert report["phases"]["replace-login"]["immediate"]["login"] == "absent"
    assert "Laboratory notice" not in output.read_text()
