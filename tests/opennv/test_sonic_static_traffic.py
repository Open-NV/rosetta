"""Reject false positives in the repeatable two-port SONiC traffic trial."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from lab.sonic.rip.startup import check_traffic, run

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
