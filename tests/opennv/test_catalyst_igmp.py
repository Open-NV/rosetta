"""Keep router-port state distinct from dynamic discovery and template support."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate

PREFIX = "ip igmp snooping vlan 125 "
PORT = "mrouter interface GigabitEthernet1/0/2"
SUPPLEMENT = Path(__file__).parents[2] / "fixtures/supplements/iosxe-sdwan-cnim-igmp.json"


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_mrouter_entries_removal_and_immediate_leave_are_per_vlan(profile):
    raw = """ip igmp snooping
ip igmp snooping vlan 125 immediate-leave
ip igmp snooping vlan 125 mrouter interface gigabitethernet 1/0/2
no ip igmp snooping vlan 125 mrouter interface Port-channel48
no ip igmp snooping vlan 126 immediate-leave
ip igmp snooping vlan 126 mrouter interface Port-channel48
"""
    model = parse(profile, raw)
    vlans = model[ROOT]["multicast"]["snooping-vlan"]
    assert vlans == [
        {
            "vlan-id": 125,
            "immediate-leave": True,
            "static-router-port": [
                {"interface": "GigabitEthernet1/0/2", "configured": True},
                {"interface": "Port-channel48", "configured": False},
            ],
        },
        {
            "vlan-id": 126,
            "immediate-leave": False,
            "static-router-port": [{"interface": "Port-channel48", "configured": True}],
        },
    ]
    assert parse(profile, translate(profile, model)) == model
    result = check_device(profile, raw, readback=raw)
    assert {
        "igmp-immediate-leave-single-receiver-per-port-required",
        "igmp-router-port-membership-and-forwarding-review-required",
    } <= set(result.candidate.issues)
    assert not result.passed_offline_checks
    vlans[1]["static-router-port"][0]["interface"] = "Vlan126"
    with pytest.raises(ConfigError):
        validate(model)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "tail",
    [
        PORT + "\nno " + PREFIX + PORT.lower(),
        PORT + "\n" + PREFIX + PORT,
        "immediate-leave\nno " + PREFIX + "immediate-leave",
        "immediate-leave now",
        "mrouter interface Port-channel0",
        "mrouter interface Port-channel49",
        "mrouter interface Ethernet1/1.1",
        "mrouter interface Vlan125",
        "mrouter interface GigabitEthernet1/0/1 extra",
        "mrouter interface Loopback1",
        "mrouter interface Port-channel01",
        "mrouter interface GigabitEthernet1/0/1.125",
    ],
)
def test_invalid_or_ambiguous_igmp_state(profile, tail):
    with pytest.raises(ConfigError):
        parse(profile, PREFIX + tail + "\n")


@pytest.mark.parametrize("profile", ["nxos", "eos", "iosxe_sdwan", "iosxr"])
def test_catalyst_router_ports_do_not_transfer_to_another_profile(profile):
    with pytest.raises(ConfigError):
        parse(profile, PREFIX + PORT + "\n")
    with pytest.raises(ConfigError):
        translate(profile, parse("iosxe", PREFIX + PORT + "\n"))


def test_unqualified_cnim_examples_check_standalone_syntax_only():
    supplement = json.loads(SUPPLEMENT.read_bytes())
    assert supplement["qualification_status"] == "unknown"
    assert supplement["syntax_profile"] == "iosxe" and supplement["profile"] == "iosxe_sdwan"
    cases = supplement["cases"]
    assert len({c["id"] for c in cases}) == len(cases) == 10
    assert sum(c["expected_offline"] for c in cases) == 7
    for case in cases:
        raw = case["native"]
        with pytest.raises(ConfigError):
            parse("iosxe_sdwan", raw)
        if case["expected_offline"]:
            model = parse("iosxe", raw)
            assert parse("iosxe", translate("iosxe", model)) == model
        else:
            with pytest.raises(ConfigError):
                parse("iosxe", raw)
