"""Verify the two-way traffic observations, including known withdrawal failures."""

import hashlib
import json
import sys
from pathlib import Path

import pytest

from lab.sonic.split.eigrp import withdraw
from lab.sonic.split.eigrp import withdraw_review as review
from opennv_rosetta import ConfigError
from opennv_rosetta.cli import main

ROOT = Path(__file__).resolve().parents[2] / "fixtures/captures/sonic/split/eigrp-withdrawal"
PINS = {
    "limit": "41fa4199aebc3183de5eb0ce48057c664624b93174c21492e56401946acb9c1b",
    "reverse": "405ccc5d9deab2d9df1a8b49bafdaa98184d110e12ad4a7830c639002d96862e",
    "late": "05918c484a3f5e9960f8cc7b4c169ad1ccab0726d4ab3f3c90ad6c92dfa9facf",
    "variance": "a1e8c96a486d257406bf0646242760220ad3555579e5d565d49ed72b63db9836",
    "delay": "6e5b8819a7cda96db0253438bfcf320a8c60cce71db5511067778da9a3396792",
    "before": "58ab88de1c3d814d5e37f2758a1e99c2ea11b0313b92e95fc90f888179e9722e",
    "after": "831eb9d43cfb25539d9b3868f652b8d1a38f2e02b2fdf35902aef4cde488172b",
    "earlier": "48db5609881fe9f71bf9083b5bf93374047db5a1c8cccc279fdd6e8a8822d30f",
    "direct": "003f4ee1289496a5956e78b914acfd5db0fb36973f47840b5eb3aea2561d8890",
}


def capture(name):
    data = (ROOT / (name + ".json")).read_bytes()
    assert hashlib.sha256(data).hexdigest() == PINS[name]
    return json.loads(data)


def test_simultaneous_guests_have_distinct_owners_and_known_programs():
    reports = []
    names = set()
    for name in review.PLANS:
        report = capture(name)
        reports.append(report)
        assert name == report["variant"] == withdraw.arguments(name)[-1]
        names.add(withdraw.frr_lab.container_name(withdraw.OWNER + name))
    assert len(names) == len(review.PLANS) and withdraw.frr_lab.NAME not in names
    assert max(r["started_utc"] for r in reports) < min(r["finished_utc"] for r in reports)


@pytest.mark.parametrize(
    "variants,jobs",
    [
        ([], 1),
        (["limit", "limit"], 2),
        (["bad"], 1),
        (["late"], 0),
        (["late"], 8),
        (["late"], True),
    ],
)
def test_batches_reject_unknown_repeated_or_out_of_range_requests(variants, jobs):
    with pytest.raises(ValueError):
        withdraw.batch(variants, jobs)


def test_earlier_trials_distinguish_incomplete_from_matching():
    first, second = capture("earlier")
    for name in ("before", "after", "delay"):
        assert first[name]["phase"] == "restored"
        assert first[name]["error"] and "settled" not in first[name]["stages"]
        assert second[name]["phase"] == "complete"
        for result in second[name]["restore"].values():
            assert result == {"diagnostic": True, "exit": 0}
    for run in (first, second):
        for side in ("red", "blue"):
            stages = run["limit"]["stages"]
            assert stages["first"][side]["issues"] == ["maximum-paths-exceeded"]
            assert stages["settled"][side] == {"Ethernet0": 24, "Ethernet4": 0, "issues": []}
            assert run["variance"]["stages"]["settled"][side]["Ethernet4"] == 13
    assert "frr-direct-next-hop" in second["after"]["stages"]["settled"]["red"]["issues"]


def test_on_link_path_stays_visible_and_requires_corroboration():
    row = capture("direct")
    assert review.sample("after", "settled", "red", row) == [
        "unexpected-neighbor",
        "frr-direct-next-hop",
        "path-without-neighbor",
        "unexpected-installed-path",
        "traffic-on-removed-path",
    ]
    row["rib"] = {}
    with pytest.raises(ConfigError):
        review.sample("after", "settled", "red", row)


