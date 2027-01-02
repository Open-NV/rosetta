"""Prove the split-file startup check distinguishes saved files and serving daemons."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from lab.sonic.split.startup import guest, replay, run
from opennv_rosetta import sonic_split

TRIALS = Path(__file__).resolve().parents[2] / "fixtures/captures/sonic/split/startup"


def trial(number):
    return json.loads((TRIALS / f"trial-{number}.json").read_text())


@pytest.mark.parametrize("number", [1, 2])
def test_two_restarts_activate_changed_bgp_only(number):
    report = trial(number)
    observed = replay.verify(report)
    for stage, files in run.inputs().items():
        saved = {name: files[name] for name in ("config_db.json", "bgpd.conf")}
        active = {**saved, "bgpd.conf": observed[stage]}
        assert sonic_split.parse(saved) == sonic_split.parse(active)
        sample = report["stages"][stage]["samples"][0]
        assert sample["saved_files"]["ripd"] == "matched"
        assert "ripd" in sample["router_sections"]
        assert "ripd" not in sample["responding"]


@pytest.mark.parametrize(
    "fault",
    [
        "missing-service",
        "missing-file",
        "stale-router",
        "false-positive",
        "missing-table",
        "unknown-lines",
        "missing-sample",
        "error",
        "boot",
        "missing-removal",
    ],
)
def test_negative_or_inconsistent_evidence_is_never_accepted(fault):
    report = trial(1)
    stage = report["stages"]["changed"]
    first = stage["samples"][0]
    if fault == "missing-service":
        first["responding"].remove("bgpd")
    elif fault == "missing-file":
        first["saved_files"]["eigrpd"] = "absent"
    elif fault == "stale-router":
        first["selected_bgp"] = report["stages"]["installed"]["samples"][0]["selected_bgp"]
    elif fault == "false-positive":
        first["responding"].append("ripngd")
    elif fault == "missing-table":
        first["active_tables"]["INTERFACE"] = False
    elif fault == "unknown-lines":
        first["other_bgp_lines"] = 1
    elif fault == "missing-sample":
        stage["samples"].pop()
    elif fault == "error":
        stage["syntax"]["ospf6d"]["diagnostics"] = True
    elif fault == "boot":
        report["stages"]["baseline"]["samples"][0]["router_sections"] = ["ripd"]
    else:
        report["removed"] = False
    with pytest.raises(ValueError):
        replay.verify(report)


def test_cli_projection_does_not_collect_unrelated_configuration():
    files = run.inputs()
    known = files["installed"]["bgpd.conf"]
    allowed = {line.strip() for line in known.splitlines()}
    line = " neighbor 192.0.2.1 description private-label"
    raw = "device test\n" + known.replace("exit\n", line + "\nexit\n") + "unrelated text\n"
    result, unknown = guest.selected_bgp(raw, allowed)
    assert "\n".join(result) + "\n" == known
    assert unknown == 1
    rip = guest.selected_rip(
        "router rip\n network Ethernet0\n unsupported private-label\nexit\nrouter ripng\n network Ethernet4\nexit\n",
        files,
    )
    assert rip["ripd"] == {"selected": ["router rip", " network Ethernet0"], "other": 1}
    assert rip["ripngd"] == {"selected": ["router ripng", " network Ethernet4"], "other": 0}
    assert "private-label" not in json.dumps(rip)


def test_a_saved_file_must_survive_in_both_samples():
    report = trial(1)
    saved = deepcopy(report["stages"]["installed"]["samples"])
    assert saved[0]["saved_files"] == saved[1]["saved_files"]
    report["stages"]["installed"]["samples"][1]["saved_files"]["bgpd"] = "other"
    with pytest.raises(ValueError):
        replay.verify(report)


@pytest.mark.parametrize(
    "fault", ["port", "process", "missing-route", "stale-peer", "extra-setting", "timer", "session"]
)
def test_extended_trial_rejects_unobserved_service_or_route_claims(fault):
    report = trial(2)
    sample = report["stages"]["changed"]["samples"][1]
    if fault == "port":
        sample["udp_bound"]["ripngd"] = True
    elif fault == "process":
        sample["processes"].append("ripd")
    elif fault == "missing-route":
        sample["bgp"]["ipv6"]["in_bgp_table"] = False
    elif fault == "stale-peer":
        sample["bgp"]["ipv4"]["remote_as"] = 64513
    elif fault == "extra-setting":
        sample["rip"]["ripngd"]["other"] = 1
    elif fault == "timer":
        sample["rip"]["ripd"]["selected"].remove(" timers basic 15 90 60")
    else:
        sample["bgp"]["ipv6"]["established"] = True
    with pytest.raises(ValueError):
        replay.verify(report)
