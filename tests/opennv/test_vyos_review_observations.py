"""Replay independent VyOS boots without networking, QEMU, Docker or credentials."""

from __future__ import annotations

import csv
import hashlib
import json
import shlex
from datetime import datetime
from pathlib import Path

import pytest

from lab.vyos.commit_review.sanitize import INPUTS, PLANS, inputs
from opennv_rosetta import parse, translate, vyos_monitor_traffic
from opennv_rosetta.device_check import check_device

ROOT = Path(__file__).resolve().parents[2]
TRIALS = ROOT / "fixtures/captures/vyos/commit-review"
PREVIOUS = {"selected": ["set system config-management commit-revisions '100'"], "unknown": 0}
MISSING = ("set", "firewall", "ipv4", "input", "filter", "rule", "10", "action", "drop")


def load(n, name="observations"):
    return json.loads((TRIALS / f"trial-{n}" / (name + ".json")).read_bytes())


def tokens(rows):
    items = [tuple(shlex.split(line)) for line in rows]
    assert len(items) == len(set(items))
    return set(items)


def check_snap(row, expected):
    assert set(row) == {"selected", "unknown"}
    assert row["unknown"] == 0
    assert tokens(row["selected"]) == expected


def check_trial(n, observations):
    name = "access_review" if n == 3 else "commit_review"
    assert observations["plan"] == name
    assert observations["candidate_sha256"] == INPUTS[name]
    assert observations["baseline"] == PREVIOUS
    assert list(observations["phases"]) == list(PLANS[name])
    candidate = inputs(name)
    expected = tokens(PREVIOUS["selected"])
    for stage, indices in PLANS[name].items():
        result = observations["phases"][stage]
        assert set(result) == {"set", "commit", "immediate", "repeat"}
        assert result["set"] == ["prompt"] * len(indices)
        assert result["commit"] == (
            {"discard": "discarded", "openvpn": "diagnostic", "wireguard": "diagnostic"}.get(
                stage, "prompt"
            )
        )
        if result["commit"] == "prompt":
            if stage in ("revisions", "history"):
                expected.clear()
            expected.update(tokens([candidate[idx] for idx in indices]))
        for read in ("immediate", "repeat"):
            current = expected.copy()
            if n == 1 and MISSING in current and not (stage == "ipv4" and read == "immediate"):
                current.remove(MISSING)
            check_snap(result[read], current)
        if not (n == 1 and stage == "ipv4"):
            assert result["immediate"] == result["repeat"]
    assert observations["monitor"] == ("incomplete" if n == 1 else "listening-zero")


@pytest.mark.parametrize("n", [1, 2, 3])
def test_configuration_result_and_monitor_have_separate_evidence(n):
    report = load(n)
    check_trial(n, report)
    meta = load(n, "provenance")
    assert meta["trial"] == n and meta["plan"] == report["plan"]
    assert meta["signature_verified"] and meta["removed"]
    assert meta["exit_status"] == (1 if n == 1 else 0)
    for key in ("monitor_finished", "guest_poweroff_observed", "version_checked_in_console"):
        assert meta[key] is (n > 1)
    assert meta["container"] == {
        "network": "none",
        "cpu_limit": 1,
        "memory_limit_bytes": 3221225472,
        "mounts": 4 if n == 1 else 5,
        "read_only_root": True,
    }
    assert meta["qemu"] == {
        "cpu_count": 1,
        "memory_mib": 2048,
        "network": "isolated Ethernet hub with no peer",
    }
    digest = hashlib.sha256((TRIALS / f"trial-{n}/observations.json").read_bytes()).hexdigest()
    assert meta["artifact_sha256"] == {"observations.json": digest}
    assert len(meta["runner_sha256"]) == 6
    assert (
        meta["runner_sha256"][f"lab/vyos/{report['plan']}/candidate.set"] == INPUTS[report["plan"]]
    )
    with (ROOT / "inventory/virtual-evidence.psv").open() as stream:
        entries = [
            r
            for r in csv.DictReader(stream, delimiter="|")
            if r["source"] == f"../fixtures/captures/vyos/commit-review/trial-{n}/provenance.json"
        ]
    assert entries and all(r["platform"] == "vyos" for r in entries)
    assert all(
        r["evidence"] not in ("local-readback", "local-software-forwarding", "local-control-plane")
        for r in entries
        if r["feature"] == "Packet capture"
    )
    if n == 1:
        assert all(r["evidence"] in ("local-incomplete", "local-mismatch") for r in entries)
        return
    monitor_id = "foreground-doc-peer-" + ("a" if n == 2 else "b")
    cases = json.loads((ROOT / "fixtures/supplements/vyos-monitor-traffic.json").read_text())[
        "cases"
    ]
    sample = next(row for row in cases if row["id"] == monitor_id)
    assert vyos_monitor_traffic.parse(sample["native"]) == sample["expected"]
    assert sample["expected"][vyos_monitor_traffic.ROOT]["foreground"] is True


def test_serial_boot_timing_and_image_pins():
    rows = [load(n, "provenance") for n in (1, 2, 3)]
    stamps = [
        datetime.fromisoformat(row[key].replace("Z", "+00:00"))
        for row in rows
        for key in ("started_utc", "finished_utc")
    ]
    assert stamps == sorted(set(stamps))
    for key in ("image", "iso_sha256", "docker_image_id"):
        assert len({row[key] for row in rows}) == 1
    assert rows[0]["runner_revision"] != rows[1]["runner_revision"]
    assert rows[1]["runner_revision"] == rows[2]["runner_revision"]


def test_complete_dual_stack_configuration_equals_candidate_and_retains_review():
    expected = parse("vyos", "\n".join(inputs("commit_review")) + "\n")
    for read in ("immediate", "repeat"):
        selected = load(2)["phases"]["snmp"][read]["selected"]
        observed = "\n".join(selected) + "\n"
        assert parse("vyos", observed) == expected
        assert parse("vyos", translate("vyos", expected)) == expected
        assert set(check_device("vyos", observed).candidate.issues) == {
            "vyos-firewall-input-policy-review-required",
            "vyos-srv6-static-route-sid-reachability-review-required",
        }


@pytest.mark.parametrize(
    "change", ["omit", "duplicate", "preexisting", "monitor", "diagnostic", "unknown"]
)
def test_corruption_or_scope_change_cannot_hide_behind_prompt(change):
    report = load(2)
    target = report["phases"]["snmp"]["repeat"]
    if change == "omit":
        target["selected"].pop()
    elif change == "duplicate":
        target["selected"].append(target["selected"][0])
    elif change == "preexisting":
        report["baseline"]["selected"].extend(target["selected"])
    elif change == "monitor":
        report["monitor"] = "incomplete"
    elif change == "diagnostic":
        report["phases"]["ipv4"]["commit"] = "diagnostic"
    else:
        target["unknown"] = 1
    with pytest.raises(AssertionError):
        check_trial(2, report)
