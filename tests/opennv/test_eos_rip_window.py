"""Reject partial evidence and keep conflicting policy results visible."""

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from lab.eos.campaign.validate_report import validate_report
from lab.eos.rip import window

BASE = Path(__file__).parents[2] / "fixtures/captures/eos/rip-filters"


def test_stopped_trials_keep_scope_distinct_from_the_failure():
    data = json.loads((BASE / "stopped-attempts.json").read_text())
    assert data["mask_order"] == ["203.0.113.0/25", "203.0.113.128/25", "203.0.113.0/24"]
    groups = (("b", 1, None), ("b", 2, "100"), ("c", 1, "110"))
    for row, (mode, attempt, mask) in zip(data["attempts"], groups, strict=True):
        config = BASE / f"partner-{mode}-attempt-{attempt}.json"
        assert row == {
            "config": config.name,
            "sha256": hashlib.sha256(config.read_bytes()).hexdigest(),
            "expected_import": "203.0.113.128/25",
            "failure": "unapproved-partner-prefix-in-route-table",
            "presence_mask": mask,
            "exchange_completed": False,
        }
        assert all(item[1] == "passed" for item in validate_report(config))
        report = json.loads(config.read_text())
        assert report["case_set_id"] == f"eos-rip-partner-{mode}-v1"
        filters = [
            line for c in report["cases"] for line in c["readback"] if "distribute-list" in line
        ]
        assert len(filters) == (4 if mode == "b" else 2)
        assert sum("Ethernet1" in line for line in filters) == 2


@pytest.mark.parametrize(
    "lines",
    [
        ["EVENT completed"],
        ["LIVE 300 10", "EVENT completed"],
        ["LIVE 300 10", "LIVE 5299 10", "EVENT completed"],
        ["LIVE 300 10", "LIVE 6400 10", "LIVE 6200 01", "EVENT completed"],
        ["LIVE 0 10", "LIVE 10000 00", "EVENT completed"],
        ["LIVE 0 10", "LIVE 46000 11", "EVENT completed"],
        ["LIVE 0 10", "unexpected", "EVENT completed"],
    ],
)
def test_partial_or_ambiguous_peer_reports_fail(lines):
    reader = SimpleNamespace(line=lambda timeout: lines.pop(0))
    with pytest.raises(window.peer.CheckError):
        window.observed_exports(reader)


def test_live_update_records_report_the_mask_for_each_observed_response():
    lines = ["LIVE 0 11", "LIVE 8200 01", "LIVE 18000 10", "EVENT completed"]
    assert window.observed_exports(SimpleNamespace(line=lambda timeout: lines.pop(0))) == [
        [0, "11"],
        [8200, "01"],
        [18000, "10"],
    ]


@pytest.mark.parametrize("mask", ["00", "01", "10", "11"])
def test_sampling_accepts_only_the_two_pinned_rip_paths(mask):
    connected = {
        prefix: {"routeType": "connected", "vias": [{"interface": port}]}
        for prefix, port in (
            ("192.0.2.100/30", "Ethernet1"),
            ("198.51.100.1/32", "Loopback101"),
            ("198.51.100.2/32", "Loopback102"),
        )
    }
    peer = {"routeType": "RIP", "vias": [{"interface": "Ethernet1", "nexthopAddr": "192.0.2.102"}]}
    samples = {
        net: peer
        for bit, net in zip(mask, ("203.0.113.0/25", "203.0.113.128/25"), strict=True)
        if bit == "1"
    }
    table = {**connected, **samples}
    assert window.selected(table) == mask
    for bad in (
        {"203.0.113.0/24": peer},
        {"0.0.0.0/0": peer},
        {"203.0.113.0/25": {"routeType": "static", "vias": []}},
    ):
        with pytest.raises(window.peer.CheckError):
            window.selected({**table, **bad})


@pytest.mark.parametrize("mode", ["b", "c"])
def test_interface_scope_remains_flagged_despite_successful_readback(mode):
    from opennv_rosetta import check_device

    for label in ("a", mode):
        name = "partner-a" if label == "a" else f"partner-{label}-attempt-1"
        report = json.loads((BASE / f"{name}.json").read_text())
        native = "\n!\n".join("\n".join(row["readback"]) for row in report["cases"]) + "\n"
        result = check_device("eos", native)
        assert result.candidate.round_trip and not result.candidate.unresolved
        assert not result.passed_offline_checks
        assert "eos-rip-filter-precedence-and-match-review-required" in result.candidate.issues
        assert ("eos-rip-interface-filter-lab-mismatch" in result.candidate.issues) == (
            label != "a"
        )


@pytest.mark.parametrize("trial,observed", [("b", "10"), ("c", "11")])
def test_repeatable_directional_filter_mismatch(trial, observed, tmp_path):
    from lab.eos.rip.verify_filters import verify_window

    config = BASE / f"window-{trial}-config.json"
    path = BASE / f"window-{trial}-samples.json"
    record = verify_window(config, path, trial)
    assert record["before"] == record["after_withdrawal"] == "00"
    assert record["selected_after_each_pair"] == [observed] * 5
    assert [entry[1] for entry in record["live_exports_elapsed_ms_and_mask"]] == [observed] * 2
    assert record["expected_mask"] == "01"
    assert record["passed_policy_check"] is False
    for key, value in (
        ("passed_policy_check", True),
        ("worker_sha256", "0" * 64),
        ("after_withdrawal", observed),
        ("selected_after_each_pair", [observed] * 4),
        ("selected_after_each_pair", ["001"] * 5),
        ("live_exports_elapsed_ms_and_mask", [[0, "01"], [100, "10"]]),
        ("live_exports_elapsed_ms_and_mask", [[0, "10"], [6000, "00"]]),
        ("extra", "unverified"),
    ):
        fake = tmp_path / "invalid.json"
        fake.write_text(json.dumps({**record, key: value}))
        with pytest.raises(ValueError):
            verify_window(config, fake, trial)