@pytest.mark.parametrize("variant", review.PLANS)
def test_each_change_preserves_its_control_and_reports_the_recorded_failures(variant):
    data = capture(variant)
    problems = review.issues(data)
    assert problems
    assert not any(p.startswith(("baseline/", "both/", "continuity/")) for p in problems)
    for side in ("red", "blue"):
        assert data["continuity"][side]["sent"] == data["continuity"][side]["received"]
        if variant in {"limit", "reverse"}:
            assert f"first/{side}/maximum-paths-exceeded" in problems
            assert len(problems) == 2
            retained = "Ethernet4" if variant == "reverse" else "Ethernet0"
            for phase in ("second", "restored", "settled"):
                assert data["observations"][phase][side]["received"][retained] == list(range(1, 25))
        elif variant == "late":
            assert f"second/{side}/maximum-paths-exceeded" in problems
        if variant in {"before", "after", "delay"}:
            assert f"restored/{side}/command-diagnostic" in problems
            finding = (
                "unexpected-neighbor"
                if side == "red" or variant == "after"
                else "path-without-neighbor"
            )
            assert f"settled/{side}/{finding}" in problems
        if variant in {"before", "after"}:
            assert f"second/{side}/frr-inactive-installed-path" in problems
            assert f"second/{side}/frr-unexpected-path" in problems
        if variant == "delay":
            assert f"second/{side}/frr-invalid-next-hop" in problems
        if variant in {"late", "variance", "before", "after", "delay"}:
            assert f"settled/{side}/traffic-on-removed-path" in problems


def test_review_catches_lost_and_repeated_packets_and_short_observations():
    data = capture("limit")
    counts = data["continuity"]["red"]
    counts["received"] -= 1
    packet_ids = data["observations"]["baseline"]["blue"]["received"]["Ethernet0"]
    packet_ids.pop()
    problems = review.issues(data)
    assert "continuity/red/echo-loss" in problems and "baseline/blue/probe-loss" in problems
    packet_ids.append(packet_ids[0])
    with pytest.raises(ValueError):
        review.issues(data)
    data = capture("limit")
    data["observations"]["settled"]["red"]["elapsed_ms"] = 119999
    with pytest.raises(ValueError):
        review.issues(data)


def test_cli_reports_two_installed_paths_despite_configured_limit(monkeypatch, capsys, tmp_path):
    row = capture("limit")["observations"]["first"]["red"]
    config, _, peers = review.expected("limit", "first", "red")
    files = {}
    for name, value in {
        "intended": config,
        "running": row["config"],
        "neighbors": row["neighbors"],
        "routes": json.dumps(row["kernel"]),
        "frr-route": json.dumps(row["rib"]),
    }.items():
        files[name] = str(tmp_path / name)
        Path(files[name]).write_text(value)
    args = ["rosetta", "check-sonic-frr-eigrp", files["intended"], "--prefix", "192.0.2.2/32"]
    for name in ("running", "neighbors", "routes", "frr-route"):
        args.extend(["--" + name, files[name]])
    for peer in peers:
        args.extend(["--expect-neighbor", peer])
    monkeypatch.setattr(sys, "argv", args)
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 1
    output = capsys.readouterr().out
    report = json.loads(output)
    assert report["issues"] == ["maximum-paths-exceeded"]
    assert report["installed_paths"] == report["frr_installed_paths"] == 2
    assert report["deployment_blocked"] and not report["matched"]
    assert "Ethernet" not in output and "203.0.113." not in output


def test_review_summarizes_earlier_problems_even_with_clean_final_paths(capsys):
    report = capture("limit")
    assert review.summarize({"limit": report}, sys.stdout) == 1
    output = capsys.readouterr().out
    assert "maximum-paths-exceeded" in output and "0, 0" in output
    assert "203.0.113." not in output
    report["phase"] = "setup"
    assert review.summarize({"limit": report}, sys.stdout) == 2
    assert "incomplete" in capsys.readouterr().out
    assert review.summarize({}, sys.stdout) == 2
