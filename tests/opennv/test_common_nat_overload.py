"""Common IOS-family LAN-to-WAN interface PAT behavior."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, check_device, parse, translate

BASE = Path(__file__).parents[2]


def workflow(profile: str) -> str:
    return next(
        row["native"]
        for row in json.loads((BASE / f"fixtures/research/{profile}.json").read_text())
        if row["id"] == f"{profile}-nat44-interface-pat-edge"
    )


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_lan_to_wan_interface_pat_roundtrips_and_flags_inside_target(profile):
    native = workflow(profile)
    model = parse(profile, native)
    device = model[ROOT]
    interfaces = {row["name"]: row["config"] for row in device["interfaces"]["interface"]}
    (mapping,) = device["nat44"]["dynamic-mapping"]

    assert interfaces["GigabitEthernet0/0"]["address"] == ["192.0.2.1/24"]
    assert interfaces["GigabitEthernet0/1"]["address"] == ["198.51.100.1/24"]
    assert mapping == {
        "access-list": "LAN",
        "interface": "GigabitEthernet0/1",
        "overload": True,
        "position": 1,
    }

    rendered = translate(profile, model)
    assert parse(profile, rendered) == model
    correct = check_device(profile, native, readback=rendered)
    assert correct.passed_offline_checks
    assert "nat44-overload-uses-inside-address-review-required" not in correct.candidate.issues

    inside_target = native.replace(
        "interface GigabitEthernet0/1 overload", "interface GigabitEthernet0/0 overload"
    )
    candidate = check_device(profile, inside_target).candidate
    assert "nat44-overload-uses-inside-address-review-required" in candidate.issues
    inside_model = parse(profile, inside_target)
    assert parse(profile, translate(profile, inside_model)) == inside_model

    changed_readback = rendered.replace(
        "interface GigabitEthernet0/1 overload",
        "interface GigabitEthernet0/0 overload",
        1,
    )
    assert check_device(profile, native, readback=changed_readback).comparison == "different"


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_no_inferred_outside_role_for_a_loopback_address_source(profile):
    native = "interface Loopback1\n ip address 198.51.100.10 255.255.255.255\n!\n" + workflow(
        profile
    ).replace("interface GigabitEthernet0/1 overload", "interface Loopback1 overload")
    result = check_device(profile, native)
    assert result.candidate.round_trip
    assert not result.candidate.unresolved
    assert "nat44-overload-uses-inside-address-review-required" not in result.candidate.issues
