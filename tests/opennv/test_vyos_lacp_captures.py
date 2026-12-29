"""Pin the independent VyOS lab observations, including the failed attempt."""

import json
from datetime import datetime, timedelta
from hashlib import sha256
from pathlib import Path

from lab.vyos.lacp import bundle, report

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
    assert saved["schema"] == f"opennv-vyos-lacp-8023ad-single-guest/v{max(1, number - 1)}"
    expected = report.decode(
        f"start {probe}\nlogin\nshell\nverified\nstarted\nreadback 1,1,1,1,1,1,1,1\n" + last,
        probe,
        code,
        paired=paired,
        actors=number >= 4,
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


def test_simulated_carrier_observations():
    digest = sha256(bundle.archive()).hexdigest()
    assert digest == "92d38aac87ec57f80e601396670487e28678733514ccca681a046dc910e89a64"
    events = (
        "both 3 3\ncarrier loss0\nloss0 3 3 15 15 15 15\ncarrier restored0\nrestored0 3 3\n"
        "carrier loss1\nloss1 3 3 15 15 15 15\ncarrier restored1\nrestored1 3 3\npass\n"
    )
    saved = trial(4, digest, events, 0)
    # lab/vyos/macsec/run.exp at e91c92c, before the PREF64 phase was added.
    assert (
        saved["topology_script_sha256"]
        == "306e521e19fc4b2d465a942a60742669d02a3f0b00c11a5b9da560b4100b6b48"
    )
    assert saved["carrier_script_sha256"] == sha256((LAB / "carrier.tcl").read_bytes()).hexdigest()
    assert saved["virtio_advertised_mbps"] == 1000 and saved["virtio_advertised_duplex"] == "full"
    assert saved["confirmed_carrier_events"] == ["loss0", "restored0", "loss1", "restored1"]
    assert [r["selected_local_members"] for r in saved["observations"]] == [
        [0, 1],
        [1],
        [0, 1],
        [0],
        [0, 1],
    ]
    assert sum(saved["metrics"].values()) == 30
    assert saved["status"] == "pass" and saved["reason"] is None
    assert "diagnostic" not in saved


def test_carrier_build_preserves_the_recorded_lab_and_shared_recipe():
    recipe = (LAB / "Dockerfile").read_bytes()
    assert (
        sha256(recipe).hexdigest()
        == "bf9687a4ae4f2443286364e3f728b10f89972603337dbdd806430d1d1a317c16"
    )
    step = b"COPY lacp/carrier.tcl /lab/lacp/carrier.tcl\n"
    assert recipe.count(step) == 1
    assert recipe.replace(step, b"") == (LAB.parent / "Dockerfile").read_bytes()
