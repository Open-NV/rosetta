"""Offload campaign export is restricted to exact plan settings and driver flags."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[2] / "lab/vyos"
PLAN = LAB / "offload/candidate.set"
FEATURES = (
    "scatter-gather",
    "tcp-segmentation-offload",
    "generic-segmentation-offload",
    "generic-receive-offload",
)


def run_capture(tmp_path, before=None, after=None, flags=None, nft=None):
    scratch = tmp_path / "scratch"
    output = tmp_path / "out"
    scratch.mkdir(parents=True)
    (scratch / "offload.set").write_bytes(PLAN.read_bytes())
    default = [
        "set system host-name PRIVATE-HOST",
        "set interfaces ethernet eth0 hw-id 02:00:00:00:00:11",
    ]
    start = ["set interfaces ethernet eth0"] if before is None else before
    end = PLAN.read_text().splitlines() if after is None else after
    features = [name + ": on" for name in FEATURES] if flags is None else flags
    state = {
        "family": "ip",
        "table": "vyos_filter",
        "name": "VYOS_FLOWTABLE_LABFLOW",
        "prio": 0,
        "hook": "ingress",
        "dev": ["eth0"],
    }
    raw = "\n".join(
        [
            "ROSETTA_OFFLOAD_INITIAL_START",
            "show configuration commands",
            *default,
            *start,
            "ROSETTA_OFFLOAD_INITIAL_END",
            "NIC0BEGIN",
            "Features for eth0:",
            *(name + ": off [fixed]" for name in FEATURES),
            "NIC0END",
            "NFT0BEGIN",
            '{"nftables":[]}',
            "NFT0END",
            "Version: VyOS 2026.12.24-0014-rolling",
            "ROSETTA_OFFLOAD_READBACK_START",
            "show configuration commands",
            *default,
            *end,
            "ROSETTA_OFFLOAD_READBACK_END",
            "NIC1BEGIN",
            "Features for eth0:",
            *features,
            "NIC1END",
            "NFT1BEGIN",
            nft or json.dumps({"nftables": [{"flowtable": state}]}),
            "NFT1END",
            "",
        ]
    )
    transcript = scratch / "offload.raw.txt"
    transcript.write_text(raw)
    result = subprocess.run(
        [
            sys.executable,
            str(LAB / "sanitize-config-capture.py"),
            str(scratch),
            str(output),
            "offload",
        ],
        capture_output=True,
        timeout=10,
    )
    if result.returncode:
        assert not output.exists()
        return None
    assert not transcript.exists()
    assert (output / "running-readback.set").read_bytes() == PLAN.read_bytes()
    for f in output.iterdir():
        assert "PRIVATE-HOST" not in f.read_text() and "02:00:" not in f.read_text()
    return json.loads((output / "provenance.json").read_bytes())


def test_preflight_accepts_only_the_sealed_plan(tmp_path):
    args = [sys.executable, str(LAB / "offload/validate.py")]
    assert subprocess.run(args + [str(PLAN)], timeout=10).returncode == 0
    changed = tmp_path / "changed.set"
    changed.write_text(PLAN.read_text().replace("software", "hardware"))
    assert subprocess.run(args + [str(changed)], timeout=10).returncode != 0


def test_driver_and_ingress_are_separate_from_readback(tmp_path):
    p = run_capture(tmp_path)
    assert p["eth0_after"] == {
        k: {"enabled": True, "fixed": False} for k in ("tso", "sg", "gso", "gro")
    }
    assert p["eth0_before"]["tso"] == {"enabled": False, "fixed": True}
    assert p["flowtable_families_before"] == []
    assert p["flowtable_families_after"] == ["ip"]
    assert not p["hardware_acceleration_asserted"] and not p["forwarding_asserted"]


@pytest.mark.parametrize(
    "flags",
    [
        [],
        ["Features for eth1:"],
        ["scatter-gather: on", "scatter-gather: on"],
        ["scatter-gather: unexpected"],
    ],
)
def test_incomplete_driver_output_remains_unknown(tmp_path, flags):
    assert run_capture(tmp_path, flags=flags) is None


@pytest.mark.parametrize(
    "field,value",
    [
        ("family", "inet"),
        ("name", "LABFLOW"),
        ("table", "other"),
        ("dev", ["eth1"]),
        ("hook", "output"),
        ("prio", True),
        ("prio", 1),
    ],
)
def test_wrong_kernel_identity_refuses_export(tmp_path, field, value):
    state = {
        "family": "ip",
        "table": "vyos_filter",
        "name": "VYOS_FLOWTABLE_LABFLOW",
        "prio": 0,
        "hook": "ingress",
        "dev": ["eth0"],
    }
    state[field] = value
    assert run_capture(tmp_path, nft=json.dumps({"nftables": [{"flowtable": state}]})) is None


def test_duplicate_json_is_ambiguous(tmp_path):
    assert run_capture(tmp_path, nft='{"nftables":[],"nftables":[]}') is None


def test_reject_overlap_extra_missing_and_duplicate(tmp_path):
    good = PLAN.read_text().splitlines()
    assert run_capture(tmp_path / "overlap", before=good[:1]) is None
    for i, lines in enumerate(
        [
            good[:-1],
            good + good[:1],
            good + ["set interfaces ethernet eth0 offload rx"],
            good + ["set firewall flowtable OTHER interface eth0"],
        ]
    ):
        assert run_capture(tmp_path / str(i), after=lines) is None


def test_first_signed_offload_trial_proves_settings_only():
    from hashlib import sha256

    from opennv_rosetta import parse, translate

    folder = LAB.parents[1] / "fixtures/captures/vyos/offload"
    trial = json.loads((folder / "trial-1.json").read_text())
    proof = json.loads((folder / "provenance.json").read_text())
    assert proof["guest_version"] == "VyOS 2026.12.24-0014-rolling"
    assert proof["minisign_verified"] and proof["commit_readback_confirmed"]
    assert proof["readback_statement_count"] == 7
    assert proof["container_limits"] == {"memory_gib": 3, "cpus": 1, "network": "none"}
    assert proof["iso_sha256"] == "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
    assert proof["capture_time_utc"] == trial["capture_time_utc"]
    assert (
        proof["candidate_sha256"]
        == trial["input_sha256"]["lab/vyos/offload/candidate.set"]
        == sha256(PLAN.read_bytes()).hexdigest()
    )
    assert set(trial["output_sha256"]) == {"provenance.json", "running-readback.set"}
    for name, digest in trial["output_sha256"].items():
        assert sha256((folder / name).read_bytes()).hexdigest() == digest
    assert all(
        proof[k] is False
        for k in (
            "hardware_acceleration_asserted",
            "test_traffic_generated",
            "flow_enrollment_asserted",
            "forwarding_asserted",
        )
    )
    assert proof["eth0_before"] is None and proof["eth0_after"] is None
    assert proof["flowtable_families_before"] == [] and proof["flowtable_families_after"] is None
    model = parse("vyos", PLAN.read_text())
    assert (
        model
        == parse("vyos", (folder / "running-readback.set").read_text())
        == parse("vyos", translate("vyos", model))
    )


def test_requested_driver_state_is_distinct_from_effective_state(tmp_path):
    flags = [name + ": off" for name in FEATURES]
    flags[2] += " [requested on]"
    flags[3] = "generic-receive-offload: on [requested off]"
    rows = [
        {
            "flowtable": {
                "family": family,
                "table": "vyos_filter",
                "name": "VYOS_FLOWTABLE_LABFLOW",
                "dev": "eth0",
                "hook": "ingress",
                "prio": 0,
            }
        }
        for family in ("ip6", "ip")
    ]
    p = run_capture(tmp_path, flags=flags, nft=json.dumps({"nftables": rows}))
    assert p["flowtable_families_after"] == ["ip", "ip6"]
    assert p["eth0_after"]["gso"] == {"enabled": False, "fixed": False, "requested": True}
    assert p["eth0_after"]["gro"] == {"enabled": True, "fixed": False, "requested": False}
    assert p["requested_flags_inactive_after"] == ["gso", "sg", "tso"]
    assert run_capture(tmp_path / "duplicate", nft=json.dumps({"nftables": rows + rows})) is None


def test_repeat_records_inactive_virtual_flags_even_with_matching_readback():
    from datetime import datetime
    from hashlib import sha256

    from opennv_rosetta import parse, translate

    folder = LAB.parents[1] / "fixtures/captures/vyos/offload/repeat"
    trial = json.loads((folder / "trial-2.json").read_text())
    proof = json.loads((folder / "provenance.json").read_text())
    prior = json.loads((folder.parent / "trial-1.json").read_text())
    first = json.loads((folder.parent / "provenance.json").read_text())
    assert proof["capture_time_utc"] == trial["capture_time_utc"]
    assert (
        datetime.fromisoformat(first["capture_time_utc"])
        < datetime.fromisoformat(trial["started_utc"])
        <= datetime.fromisoformat(proof["capture_time_utc"])
        <= datetime.fromisoformat(trial["guest_stopped_by_utc"])
    )
    assert trial["reprocessed_same_private_transcript"] is True
    assert len(trial["input_sha256"]) == 8
    assert {
        key
        for key in trial["input_sha256"]
        if trial["input_sha256"][key] != prior["input_sha256"][key]
    } == {"lab/vyos/sanitize-config-capture.py"}
    assert (
        trial["sanitizer_revision_sha256"]
        != trial["input_sha256"]["lab/vyos/sanitize-config-capture.py"]
    )
    for field in (
        "container_limits",
        "guest_resources",
        "guest_version",
        "candidate_sha256",
        "iso_sha256",
        "minisign_verified",
        "commit_readback_confirmed",
        "readback_statement_count",
        "raw_transcript_removed_after_sanitization",
        "hardware_acceleration_asserted",
        "test_traffic_generated",
        "flow_enrollment_asserted",
        "forwarding_asserted",
    ):
        assert proof[field] == first[field]
    assert set(trial["output_sha256"]) == {"running-readback.set", "provenance.json"}
    for name, digest in trial["output_sha256"].items():
        assert sha256((folder / name).read_bytes()).hexdigest() == digest
    assert proof["flowtable_families_before"] == []
    assert proof["flowtable_families_after"] == ["ip", "ip6"]
    assert proof["requested_flags_inactive_after"] == ["gso", "sg", "tso"]
    before = {k: {"enabled": False, "fixed": False} for k in ["gso", "gro", "sg", "tso"]}
    before["gso"]["requested"] = True
    assert proof["eth0_before"] == before
    assert proof["eth0_after"] == {**before, "gro": {"enabled": True, "fixed": False}}
    observed = parse("vyos", (folder / "running-readback.set").read_text())
    assert observed == parse("vyos", PLAN.read_text()) == parse("vyos", translate("vyos", observed))
