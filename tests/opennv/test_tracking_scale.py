"""Tests for overlapping VRF routes with Ethernet line-protocol tracking."""

from __future__ import annotations

import subprocess
import sys

import pytest

from opennv_rosetta import ROOT, parse
from opennv_rosetta.references import require_resolved
from tools import tracking_scale


@pytest.mark.parametrize("profile", tracking_scale.PLATFORMS)
def test_overlapping_partner_prefixes_round_trip_on_each_profile(profile):
    result = tracking_scale.exercise(profile, 3)

    assert result["routes"] == 6
    assert result["distinct_prefixes"] == 3
    assert result["vrfs"] == 2


def _mutated_model(profile, mutation):
    model = parse(profile, tracking_scale.generate(profile, 3))
    data = model[ROOT]
    routes = data["routing"]["vrf-static-route"]
    interfaces = {row["name"]: row["config"] for row in data["interfaces"]["interface"]}

    if mutation == "track":
        routes[0]["track"], routes[1]["track"] = routes[1]["track"], routes[0]["track"]
    elif mutation == "vrf":
        routes[0]["vrf"], routes[1]["vrf"] = routes[1]["vrf"], routes[0]["vrf"]
    elif mutation == "vlan":
        first = interfaces["GigabitEthernet1.101"]
        second = interfaces["GigabitEthernet1.102"]
        first["dot1q"], second["dot1q"] = second["dot1q"], first["dot1q"]
    elif mutation == "next-hop":
        routes[0]["next-hop"], routes[2]["next-hop"] = (
            routes[2]["next-hop"],
            routes[0]["next-hop"],
        )
    elif mutation == "distance":
        routes[0]["distance"], routes[2]["distance"] = (
            routes[2]["distance"],
            routes[0]["distance"],
        )
    else:
        raise AssertionError(f"Unknown mutation: {mutation}")

    return model


@pytest.mark.parametrize(
    "profile,mutation",
    [
        (profile, mutation)
        for profile in tracking_scale.PLATFORMS
        for mutation in ("track", "vrf", "vlan", "next-hop")
    ]
    + [(profile, "distance") for profile in ("ios", "iosxe")],
)
def test_verifier_rejects_wrong_partner_bindings_even_when_references_resolve(profile, mutation):
    model = _mutated_model(profile, mutation)

    require_resolved(model)
    with pytest.raises(ValueError):
        tracking_scale.verify_bindings(profile, 3, model)


@pytest.mark.parametrize("profile", ["bad", "eos", "iosxr"])
def test_generator_rejects_unsupported_profiles(profile):
    with pytest.raises(ValueError):
        tracking_scale.generate(profile, 1)


@pytest.mark.parametrize("profile", tracking_scale.PLATFORMS)
@pytest.mark.parametrize("pairs", [0, -1, 251, True, 1.5])
def test_generator_rejects_pair_counts_outside_limits(profile, pairs):
    with pytest.raises(ValueError):
        tracking_scale.generate(profile, pairs)


@pytest.mark.parametrize("profile", tracking_scale.PLATFORMS)
def test_highest_pair_uses_tracker_500_and_correct_address(profile):
    source = tracking_scale.generate(profile, 250)
    assert "track 500 interface GigabitEthernet1.600 line-protocol" in source.splitlines()
    distance = "" if profile == "iosxe_sdwan" else " 250"
    assert source.endswith(
        f"ip route vrf 202 198.19.249.0 255.255.255.0 198.18.3.230{distance} track 500\n"
    )


@pytest.mark.parametrize("pairs", [0, 251])
def test_cli_rejects_pair_counts_outside_limits(pairs):
    result = subprocess.run(
        [sys.executable, "-m", "tools.tracking_scale", "--pairs", str(pairs)],
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 2
    assert "Expected 1 to 250 pairs" in result.stderr


def test_cli_native_prints_one_profile_input():
    result = subprocess.run(
        [sys.executable, "-m", "tools.tracking_scale", "--native", "iosxe", "--pairs", "2"],
        check=True,
        capture_output=True,
        text=True,
    )

    assert result.stdout == tracking_scale.generate("iosxe", 2)
