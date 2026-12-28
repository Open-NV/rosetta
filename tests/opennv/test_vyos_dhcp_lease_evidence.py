"""Replay the archived DHCP exchange checks separately from live lab execution."""

import hashlib
import json
import shlex
from pathlib import Path

from opennv_rosetta import check_device, parse, translate

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "lab/vyos/dhcp-lease"
CAPTURES = ROOT / "fixtures/captures/vyos/dhcp-lease"
EXPECTED = {
    "offer": 1,
    "ack": 1,
    "address_in_pool": 1,
    "subnet_mask": 1,
    "router_option": 1,
    "dns_option": 1,
    "lease_option": 3600,
    "client_address": 1,
    "client_default_route": 1,
    "cleanup": 1,
}


def test_vyos_client_lease_capture():
    path = CAPTURES / "trial-1"
    report = json.loads((path / "trial.json").read_text())
    candidate = (path / "candidate.set").read_text()
    assert candidate == (LAB / "candidate.set").read_text()
    assert report["candidate_sha256"] == hashlib.sha256(candidate.encode("ascii")).hexdigest()
    assert report["probe_sha256"] == hashlib.sha256((LAB / "probe.py").read_bytes()).hexdigest()
    assert report["schema"] == "opennv-vyos-dhcp-dora/v1"
    assert report["iso"] == {
        "name": "vyos-2026.12.24-0014-rolling-generic-amd64.iso",
        "sha256": "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7",
        "signature_verified": True,
    }
    assert report["container"] == {"network": "none", "cpus": 1, "memory_gib": 3}
    assert report["guest"]["vcpus"] == 1
    assert report["status"] == "pass" and report["last_step"] == "complete"
    assert report["reason"] is None
    assert report["metrics"] == EXPECTED
    for key in (
        "dhcp_offer_and_ack_observed",
        "client_address_installed_from_ack",
        "router_option_installed_as_default_route",
        "dns_option_received",
    ):
        assert report[key] is True
    for key in (
        "dns_resolver_configured",
        "name_resolution_tested",
        "rpki_cache_connectivity_or_validation_asserted",
        "host_network_or_uplink_used",
        "physical_dhcp_behavior_asserted",
    ):
        assert report[key] is False
    readback = (path / "running-readback.set").read_text()
    assert len(readback.splitlines()) == len(candidate.splitlines()) == 15
    assert [shlex.split(line) for line in candidate.splitlines()] == [
        shlex.split(line) for line in readback.splitlines()
    ]
    model = parse("vyos", readback)
    assert model == parse("vyos", candidate) == parse("vyos", translate("vyos", model))
    result = check_device("vyos", candidate, readback=readback)
    assert result.comparison in {"equivalent-model", "identical"}
    assert {r.code for r in result.candidate.unresolved} == {"bridge-member-interface"}
    assert not result.passed_offline_checks
