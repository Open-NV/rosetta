"""EOS PTP typed projection tests."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.eos_ptp import Projection, render, validate
from opennv_rosetta.native import inspect

HARDWARE = json.loads((Path(__file__).parents[2] / "fixtures/hardware/eos.json").read_text())
EXISTING = next(row for row in HARDWARE if row["id"] == "eos-7050-ptp-boundary-clock")
CASES = (
    EXISTING["native"],
    "ptp mode gptp\ninterface Ethernet2\n ptp enable\n",
    "ptp mode boundary\ninterface Ethernet3\n ptp enable\n ptp delay-mechanism p2p\n",
)


def project(native):
    projection = Projection("eos")
    for statement in inspect("eos", native).statements:
        projection.consume(statement)
    return projection.data()


@pytest.mark.parametrize("native", CASES)
def test_existing_and_proposed_hardware_cases_round_trip(native):
    candidate = parse("eos", native)
    assert candidate[ROOT]["eos-ptp"] == project(native)
    rendered = translate("eos", candidate)
    assert parse("eos", rendered) == candidate


def test_delay_mechanism_is_preserved_with_an_explicit_boundary_mode():
    data = project(CASES[2])
    assert data["interface"] == [{"name": "Ethernet3", "enabled": True, "delay-mechanism": "p2p"}]
    assert "ptp delay-mechanism p2p" in render("eos", data)


def test_domain_is_preserved_in_range():
    data = project("ptp mode boundary\nptp domain 37\ninterface Ethernet4\n ptp enable\n")
    assert data["domain"] == 37
    assert "ptp domain 37" in render("eos", data)


def test_profile_bound_candidate_cannot_translate_as_another_vendor():
    candidate = parse("eos", CASES[0])
    with pytest.raises(ConfigError):
        translate("iosxe", candidate)


@pytest.mark.parametrize(
    "native",
    [
        "ptp mode bogus\ninterface Ethernet1\n ptp enable\n",
        "ptp domain 256\nptp mode boundary\ninterface Ethernet1\n ptp enable\n",
        "ptp mode boundary\nptp mode gptp\ninterface Ethernet1\n ptp enable\n",
        "ptp mode boundary\ninterface Ethernet1\n ptp enable\n ptp enable\n",
        "ptp mode gptp\ninterface Ethernet1\n ptp enable\n ptp delay-mechanism p2p\n",
        "ptp mode boundary\ninterface Loopback0\n ptp enable\n",
        "ptp mode boundary\ninterface Ethernet1\n ptp enable\n ptp unknown-setting\n",
        "ptp mode boundary\ninterface Ethernet1\n ptp enable\ninterface Ethernet2\n ptp delay-mechanism e2e\n",
    ],
)
def test_invalid_or_incomplete_ptp_native_fails_closed(native):
    with pytest.raises(ConfigError):
        parse("eos", native)


@pytest.mark.parametrize(
    "data",
    [
        {
            "profile": "iosxe",
            "mode": "boundary",
            "interface": [{"name": "Ethernet1", "enabled": True}],
        },
        {
            "profile": "eos",
            "mode": "disabled",
            "interface": [{"name": "Ethernet1", "enabled": True}],
        },
        {"profile": "eos", "mode": "boundary", "interface": []},
        {
            "profile": "eos",
            "mode": "boundary",
            "interface": [{"name": "Loopback0", "enabled": True}],
        },
        {"profile": "eos", "mode": "boundary", "interface": [{"name": "Ethernet1", "enabled": 1}]},
        {
            "profile": "eos",
            "mode": "gptp",
            "interface": [{"name": "Ethernet1", "enabled": True, "delay-mechanism": "p2p"}],
        },
        {
            "profile": "eos",
            "mode": "boundary",
            "domain": True,
            "interface": [{"name": "Ethernet1", "enabled": True}],
        },
        {
            "profile": "eos",
            "mode": "boundary",
            "domain": 256,
            "interface": [{"name": "Ethernet1", "enabled": True}],
        },
        {
            "profile": "eos",
            "mode": "boundary",
            "interface": [
                {"name": "Ethernet1", "enabled": True},
                {"name": "Ethernet1", "enabled": True},
            ],
        },
    ],
)
def test_invalid_typed_ptp_data_is_rejected(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_non_eos_projection_does_not_consume_ptp_commands():
    projection = Projection("iosxe")
    for statement in inspect("iosxe", "ptp mode boundary\n").statements:
        assert projection.consume(statement) is False
    assert projection.data() is None


@pytest.mark.parametrize(
    "case",
    [row for row in HARDWARE if row["feature"] == "PTP and SyncE"],
    ids=lambda row: row["id"],
)
def test_ethernet_timing_profiles_do_not_imply_clock_lock(case):
    from opennv_rosetta import check_device

    cfg = case["native"]
    model = parse("eos", cfg)
    has_ptp = any(line.startswith("ptp mode ") for line in cfg.splitlines())
    has_synce = "sync-e" in cfg.splitlines()
    assert has_ptp or has_synce
    assert ("eos-ptp" in model[ROOT]) == has_ptp
    assert ("eos-synce" in model[ROOT]) == has_synce
    if has_ptp:
        assert ("one-step" in model[ROOT]["eos-ptp"]) == (" one-step" in cfg)
    if has_synce:
        sync = model[ROOT]["eos-synce"]
        assert f" network option {sync['network-option']}" in cfg.splitlines()
        assert len(sync["interface"]) == cfg.splitlines().count(" sync-e")
    assert parse("eos", translate("eos", model)) == model
    assert (
        "clock-hardware-profile-and-lock-review-required"
        in check_device("eos", cfg).candidate.issues
    )


@pytest.mark.parametrize("mode", ["gptp", "p2ptransparent", "e2etransparent"])
def test_one_step_other_modes_require_separate_evidence(mode):
    with pytest.raises(ConfigError):
        parse("eos", f"ptp mode {mode} one-step\ninterface Ethernet1\n ptp enable\n")
