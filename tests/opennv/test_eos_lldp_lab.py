"""Offline checks for the compact cEOS LLDP trial."""

from __future__ import annotations

import struct

import pytest

from lab.eos.campaign.run import CampaignError
from lab.eos.lldp import frames, run


def lldp_frame(value: int) -> bytes:
    return (
        bytes.fromhex("0180c200000e00000000000188cc")
        + struct.pack("!H", (1 << 9) | 7)
        + bytes.fromhex("04000000000101")
        + struct.pack("!H", (2 << 9) | 2)
        + b"\x00\x01"
        + struct.pack("!H", (3 << 9) | 2)
        + value.to_bytes(2, "big")
        + b"\x00\x00"
    )


def test_frame_decoder_only_returns_ttl_from_valid_lldp_multicast():
    assert frames.ttl(lldp_frame(37)) == 37
    assert frames.ttl(b"\x00" * 60) is None
    assert frames.ttl(lldp_frame(37)[:-3]) is None


def test_config_projection_is_fixed_and_interface_scoped():
    raw = """lldp run
lldp timer 5
lldp hold-time 37
lldp timer reinitialization 3
hostname unrecorded-device
interface Ethernet2
   no lldp transmit
interface Ethernet1
   no lldp transmit
   description PRIVATE
   no lldp receive
"""
    assert run.project_config(raw) == [
        "lldp run",
        "lldp timer 5",
        "lldp hold-time 37",
        "lldp timer reinitialization 3",
        "interface Ethernet1",
        "no lldp transmit",
        "no lldp receive",
    ]


@pytest.mark.parametrize(
    "tx_off,rx_off",
    [(False, False), (True, False), (False, True), (True, True)],
)
def test_selected_readback_checks_requested_direction(tx_off, rx_off):
    config = list(run.GLOBAL) + [run.INTERFACE]
    if tx_off:
        config.append(run.NEG_TX)
    if rx_off:
        config.append(run.NEG_RX)
    assert run.state_matches(config, tx_off=tx_off, rx_off=rx_off) is True
    assert run.state_matches(config, tx_off=not tx_off, rx_off=rx_off) is False


@pytest.mark.parametrize("value", [{"frames": 2, "ttls": [37]}, {"frames": 0, "ttls": []}])
def test_valid_window_counts(value):
    assert run.validate_window(value) == value


@pytest.mark.parametrize(
    "value",
    [
        {"frames": True, "ttls": [37]},
        {"frames": 101, "ttls": [37]},
        {"frames": 1, "ttls": [37, "bad"]},
        {"frames": 1, "ttls": [37], "raw": "device output"},
    ],
)
def test_window_validation_rejects_bad_or_unbounded_observations(value):
    with pytest.raises(CampaignError):
        run.validate_window(value)
