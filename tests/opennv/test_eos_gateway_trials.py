"""Keep live acceptance separate from model round trips and unresolved dependencies."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import check_device, parse, translate

GATE = Path(__file__).resolve().parents[2] / "fixtures/captures/eos/gateway"


def checks(trial):
    return {
        row["id"]: row for row in json.loads((GATE / f"trial-{trial}.json").read_bytes())["cases"]
    }


def test_eos_priority_abbreviation_and_global_tuning_readback():
    trial = checks(1)
    assert trial["gateway-track-shutdown"]["status"] == "cli_rejected"
    case = trial["gateway-priority-short"]
    assert case["status"] == "passed"
    assert "vrrp 42 priority 110" in [s["command"] for s in case["commands"]]
    assert "   vrrp 42 priority-level 110" in case["readback"]
    for row in trial.values():
        if row["status"] != "passed":
            continue
        readback = "\n".join(row["readback"]) + "\n"
        device = parse("eos", readback)
        assert parse("eos", translate("eos", device)) == device
    limits = checks(2)
    for suffix, pair in [("off", "0 0"), ("max", "3600 7200"), ("minimum", "1 3")]:
        row = limits["gateway-bgp-limits-" + suffix]
        assert row["status"] == "passed"
        assert row["readback"] == ["router bgp 64512", "   timers bgp " + pair]
    for op in ("shutdown", "decrement"):
        assert limits["gateway-e3-" + op]["status"] == "passed"
        assert limits["gateway-lab-peer-down-" + op]["status"] == "cli_rejected"


@pytest.mark.parametrize(
    ("key", "name", "accepted"),
    [
        ("short-hyphen", "L-3", False),
        ("short-dot", "L.3", False),
        ("short-underscore", "L_3", False),
        ("short-alnum", "L33", True),
        ("alnum", "LINK0LAB", True),
        ("long", "LAB1PEER2DOWN", True),
        ("eight", "LINK-LAB", False),
        ("repeat", "E3", True),
    ],
)
def test_eos_track_comparison(key, name, accepted):
    trial = checks(3)
    expected = "passed" if accepted else "cli_rejected"
    for action in ("name", "ref"):
        case = trial[f"object-{action}-{key}"]
        assert case["status"] == expected
        assert any(name in step["command"].split() for step in case["commands"])
    source = f"track {name} interface Ethernet3 line-protocol\n"
    target = (
        f"interface Ethernet1\n vrrp 42 tracked-object {name} shutdown\n vrrp 42 ipv4 192.0.2.100\n"
    )
    for text in (source, target):
        report = check_device("eos", text)
        assert report.candidate.round_trip
        assert (
            "eos-track-name-punctuation-rejected-on-ceos" in report.candidate.issues
        ) is not accepted
    assert check_device("eos", target).candidate.unresolved
    assert not check_device(
        "eos", source + "interface Ethernet3\n description TRACK\n" + target
    ).candidate.unresolved


def test_nexus_isis_overload_depends_on_matching_bgp_process():
    source = "feature isis\nfeature bgp\nrouter isis LAB\n net 49.0001.0000.0000.0101.00\n set-overload-bit on-startup wait-for bgp 64512 suppress\n address-family ipv4 unicast\n"
    for asn in ("", "router bgp 64513\n", "router bgp 64512\n"):
        report = check_device("nxos", source + asn)
        assert report.candidate.round_trip
        assert bool(report.candidate.unresolved) == ("64512" not in asn)
        assert "nxos-isis-overload-recovery-and-leaks-review-required" in report.candidate.issues
