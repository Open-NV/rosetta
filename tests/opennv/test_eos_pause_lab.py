"""Keep the software ingress point, saved CLI and device counters separate."""

import json
from pathlib import Path

import pytest

from lab.eos.link import pause
from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.cisco_pause import read_snapshot
from opennv_rosetta.ethernet_pair import check_ethernet_pair
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"
DEVICES = FIXTURES / "devices/ethernet"
REPORT = json.loads((FIXTURES / "captures/eos/link/pause.json").read_text())
STAGES = REPORT["observations"]


def test_ios_to_eos_translation_matches_actual_configuration():
    src = (DEVICES / "ios-10g-pause.cfg").read_text()
    data = json.loads((DEVICES / "ios-10g-pause.json").read_text())
    assert to_openconfig(parse("ios", src), platform="ios") == data
    model = from_openconfig(
        data, platform="eos", interface_map={"TenGigabitEthernet1/2": "Ethernet1"}
    )
    assert translate("eos", model) == (DEVICES / "eos-10g-pause.cfg").read_text()
    assert model == parse("eos", STAGES["both_on"]["selected"])
    assert STAGES["both_on"] == STAGES["restore"]
    assert REPORT["complete"] and REPORT["network_mode"] == "none"
    assert REPORT["command"] == "show flowcontrol interface ethernet 1"
    assert list(STAGES) == list(pause.SETTINGS)
    assert REPORT["initial"]["table"].splitlines()[-1] == "Et1 off unknown off unknown 0 0"


@pytest.mark.parametrize("name", pause.SETTINGS)
def test_directional_readback_and_counter_limit(name):
    stage = STAGES[name]
    send, receive = pause.SETTINGS[name]
    expected = pause.candidate(stage["input"], send, receive)
    assert sorted(line.strip() for line in stage["selected"].splitlines()) == sorted(
        (pause.PORT, *expected)
    )
    assert pause.selected_config(stage["selected"]) == stage["selected"]
    if send != receive:
        assert stage["input"] == "eos"
        with pytest.raises(ConfigError):
            to_openconfig(parse("eos", stage["selected"]), platform="eos")
    for key in ("before", "after"):
        snap = stage[key]
        state = read_snapshot("eos", "Ethernet1", snap["table"])
        assert state.modes == {
            "send": (send == "on", "unknown"),
            "receive": (receive == "on", "unknown"),
        }
        assert state.received == snap["rx"] == 0
        assert state.sent == snap["tx"] == 0
    if name in {"both_on", "both_off", "restore"}:
        assert stage["peer"] == {"transmitted": 3, "seen": 3, "pause_quanta": 0}
    else:
        assert "peer" not in stage


def test_an_unknown_eos_mode_can_never_prove_that_the_peer_is_responding():
    data = STAGES["both_on"]
    result = check_ethernet_pair(
        "ios",
        (DEVICES / "ios-10g-pause.cfg").read_text(),
        "eos",
        data["selected"],
        left_flowcontrol="Interface Send Receive\nTe1/2 on on\n",
        right_flowcontrol=data["after"]["table"],
    )
    assert not result.passed_pair_checks
    assert "pause-right-send-operation-unverified" in result.reviews
    assert "pause-right-receive-operation-unverified" in result.reviews
    assert "pause-left-to-right-operational" not in result.compared
    assert "pause-right-to-left-operational" not in result.compared
    assert not result.issues


def test_eos_evidence_is_scoped_and_rejects_unrecognized_content():
    source = STAGES["both_on"]
    text = source["after"]["table"]
    for bad in (
        text.replace("Et1 ", "Et10 "),
        text.replace("unknown", "maybe"),
        text.replace("Et1", "Te1"),
        text.replace("Et1 on", "Et1 desired"),
        text + "Et1 off off off off 0 0\n",
    ):
        with pytest.raises(ConfigError):
            read_snapshot("eos", "Ethernet1", bad)
    assert pause.selected_config("interface Ethernet10\n   flowcontrol receive on\n") == "\n"
    with pytest.raises(pause.CampaignError):
        pause.selected_config("interface Ethernet1\n   flowcontrol send desired\n")


def test_eos_priority_trial_detects_missing_pfc_even_when_the_port_is_visible():
    from lab.eos.link import priority

    data = json.loads((FIXTURES / "captures/eos/link/priority.json").read_text())
    assert data["complete"] and data["network_mode"] == "none"
    stages = data["observations"]
    assert list(stages) == list(priority.STAGES)
    for stage, command in priority.STAGES.items():
        row = stages[stage]
        assert row["command"] == command
        assert row["description_seen"] is True
        assert row["selected"] == ""
        assert "rejected" not in row
        if command in {priority.MODE, priority.PRIORITY}:
            assert row["notice"] == "hardware_or_initialization"
        else:
            assert "notice" not in row
    assert priority.notice("unrecognized response") == "other"
    assert (
        priority.notice(
            "% The hardware does not support priority flow control, or forwarding agent is still initializing."
        )
        == "hardware_or_initialization"
    )
    assert stages["priority_only"]["command"] == stages["documented_order"]["command"]
    assert stages["mode_first"]["command"] == stages["enabled"]["command"]


def test_eos_priority_trial_requires_positive_control_on_the_selected_port():
    from lab.eos.link import priority

    marker = f"{priority.PORT}\n   {priority.MARKER}\n"
    other = f"interface Ethernet10\n   {priority.MODE}\n"
    assert priority.selected(marker + other) == ""
    settings = f"   {priority.MODE}\n   {priority.PRIORITY}\n"
    assert priority.selected(other + marker + settings) == f"{priority.PORT}\n" + settings
    for bad in (
        other,
        marker.replace("Ethernet1", "Ethernet10"),
        marker + marker,
        marker + "   priority-flow-control priority 4 no-drop\n",
        marker + settings * 2,
    ):
        with pytest.raises(priority.CampaignError):
            priority.selected(bad)
