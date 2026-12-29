"""Offline checks for the pinned direct-FRR IGMP trial and replay gate."""

import copy
import hashlib
import json
from pathlib import Path

import pytest

from lab.sonic.igmp import guest, run


def sample(phase="complete"):
    if phase != "complete":
        return {
            "phase": phase,
            "execution": "direct-packaged-frr",
            "config_db_applied": False,
            "completed_observations": [],
        }
    return {
        "phase": "complete",
        "execution": "direct-packaged-frr",
        "config_db_applied": False,
        "normal_startup": False,
        "hardware_tested": False,
        "observations": copy.deepcopy(run.EXPECTED_OBSERVATIONS),
    }


def test_trial_inputs_are_fixed_and_guest_source_is_hash_pinned():
    args = run.inputs()
    program = (run.BASE / "guest.py").read_bytes()
    assert args[:2] == ["-I", "-c"] and args[2].encode("ascii") == program
    assert hashlib.sha256(program).hexdigest() == run.GUEST_SHA256
    assert guest.CONFIGS["initial"] == (
        "ip igmp",
        "ip igmp version 3",
        "ip igmp query-interval 125",
        "ip igmp query-max-response-time 80",
        "ip igmp last-member-query-interval 25",
        "ip igmp last-member-query-count 3",
    )
    assert guest.JOIN_COMMAND in (run.BASE / "guest.py").read_text()
    assert guest.CONFIGS["changed"][2] == "ip igmp query-interval 150"
    assert guest.CONFIGS["restored"] == guest.CONFIGS["initial"]


def test_config_readback_keeps_only_the_fixed_interface_commands():
    lines = [
        "Current configuration:",
        "!",
        "frr version 10.7.1",
        "interface Ethernet8",
        " ip igmp query-interval 125",
        " ip igmp",
        " ip igmp version 3",
        " ip igmp query-max-response-time 80",
        " ip igmp last-member-query-count 3",
        " ip igmp last-member-query-interval 25",
        "!",
        "line vty",
        "!",
    ]
    assert set(guest.project_config("\n".join(lines))) == set(guest.CONFIGS["initial"])


@pytest.mark.parametrize(
    "append",
    [
        " ip igmp version 1",
        " ip igmp join 232.64.0.2 192.0.2.100",
        " ip igmp\n ip igmp query-interval 125",
        " ip pim sparse-mode",
        "router pim",
        "interface Ethernet4",
    ],
)
def test_config_projection_refuses_duplicate_unknown_or_unscoped_commands(append):
    raw = "interface Ethernet8\n ip igmp\n" + append + "\n!\n"
    with pytest.raises(ValueError):
        guest.project_config(raw)


def test_live_interface_readback_projects_only_reviewed_timer_fields(monkeypatch):
    raw = {
        "Ethernet8": {
            "interfaceName": "Ethernet8",
            "version": 3,
            "querier": "local",
            "timerQueryInterval": 125,
            "timerQueryResponseIntervalMsec": 8000,
            "lastMemberQueryCount": 3,
            "timerLastMemberQueryMsec": 7500,
            "private-canary": "discarded",
        }
    }
    monkeypatch.setattr(guest, "vty", lambda *args: json.dumps(raw))
    observation = guest.interface_readback()
    assert observation == run.EXPECTED_OBSERVATIONS["initial"]["interface"]
    assert "private-canary" not in json.dumps(observation)


def test_join_readback_requires_the_one_reviewed_source_group(monkeypatch):
    raw = {
        "vrf": "default",
        "Ethernet8": {
            "name": "Ethernet8",
            "groups": [
                {
                    "source": guest.SOURCE,
                    "group": guest.GROUP,
                    "primaryAddr": "192.0.2.8",
                    "sockFd": 3,
                    "upTime": "00:00:01",
                }
            ],
        },
    }
    monkeypatch.setattr(guest, "vty", lambda *args: json.dumps(raw))
    assert guest.join_readback(True) is True
    raw["OtherInterface"] = raw["Ethernet8"]
    monkeypatch.setattr(guest, "vty", lambda *args: json.dumps(raw))
    with pytest.raises(ValueError):
        guest.join_readback(True)


def test_replay_accepts_fixed_complete_and_useful_partial_reports():
    complete = run.check(sample())
    assert complete["matched"] is True
    assert complete["execution"] == "direct-packaged-frr"
    assert complete["config_db_applied"] is False
    partial = run.check(sample("changed"))
    assert partial == {
        "matched": False,
        "phase": "changed",
        "completed_observations": [],
        "execution": "direct-packaged-frr",
        "config_db_applied": False,
    }


@pytest.mark.parametrize(
    "mutate",
    [
        lambda row: row.update(config_db_applied=True),
        lambda row: row["observations"]["initial"]["interface"].update(query_interval=150),
        lambda row: row["observations"].update(private="canary"),
        lambda row: row.update(raw_text="private canary"),
        lambda row: row["observations"].update(join_command_exit=1),
        lambda row: row.pop("hardware_tested"),
    ],
)
def test_replay_rejects_unsupported_or_leaky_results(mutate):
    row = sample()
    mutate(row)
    with pytest.raises(ValueError):
        run.check(row)


def test_host_runner_passes_only_fixed_guest_and_returns_replay_projection(monkeypatch):
    calls = []

    def execute(args, label, timeout):
        calls.append((args, label, timeout))
        return sample()

    monkeypatch.setattr(run.frr_lab, "execute", execute)
    report = run.run()
    assert report["matched"] is True
    assert calls == [(run.inputs(), run.LABEL, 90)]


def test_guest_script_has_no_host_or_configdb_delivery_path():
    source = (Path(__file__).parents[2] / "lab/sonic/igmp/guest.py").read_text()
    assert "sonic-cfggen" not in source and "CONFIG_DB" not in source
    assert guest.JOIN_COMMAND in source
    assert '"config_db_applied": False' in source
