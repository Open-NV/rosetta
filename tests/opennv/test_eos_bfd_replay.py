"""Verify the Arista peer, route and forwarding evidence independently."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from lab.c8000v.bfd_path import PLAN, verify
from lab.eos.bfd import options, probe
from lab.eos.campaign.run import CampaignError
from opennv_rosetta import check_device

BASE = Path(__file__).parents[2] / "fixtures"
TRIALS = BASE / "captures/eos/bfd"
SOURCE = json.loads((BASE / "research/eos.json").read_text())
EXAMPLES = {row["id"]: row["native"] for row in SOURCE}
ROUTE = "S   198.51.100.0/24 [1/0] via 192.0.2.1, Ethernet2"
CONTROL = "C   192.0.2.0/29 is directly connected, Ethernet2\nC   203.0.113.0/24 is directly connected, Ethernet3\n"


def observation(n):
    return json.loads((TRIALS / f"static/trial-{n}/observations.json").read_text())


def test_outside_private_guest_cannot_create_packet_worker(monkeypatch):
    monkeypatch.delenv("ROSETTA_EOS_ACCESS", raising=False)
    completed = subprocess.run(
        [sys.executable, "-I", "-"],
        input=probe.worker_source(),
        check=True,
        timeout=15,
        capture_output=True,
    )
    assert json.loads(completed.stdout) == {"status": "wrong-guest", "series": {}}


def test_help_selects_tracking_keyword_without_inventing_neighbor_dependency():
    raw = json.loads((TRIALS / "options/trial-1/observations.json").read_text())
    assert "track" in raw["global"][options.PATH]
    assert raw["global"][options.PATH + " track"] == ["bfd"]
    assert "neighbor" in raw["interface"]["bfd static"]
    assert raw["global"][options.PATH + " bfd"] == []
    with pytest.raises(ValueError):
        options.read_options(None, "configure")


def test_first_trial_is_config_only_and_has_no_forwarding_result():
    record = observation(1)
    assert record["accepted"] == observation(2)["accepted"]
    assert not record["complete"] and not record["states"] and "packets" not in record
    assert (
        "\n".join(record["initial"]["config"]["lines"]) + "\n"
        == EXAMPLES["eos-bfd-static-ethernet-readback"]
    )


def test_untracked_peer_is_an_explicit_negative_control():
    record = observation(2)
    assert not record["complete"]
    assert record["started"] == list(PLAN)
    assert all("track bfd" not in cmd for cmd in record["accepted"])
    packet = probe.bounded(record["packets"])
    assert packet["status"] == "missing-backup-or-withdrawal"
    with pytest.raises(ValueError, match="missing-backup-or-withdrawal"):
        verify(packet["series"])
    for phase in probe.STABLE:
        first, second = record["states"][phase]
        assert first == second
        assert first["neighbors"] == [PLAN[phase][2]]
        assert first["rib"]["connected"]
        assert first["rib"]["static"] == {probe.SINGLE: ["other"], probe.FLOATING: ["other"]}
        assert first["config"] == record["initial"]["config"]
        row = packet["series"][phase]
        for path in ("connected", "alternate", "single", "primary"):
            assert row[path + "_return"] == row[path] == row["sent"]
        assert row["backup"] == row["backup_return"] == 0
    down = packet["series"]["withdrawn"]
    assert down["sent"] == 16 and down["down"] == down["expired"] > 0 and not down["tx"]
    check = check_device("eos", EXAMPLES["eos-bfd-static-ethernet-request"])
    assert "eos-static-route-matching-bfd-peer-without-tracking" in check.candidate.issues


@pytest.mark.parametrize("name", ["options/trial-1", "static/trial-1", "static/trial-2"])
def test_capture_hash_and_removal(name):
    folder = TRIALS / name
    metadata = json.loads((folder / "provenance.json").read_text())
    assert metadata["removed"] is True
    assert metadata["artifact_sha256"] == {
        "observations.json": hashlib.sha256((folder / "observations.json").read_bytes()).hexdigest()
    }


@pytest.mark.parametrize("boundary", [" ", "\n         "])
def test_ipv4_route_recognition_includes_all_next_hops(boundary):
    row = ROUTE.replace(" via ", boundary + "via ")
    read = probe.routes(CONTROL + row)
    assert read == {
        "connected": True,
        "static": {probe.SINGLE: [], probe.FLOATING: ["192.0.2.1/1"]},
    }
    assert not probe.routes(row)["connected"]
    ecmp = probe.routes(CONTROL + row + "\n      via 192.0.2.3, Ethernet2")
    assert len(ecmp["static"][probe.FLOATING]) == 2
    assert probe.routes(CONTROL + row.replace("Ethernet2", "Ethernet3"))["static"][
        probe.FLOATING
    ] != ["192.0.2.1/1"]


def test_reject_non_numeric_or_unbounded_measurements():
    packet = observation(2)["packets"]
    for bad in (-1, True, "16", 4097, None):
        packet["series"]["withdrawn"]["backup"] = bad
        with pytest.raises(CampaignError):
            probe.bounded(packet)


def test_no_out_of_scope_configuration_in_projection():
    raw = "hostname PRIVATE\ninterface Ethernet2\n   description PRIVATE\n   bfd static neighbor 192.0.2.1\n!\ninterface Ethernet4\n   ip address 198.51.100.1/24\n"
    assert probe.project(raw) == {
        "lines": ["interface Ethernet2", "   bfd static neighbor 192.0.2.1"],
        "unexpected": 1,
    }
    assert probe.neighbors("192.0.2.10 1 2 Up\n192.0.2.1 3 4 Down\n") == ["down"]


TRACKED = [(3, "tracked"), (4, "auto"), (6, "distance")]


@pytest.mark.parametrize("number,suffix", TRACKED)
def test_tracked_route_phase_evidence(number, suffix):
    test_capture_hash_and_removal(f"static/trial-{number}")
    r = observation(number)
    assert r["complete"] is True
    probe.validate(r)
    assert r["started"] == list(PLAN)
    native = EXAMPLES[f"eos-bfd-static-{suffix}-request"]
    assert [line.strip() for line in native.splitlines() if line != "!"] == [
        cmd for cmd in r["accepted"] if cmd != "exit"
    ]
    observed = EXAMPLES[f"eos-bfd-static-{suffix}-readback"]
    assert native.count(" no shutdown\n") == 2
    assert check_device("eos", native, readback=observed).comparison == "different"
    assert (
        check_device("eos", native.replace(" no shutdown\n", ""), readback=observed).comparison
        == "equivalent-model"
    )
    for phase in probe.STABLE:
        up = PLAN[phase][2] == "up"
        for read in r["states"][phase]:
            assert read["config"]["lines"] == observed.splitlines()
            assert read["neighbors"] == [PLAN[phase][2]]
        row = r["packets"]["series"][phase]
        assert row["connected_return"] == row["alternate_return"] == row["sent"]
        assert row["single_return"] == row["primary_return"] == (row["sent"] if up else 0)
        assert row["backup_return"] == (0 if up else row["sent"])
    assert r["packets"]["series"]["withdrawn"]["expired"] > 0


@pytest.mark.parametrize(
    "field",
    [
        "attempt",
        "added-route",
        "distance",
        "down",
        "incomplete",
        "primary-leak",
        "worker",
        "unstable",
        "transmitting",
        "neighbor",
        "scope",
        "extra-parent",
        "partial-read",
        "unexpected-mode",
    ],
)
def test_replay_fails_closed_for_mixed_or_conflicting_observations(field):
    r = observation(3)
    withdraw = r["states"]["withdrawn"]
    row = r["packets"]["series"]["withdrawn"]
    if field == "attempt":
        r["accepted"].remove("no shutdown")
    elif field == "added-route":
        for read in withdraw:
            read["rib"]["static"][probe.SINGLE] = ["192.0.2.1/1"]
    elif field == "distance":
        for read in withdraw:
            read["rib"]["static"][probe.FLOATING] = ["192.0.2.3/199"]
    elif field == "down":
        for read in withdraw:
            read["neighbors"] = ["up"]
    elif field == "incomplete":
        del r["states"]["active"]
    elif field == "primary-leak":
        row["single"] = 1
    elif field == "worker":
        r["worker_sha256"] = "0" * 64
    elif field == "unstable":
        withdraw[1]["neighbors"] = ["init"]
    elif field == "transmitting":
        row["tx"] = 1
    elif field == "neighbor":
        for read in withdraw:
            read["neighbors"].append("down")
    elif field == "scope":
        for read in withdraw:
            lines = read["config"]["lines"]
            lines.insert(lines.index("interface Ethernet3") + 1, lines.pop(4))
    elif field == "extra-parent":
        for read in withdraw:
            read["config"]["lines"].append("interface Ethernet2")
    elif field == "partial-read":
        del withdraw[1]
    else:
        r["mode"] = "other"
    with pytest.raises((CampaignError, ValueError)):
        probe.validate(r)


def test_unplanned_guest_mode_cannot_proceed():
    with pytest.raises(CampaignError):
        probe.plan("other")


def test_equal_counts_cannot_hide_duplicate_under_wrong_parent():
    r = observation(3)
    replacement = r["initial"]["config"]["lines"]
    replacement.pop(replacement.index("interface Ethernet3") + 1)
    replacement.insert(1, "   no switchport")
    for pair in r["states"].values():
        for state in pair:
            state["config"]["lines"] = replacement.copy()
    with pytest.raises(CampaignError, match="initial scope mismatch"):
        probe.validate(r)


def test_remote_expiry_diagnostic_is_required():
    r = observation(3)
    r["packets"]["series"]["withdrawn"]["expired"] = 0
    with pytest.raises(CampaignError, match="remote expiry"):
        probe.validate(r)


def test_equal_distances_in_rib_do_not_fill_missing_config_lines():
    test_capture_hash_and_removal("static/trial-5")
    old, repeat = observation(5), observation(6)
    assert old["accepted"] == repeat["accepted"]
    assert old["mode"] == repeat["mode"] == "bfd-distance"
    assert not old["complete"] and old["packets"]["status"] == "passed"
    verify(old["packets"]["series"])
    for phase, pair in old["states"].items():
        assert pair[0] == pair[1]
        assert pair[0]["config"]["unexpected"] == 2
        assert not any(" track bfd" in line for line in pair[0]["config"]["lines"])
        assert pair[0]["rib"] == repeat["states"][phase][0]["rib"]
    with pytest.raises(CampaignError):
        probe.validate(old)


def test_explicit_distance_order_kept_in_evidence():
    r = observation(6)
    commands = [x for x in r["accepted"] if x.endswith(" 25 track bfd")]
    assert len(commands) == 2
    for pair in r["states"].values():
        for sample in pair:
            assert all(
                line.replace(" 25 track bfd", " track bfd 25") in sample["config"]["lines"]
                for line in commands
            )
    wrong = commands[0].replace("25 track bfd", "track bfd 26")
    assert probe.project(wrong, "bfd-distance") == {"lines": [], "unexpected": 1}
