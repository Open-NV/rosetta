"""The original BPDU filtering prediction failed. Protect the measured behavior on replay."""

import hashlib
import json
from pathlib import Path

import pytest

from lab import batch
from lab.eos.campaign.run import CampaignError
from lab.eos.stp_live import precedence, recovery
from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate
from opennv_rosetta.model import merge
from opennv_rosetta.openconfig import to_openconfig

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"
BASE = FIXTURES / "captures/eos"


def load(name):
    return json.loads((BASE / ("stp-" + name) / "observations.json").read_bytes())


def native(name):
    rows = json.loads((FIXTURES / "research/eos.json").read_bytes())
    return next(r["native"] for r in rows if r["id"] == "eos-bpdu-recovery-" + name)


@pytest.mark.parametrize(
    "name,module,total", [("recovery", recovery, 6), ("precedence", precedence, 3)]
)
def test_recorded_hypothesis_and_fresh_guest_replay(tmp_path, name, module, total):
    folder = BASE / ("stp-" + name)
    raw = (folder / "observations.json").read_bytes()
    info = json.loads((folder / "provenance.json").read_bytes())
    assert hashlib.sha256(raw).hexdigest() == info["capture_sha256"]
    assert info["plan_sha256"] == module.PLAN
    assert info["peer_sha256"] == recovery.PEER_HASH
    assert info["removed"] is True and info["network"] == "none"
    report = load(name)
    assert module.counts(report) == (total, total)
    if name == "recovery":
        assert info["initial_run"]["failed"] == 1
        assert recovery.counts(report, initial_prediction=True) == (5, 6)
    else:
        assert info["initial_run"]["failed"] == 0
    jobs, _ = batch.arguments(["--eos", "stp-" + name, "--plan"])
    private = tmp_path / "captures" / folder.name
    private.mkdir(parents=True)
    (private / "observations.json").write_bytes(raw)
    assert batch.case_counts(jobs[0], tmp_path) == {"passed": total, "failed": 0}


@pytest.mark.parametrize(
    "trial,phase,case",
    [
        ("recovery", "timer-only", "timer-only"),
        ("recovery", "cause-specific", "override"),
        ("recovery", "shared", "host"),
        ("recovery", "interface-filter", "filter-guard-enable"),
        ("recovery", "edge-filter", "global-filter"),
        ("precedence", "guard-on", "filter-guard-enable"),
        ("precedence", "guard-off", "filter-guard-disable"),
        ("precedence", "guard-restored", "filter-guard-enable"),
    ],
)
def test_typed_fragments_match_selected_running_configuration(trial, phase, case):
    text = native(case)
    model = parse("eos", text)
    rendered = translate("eos", model)
    assert parse("eos", rendered) == model
    # The default access mode was omitted in both virtual switch readbacks.
    requested = recovery.saved(rendered + "end\n")
    assert "switchport mode access" in requested
    requested.remove("switchport mode access")
    row = load(trial)["phases"][phase]
    assert requested == row["before"] == row.get("repeat", row.get("after"))
    issues = check_device("eos", text).candidate.issues
    assert ("eos-bpduguard-with-filter-can-disable-port" in issues) == (
        case in {"filter-guard-enable", "global-filter"}
    )
    assert ("eos-bpduguard-retry-enablement-unconfirmed" in issues) == (case == "timer-only")


def test_activation_and_retry_delay_are_separate():
    phases = load("recovery")["phases"]
    assert phases["timer-only"]["policy"] == {"enabled": False, "seconds": 30}
    assert phases["timer-only"]["samples"][-1] == [43.2, "errdisabled"]
    assert phases["timer-only"]["manual"] is True
    for name in ("cause-specific", "shared"):
        assert phases[name]["policy"] == {"enabled": True, "seconds": 30}
        assert phases[name]["manual"] is False
        assert phases[name]["samples"][-1][1] == "connected"
        assert phases[name]["after"]["received"] == [4, 4, 0]
    assert recovery.SLOW in phases["cause-specific"]["repeat"]
    assert recovery.FAST not in phases["shared"]["repeat"]


def test_the_reported_error_reason_tracks_the_guard_not_the_filter():
    phases = load("precedence")["phases"]
    assert [p["reason"] for p in phases.values()] == ["bpduguard", "none", "bpduguard"]
    assert [p["during"]["received"][0] for p in phases.values()] == [0, 4, 0]
    assert all(recovery.PER_PORT in p["before"] for p in phases.values())
    assert precedence.reason("Et2  errdisabled bpduguard") == "bpduguard"
    assert precedence.reason("Et2  errdisabled link-flap") == "other"
    with pytest.raises(CampaignError):
        precedence.reason("Et2 errdisabled link-flap\nEt2 errdisabled bpduguard")
    phases["guard-on"]["reason"] = "other"
    assert precedence.counts({**load("precedence"), "phases": phases}) == (2, 3)


def test_unexpected_timer_bounds_status_or_evidence_cannot_pass():
    assert recovery.recovery("  bpduguard     Disabled    30 ") == {"enabled": False, "seconds": 30}
    assert recovery.recovery("  bpduguard Enabled 30\n  bpduguard Disabled 30") is None
    report = load("recovery")
    report["range"][0][1] = True
    with pytest.raises(ValueError):
        recovery.counts(report)
    report = load("recovery")
    report["phases"]["shared"]["samples"].reverse()
    with pytest.raises(ValueError):
        recovery.counts(report)
    for key, value in (
        ("sent", False),
        ("removed", False),
        ("policy", None),
        ("manual", True),
        ("after", {"status": "connected", "received": [4, 4, 4]}),
    ):
        report = load("recovery")
        report["phases"]["shared"][key] = value
        assert recovery.counts(report) == (5, 6)


def test_guard_profile_and_timers_cannot_be_changed_silently():
    model = parse("eos", native("override"))
    with pytest.raises(ConfigError, match="recovery"):
        to_openconfig(model, platform="eos")
    with pytest.raises(ConfigError):
        merge(parse("eos", native("host")), model)
    model[ROOT]["system"]["config"]["ethernet"] = {"profile": "iosxe", "recovery-interval": 30}
    with pytest.raises(ConfigError):
        validate(model)
    for command in (
        "errdisable recovery interval 030",
        "errdisable recovery interval " + "9" * 5000,
        "errdisable recovery cause bpduguard interval 0030",
    ):
        with pytest.raises(ConfigError):
            parse("eos", command)
