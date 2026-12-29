"""Pin the independent VyOS lab observations, including the failed attempt."""

import json
from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path

from lab.vyos.lacp import report

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "lab/vyos/lacp"
CAPTURE = ROOT / "fixtures/captures/vyos/lacp"
PROBE = "58d6d361dfd61039dd695fcbd60fd34b2daaa44f72fb60475d30a500f547780f"
SCRIPT = "fd1354fab3cc72a4394438cc936f0e65dc20ba33f3c4ad4ab2e6bf4e2fb75eac"
CANDIDATE = "55e8ce840e19b55d3f1f4c312e3163ab76ca5177acc048d21eecd431bc315347"
ISO = "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"


def trial(number, probe, last, code):
    saved = json.loads((CAPTURE / f"trial-{number}.json").read_text())
    paired = number >= 3
    assert saved["schema"] == f"opennv-vyos-lacp-8023ad-single-guest/v{2 if paired else 1}"
    expected = report.decode(
        f"start {probe}\nlogin\nshell\nverified\nstarted\nreadback 1,1,1,1,1,1,1,1\n" + last,
        probe,
        code,
        paired=paired,
    )
    assert {k: saved[k] for k in expected} == expected
    assert saved["candidate_sha256"] == CANDIDATE
    assert sha256((LAB / "candidate.set").read_bytes()).hexdigest() == CANDIDATE
    assert saved["iso_sha256"] == ISO
    assert saved["iso"] == "vyos-2026.12.24-0014-rolling-generic-amd64.iso"
    assert saved["container"] == {"network": "none", "cpus": 1, "memory_gib": 3}
    assert saved["guest"] == {"vcpus": 1, "memory_mib": 2048, "emulation": "qemu-system-x86_64 TCG"}
    assert saved["physical_interfaces_or_identifiers_exported"] is False
    assert saved["physical_failover_asserted"] is False
    assert saved["pings_per_direction"] == 3
    assert datetime.fromisoformat(saved["observed_utc"]).utcoffset() == timedelta(0)
    return saved


def test_default_link_settings_readback_only():
    first = trial(1, PROBE, "fail negotiation\n", 1)
    assert first["last_step"] == "readback" and first["observations"] == []
    assert first["metrics"] == {}
    assert "virtio_advertised_mbps" not in first
    assert "both_endpoints_synchronized_collecting_distributing" not in first


def test_first_two_member_sample_does_not_imply_failover():
    second = trial(2, PROBE, "both 3 3\nfail negotiation\n", 1)
    assert second["topology_script_sha256"] == SCRIPT
    assert second["virtio_advertised_mbps"] == 1000
    assert second["virtio_advertised_duplex"] == "full"
    assert second["last_step"] == "both"
    assert second["metrics"] == {"both_local_to_peer": 3, "both_peer_to_local": 3}
    assert "both_endpoints_synchronized_collecting_distributing" not in second


def test_incomplete_first_carrier_trial():
    digest = "3b576559975bf7a6afa3f0d25be784a632e75215579ec13f3f7cdfa273e8370c"
    events = "both 3 3\ncarrier loss0\ndiag 133 1 2 1 2\nfail negotiation\n"
    saved = trial(3, digest, events, 1)
    assert saved["confirmed_carrier_events"] == ["loss0"]
    assert saved["last_step"] == "both"
    assert saved["diagnostic"] == {
        "projection_line": 133,
        "local_count": 1,
        "local_up_mask": 2,
        "peer_count": 1,
        "peer_up_mask": 2,
    }
    assert "loss0_local_to_peer" not in saved["metrics"]
