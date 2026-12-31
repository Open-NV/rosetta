"""Reject false positives in the repeatable two-port SONiC traffic trial."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from lab.sonic.rip.startup import check_traffic, run
from opennv_rosetta import check_device

ROOT = Path(__file__).resolve().parents[2]
CAPTURES = ROOT / "fixtures/captures/sonic/rip/startup"


def synthetic():
    """A deliberately idealized control to mutate independently of the actual lab result."""
    report = {
        "network": "none",
        "complete": True,
        "removed": True,
        "image_config_id": run.IMAGE,
        "input_sha256": {
            **run.HASHES,
            run.METADATA: run.METADATA_SHA,
            run.CONTROL: run.CONTROL_SHA,
        },
        "traffic": {"ip_forward": True, "phases": {}},
        "phases": {},
    }
    for stage, path in (("plain", ["first"]), ("tagged", ["second"]), ("withdrawn", [])):
        state = {key: path for key in ("config_db", "app_db", "asic", "linux")}
        state.update(fpm_configured=True, fpm_session=True)
        control = {key: path for key in ("config_db", "linux", "saved", "running")}
        control["zebra"] = [
            {
                "static": True,
                "selected": True,
                "installed": True,
                "paths": [{"hop": h, "active": True, "fib": True}],
            }
            for h in path
        ]
        report["phases"][stage] = {"later": {"control": control}}
        c = {"sent": 8, "ingress": 8, "egress": 8, "first": 0, "second": 0, "client": 0}
        report["traffic"]["phases"][stage] = {
            **{point: deepcopy(state) for point in ("before", "ready", "after")},
            "errors": {"unexpected": 0, "duplicates": 0, "wrong_mac": 0, "wrong_link": 0},
            "counts": {
                "route": {**c, path[0]: 8} if path else {**c, "egress": 0},
                "first": {**c, "first": 8},
                "second": {**c, "second": 8},
                "return": {**c, "client": 8},
                "outside": {**c, "egress": 0},
            },
        }
    return report


def test_clean_software_observation_does_not_prove_switch_programming():
    report = synthetic()
    assert all(all(x.values()) for x in check_traffic.assess(report).values())
    state = report["traffic"]["phases"]["plain"]["after"]
    state["asic"] = []
    state["app_db"] = []
    result = check_traffic.assess(report)["plain"]
    assert result["software_delivery"]
    assert not result["simulated_switch_route"] and not result["application_route"]
    report["traffic"]["phases"]["withdrawn"]["ready"]["fpm_session"] = False
    removed = check_traffic.assess(report)["withdrawn"]
    assert removed["application_route"] and not removed["fpm_connection"]


@pytest.mark.parametrize(
    "fault",
    [
        "duplicate",
        "l2",
        "leak",
        "missing-ingress",
        "wrong-peer",
        "return-path",
        "outside",
        "direct",
        "missing-path",
        "query",
        "bool",
        "bool-error",
        "numeric-flag",
    ],
)
def test_a_silent_or_misdirected_link_cannot_pass(fault):
    report = synthetic()
    step = report["traffic"]["phases"]["withdrawn"]
    if fault == "duplicate":
        step["errors"]["duplicates"] = 1
    elif fault == "l2":
        step["errors"]["wrong_mac"] = 1
    elif fault == "leak":
        step["counts"]["route"]["second"] = 1
    elif fault == "missing-ingress":
        step["counts"]["route"]["ingress"] = 0
    elif fault == "wrong-peer":
        report["traffic"]["phases"]["tagged"]["counts"]["route"].update(first=8, second=0)
    elif fault == "return-path":
        step["counts"]["return"]["client"] = 7
    elif fault == "outside":
        step["counts"]["outside"]["first"] = 1
    elif fault == "direct":
        step["counts"]["first"]["first"] = 0
    elif fault == "missing-path":
        report["traffic"]["phases"]["tagged"]["after"]["linux"] = []
    elif fault == "query":
        report["phases"]["withdrawn"]["later"]["control"]["zebra"] = None
    elif fault == "bool-error":
        step["errors"]["wrong_mac"] = False
    elif fault == "numeric-flag":
        report["phases"]["plain"]["later"]["control"]["zebra"][0]["paths"][0]["fib"] = 1
    elif fault == "bool":
        step["counts"]["outside"]["egress"] = False
    assert not all(s["software_delivery"] for s in check_traffic.assess(report).values())


def test_cli_rejects_incomplete_or_private_inputs(tmp_path, capsys):
    path = tmp_path / "SENTINEL_PRIVATE"
    for data in ("SENTINEL_PRIVATE", json.dumps({**synthetic(), "removed": False}), "null"):
        path.write_text(data)
        assert check_traffic.main(path) == 2
        streams = capsys.readouterr()
        assert not streams.out and not streams.err


@pytest.mark.parametrize(
    ("trial", "integrated", "revision"),
    [
        ("traffic-integrated", True, "72d85a02fcea5029b17bb57a21da7e8b72737029"),
        ("traffic-per-daemon", False, "e9d8626129f648b7e990e1b1d32bdb9fd3acf5ca"),
    ],
)
def test_restart_with_and_without_the_integrated_file(trial, integrated, revision, capsys):
    folder = CAPTURES / trial
    path = folder / "observations.json"
    provenance = json.loads((folder / "provenance.json").read_bytes())
    report = json.loads(path.read_bytes())
    assert provenance["observations_sha256"] == run.digest(path)
    assert provenance["runner_revision"] == revision
    assert report["archive_sha256"] == run.PIN["artifact_sha256"]
    assert report["build"] == run.PIN["build_label"]
    for key in report.keys() - {"phases", "traffic"}:
        assert provenance[key] == report[key]
    assert report["traffic"].get("stage_integrated_file", True) is integrated
    assert report["phases"]["baseline"]["later"]["frr_file"] == "absent"
    results = check_traffic.assess(report)
    for stage, gateway in (("plain", ["first"]), ("tagged", ["second"]), ("withdrawn", [])):
        boot = report["phases"][stage]["later"]
        expected_file = "plain" if stage == "plain" else "tagged"
        assert boot["frr_file"] == (expected_file if integrated else "absent")
        assert boot["metadata"] == {
            "docker_routing_config_mode": "split-unified",
            "frr_mgmt_framework_config": "false",
        }
        assert boot["daemon_query_ok"] and "ripd" not in boot["responding"]
        assert boot["services"]["fpmsyncd"] == "RUNNING"
        switch = [] if integrated else gateway
        assert boot["control"]["app_db"] == switch
        sample = report["traffic"]["phases"][stage]
        for point in ("before", "ready", "after"):
            state = sample[point]
            assert state["fpm_session"] is state["fpm_configured"] is (not integrated)
            assert state["app_db"] == switch
            assert state["asic"] == ([] if point == "before" else switch)
        assert results[stage] == {
            "route_state": True,
            "controls": True,
            "clean_capture": True,
            "software_delivery": True,
            "fpm_connection": not integrated,
            "application_route": switch == gateway,
            "simulated_switch_route": switch == gateway,
        }
    assert check_traffic.main(path) == int(integrated)
    assert json.loads(capsys.readouterr().out) == results


def test_check_device_warns_about_real_startup_inputs_before_delivery():
    plans = run.inputs(True, routing_control=True)
    for stage, plan in plans.items():
        result = check_device("sonic", json.dumps(plan["db"]))
        assert result.candidate.round_trip
        expected = (
            () if stage == "withdrawn" else ("sonic-integrated-frr-loader-and-fpm-review-required",)
        )
        assert result.candidate.issues == expected
        assert result.passed_offline_checks is (stage == "withdrawn")
