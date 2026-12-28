"""Check the stored VyOS discovery phase capture and its typed scope."""

from __future__ import annotations

import json
import shlex
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, check_device, parse, translate
from opennv_rosetta.vyos_paths import require_valid

FIXTURE = Path(__file__).parents[2] / "fixtures/captures/vyos/discovery"
CANDIDATE = (FIXTURE / "candidate.set").read_text(encoding="utf-8")
READBACK = (FIXTURE / "running-readback.set").read_text(encoding="utf-8")


def test_discovery_capture_records_bounded_guest_and_non_claims():
    info = json.loads((FIXTURE / "provenance.json").read_text(encoding="utf-8"))
    digest = (FIXTURE / "vyos-iso.sha256").read_text(encoding="utf-8").split()[0]

    assert info["phase"] == "discovery"
    assert info["guest_type"] == "VyOS rolling live ISO under qemu-system-x86_64 TCG"
    assert info["guest_version"] == "VyOS 2026.12.24-0014-rolling"
    assert info["minisign_verified"] and info["commit_readback_confirmed"]
    assert info["iso_sha256"] == digest
    assert info["guest_resources"] == {"vcpus": 1, "memory_mib": 2048}
    assert info["container_limits"] == {"cpus": 1, "memory_gib": 3, "network": "none"}
    assert info["qemu_network"] == "internal hub only; no host uplink"
    assert (
        info["persistence"]
        == "Live ISO only; configuration was not installed or saved across reboot"
    )
    assert info["readback_command"] == "show configuration commands"
    assert info["readback_statement_count"] == 11
    assert info["raw_transcript_removed_after_sanitization"]
    assert info["cdp_exchange_asserted"] is False
    assert info["pvlan_isolation_asserted"] is False
    assert info["pim_adjacency_asserted"] is False


def test_discovery_candidate_and_running_readback_are_typed_and_equivalent():
    assert len(require_valid(CANDIDATE).commands) == 11
    assert len(require_valid(READBACK).commands) == 11
    assert all(line.startswith("set ") and line.isprintable() for line in CANDIDATE.splitlines())
    assert not any(
        token in CANDIDATE.lower() for token in ("password", "secret", "key ", "delete ", "run ")
    )
    assert list(map(shlex.split, CANDIDATE.splitlines())) == list(
        map(shlex.split, READBACK.splitlines())
    )

    result = check_device("vyos", CANDIDATE, readback=READBACK)
    assert result.passed_offline_checks and result.comparison == "equivalent-model"
    model = parse("vyos", READBACK)
    assert model == parse("vyos", translate("vyos", model))

    device = model[ROOT]
    assert device["system"]["config"]["lldp-interface"] == ["eth0"]
    assert device["system"]["config"]["vyos-lldp-cdp"] is True
    interfaces = {entry["name"]: entry["config"] for entry in device["interfaces"]["interface"]}
    assert interfaces["eth0"]["address"] == ["192.0.2.1/24", "2001:db8:19::1/64"]
    assert interfaces["eth0"]["vyos-proxy-arp-pvlan"] is True
    assert interfaces["eth0.120"]["dot1q"] == {"outer-id": 120}
    assert interfaces["eth0.120"]["address"] == ["198.51.100.1/24"]
    assert interfaces["eth0.120"]["vyos-proxy-arp-pvlan"] is True
    multicast = device["multicast"]["multicast-instance"][0]
    assert multicast["family"] == "ipv6" and multicast["vrf"] == "default"
    assert multicast["multicast-link"] == [
        {
            "interface": "eth0",
            "dr-priority": 200,
            "hello-interval": 45,
            "no-unicast-bsm": True,
        }
    ]
    assert multicast["join-prune-interval"] == 80


@pytest.mark.parametrize(
    "before,after",
    [
        ("'192.0.2.1/24'", "'192.0.2.2/24'"),
        ("'198.51.100.1/24'", "'198.51.100.2/24'"),
        ("dr-priority '200'", "dr-priority '201'"),
        ("hello '45'", "hello '46'"),
        ("set service lldp interface eth0", "set service lldp interface eth1"),
    ],
)
def test_discovery_readback_drift_is_rejected(before: str, after: str):
    assert READBACK.count(before) == 1
    changed = check_device("vyos", CANDIDATE, readback=READBACK.replace(before, after))
    assert not changed.passed_offline_checks
    assert changed.comparison == "different"
