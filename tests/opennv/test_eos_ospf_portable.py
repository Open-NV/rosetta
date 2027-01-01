"""Prove exactly which part of the translated link the isolated peer observed."""

import json
from pathlib import Path

import pytest

from lab.eos.ospf import portable
from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.openconfig import to_openconfig

BASE = Path(__file__).resolve().parents[2]
REPORT = json.loads((BASE / "fixtures/captures/eos/ospf/portable.json").read_text())
STAGES = REPORT["stages"]


def test_captured_translation_and_membership_changes():
    assert REPORT["complete"] and REPORT["network_mode"] == "none"
    assert REPORT["setup"] == ["ip routing"]
    assert tuple(REPORT["translated"]) == portable.candidate()
    assert STAGES["initial"] == STAGES["restore"] == STAGES["reset"]
    assert STAGES["short_removal"] == STAGES["cost_90"]
    assert REPORT["short_removal"] == "incomplete_command"
    assert STAGES["cost_90"] == STAGES["initial"].replace("cost 45", "cost 90")
    assert STAGES["remove_membership"] == STAGES["cost_90"].replace("   ip ospf area 0.0.0.0\n", "")
    assert STAGES["override"] == STAGES["initial"].replace(
        portable.DEFAULT_LIMIT, portable.OVERRIDE
    )
    assert set(STAGES) == {
        "initial",
        "cost_90",
        "short_removal",
        "remove_membership",
        "restore",
        "override",
        "reset",
    }
    expected = parse("eos", (BASE / "examples/ospf/eos.cfg").read_text())
    expected[ROOT]["routing"]["ospfv2-process"][0]["eos-max-lsa"] = {"maximum-lsa": 12000}
    assert parse("eos", STAGES["initial"]) == expected


@pytest.mark.parametrize("stage", STAGES)
def test_replay_selected_eos_configuration_without_dropping_the_limit(stage):
    selected = STAGES[stage]
    assert portable.selected_config(selected) == selected
    doc = parse("eos", selected)
    assert parse("eos", translate("eos", doc)) == doc
    with pytest.raises(ConfigError):
        to_openconfig(doc, platform="eos")


def test_observations_require_exact_peer_and_clean_timeouts():
    message = (
        "203.0.113.1 > 224.0.0.5: OSPFv2, Hello, length 44\n"
        "Router-ID 192.0.2.1, Backbone Area, Authentication Type: none (0)\n"
        "Hello Timer 10s, Dead Timer 40s, Mask 255.255.255.252, Priority 0"
    )
    hello = portable.observe(message, 0, expect_hello=True)
    assert REPORT["peer"] == {
        "initial": hello,
        "restore": hello,
        "remove_membership": portable.observe("", 124, expect_hello=False),
    }
    for output, status, expect in (
        (message.replace("192.0.2.1", "192.0.2.2"), 0, True),
        (message.replace("Backbone Area", "Area 1"), 0, True),
        (message, 124, False),
        ("", 1, False),
        ("", 124, True),
    ):
        with pytest.raises(portable.CampaignError):
            portable.observe(output, status, expect_hello=expect)


def test_selection_is_scoped_and_rejects_unexpected_commands():
    assert (
        portable.selected_config("interface Ethernet2\n   ip ospf cost 45\n" + STAGES["initial"])
        == STAGES["initial"]
    )
    with pytest.raises(portable.CampaignError):
        portable.selected_config(STAGES["initial"] + "   max-lsa 10000\n")
