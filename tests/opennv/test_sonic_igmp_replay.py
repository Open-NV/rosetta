"""Replay and provenance checks for the pinned direct-FRR IGMP capture."""

import copy
import json
from pathlib import Path

import pytest

from lab.sonic.igmp import guest, run

ROOT = Path(__file__).parents[2]
CAPTURE = ROOT / "fixtures/captures/sonic/igmp/direct-frr.json"
RESEARCH = ROOT / "fixtures/research/sonic.json"
CASE_ID = "sonic-igmp-join-and-query"


def capture():
    return json.loads(CAPTURE.read_text())


def research_case():
    return next(row for row in json.loads(RESEARCH.read_text()) if row["id"] == CASE_ID)


def guest_result(report=None):
    report = capture() if report is None else report
    return {
        "phase": "complete",
        "execution": report["execution"],
        "config_db_applied": report["config_db_applied"],
        "normal_startup": report["normal_startup"],
        "hardware_tested": report["hardware_tested"],
        "observations": report["observations"],
    }


def test_capture_replays_through_run_check_and_matches_fixed_guest_inputs():
    report = capture()
    assert run.check(guest_result(report)) == report
    assert run.inputs()[:2] == ["-I", "-c"]
    assert run.inputs()[2] == (run.BASE / "guest.py").read_text()
    assert report["guest_sha256"] == run.GUEST_SHA256
    assert report["build_label"] == "master.1318746-cbd805516"
    assert report["image_config_id"] == run.IMAGE
    assert report["config_db_applied"] is False


def test_native_join_and_query_row_matches_fixed_igmp_stimuli():
    row = research_case()
    assert row["feature"] == "igmp-and-mld"
    assert row["source"].endswith(
        "/cbd805516d447590cbfaa934ee0a444a66673b2f/src/sonic-frr-mgmt-framework/frrcfgd/frrcfgd.py"
    )
    native = json.loads(row["native"])
    native_join = native["IGMP_INTERFACE"]["Ethernet8|232.64.0.1|192.0.2.100"]
    assert native_join == {"enable": "true"}
    native_query = native["IGMP_INTERFACE_QUERY"]["Ethernet8"]
    assert native_query == {
        "enabled": "true",
        "version": "3",
        "query-interval": "125",
        "query-max-response-time": "80",
        "last-member-query-count": "3",
        "last-member-query-interval": "25",
    }
    assert guest.CONFIGS["initial"] == (
        "ip igmp",
        "ip igmp version 3",
        "ip igmp query-interval 125",
        "ip igmp query-max-response-time 80",
        "ip igmp last-member-query-interval 25",
        "ip igmp last-member-query-count 3",
    )
    # CONFIG_DB enable=true is FRR's `ip igmp`; its `ip igmp join` alias is
    # recorded by FRR as the canonical `ip igmp join-group` running-config line.
    assert guest.JOIN_COMMAND == "ip igmp join 232.64.0.1 192.0.2.100"
    assert "ip igmp join-group 232.64.0.1 192.0.2.100" in report_join_config()


def report_join_config():
    return capture()["observations"]["join"]["config"]


def test_capture_exposes_only_normalized_observations_and_command_outcomes():
    report = capture()
    assert set(report) == {
        "build_label",
        "config_db_applied",
        "daemons",
        "execution",
        "frr",
        "guest_sha256",
        "hardware_tested",
        "image_config_id",
        "matched",
        "normal_startup",
        "observations",
    }
    assert report["matched"] is True
    assert report["execution"] == "direct-packaged-frr"
    assert report["frr"] == "10.7.1"
    assert report["daemons"] == ["zebra", "mgmtd", "pimd"]
    assert report["observations"]["initial"]["response"] == "quiet"
    for phase in ("join", "changed", "restored", "final"):
        assert report["observations"][phase]["response"] == "no-changes-note"
    serialized = json.dumps(report, sort_keys=True)
    for forbidden in ("No changes found", "raw_text", "stderr", "stdout", "sockFd", "upTime"):
        assert forbidden not in serialized


@pytest.mark.parametrize(
    "mutation",
    [
        lambda data: data["observations"]["changed"]["interface"].update(query_interval=151),
        lambda data: data["observations"]["restored"]["config"].append(
            "ip igmp query-interval 151"
        ),
        lambda data: data["observations"]["join"].update(joined=False),
        lambda data: data["observations"]["final"].update(joined=True),
        lambda data: data["observations"]["join"]["config"].remove(
            "ip igmp join-group 232.64.0.1 192.0.2.100"
        ),
        lambda data: data["observations"]["join"]["config"].append(
            "ip igmp join 232.64.0.1 192.0.2.100"
        ),
        lambda data: data["observations"]["changed"].update(
            response="No changes found to be committed!"
        ),
        lambda data: data.update(raw_text="private command output"),
        lambda data: data["observations"].update(stderr="private command output"),
    ],
)
def test_replay_rejects_timer_membership_command_note_and_raw_drift(mutation):
    result = copy.deepcopy(guest_result())
    mutation(result)
    with pytest.raises(ValueError):
        run.check(result)


def test_native_enable_and_join_projection_are_not_claimed_as_configdb_trial():
    report = capture()
    assert report["config_db_applied"] is False
    assert report["normal_startup"] is False
    assert report["observations"]["join"]["joined"] is True
    assert report["observations"]["final"]["joined"] is False
    assert report["observations"]["changed"]["interface"]["query_interval"] == 150
    assert report["observations"]["restored"]["interface"]["query_interval"] == 125
