"""Validate both VyOS multicast attempts and the exact change between them."""

import json
import shlex
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, check_device, parse, translate
from opennv_rosetta.vyos_paths import require_valid

FIXTURE = Path(__file__).parents[2] / "fixtures/captures/vyos/multicast"
CANDIDATE = (FIXTURE / "candidate.set").read_text()
READBACK = (FIXTURE / "running-readback.set").read_text()


def test_rolling_render_failure_is_quarantined_even_with_valid_pinned_paths():
    rejected = (FIXTURE / "rejected-mld-timer.set").read_text()
    assert len(require_valid(rejected).commands) == 22
    assert (
        rejected.replace("set protocols pim6 interface eth0 mld max-response-time 9000\n", "")
        == CANDIDATE
    )
    report = check_device("vyos", rejected, readback=rejected)
    assert report.candidate.round_trip
    assert report.candidate.issues == ("vyos-mld-response-time-commit-risk",)
    assert not report.passed_offline_checks
    sibling = rejected.replace("max-response-time 9000", "last-member-query-interval 9000")
    assert check_device("vyos", sibling).candidate.issues == (
        "vyos-mld-last-member-conversion-unverified",
    )


def test_multicast_readback_matches_scoped_statements_and_expected_semantics():
    info = json.loads((FIXTURE / "provenance.json").read_text())
    assert info["phase"] == "multicast" and info["minisign_verified"]
    assert info["iso_sha256"] == (FIXTURE / "vyos-iso.sha256").read_text().split()[0]
    assert info["guest_version"] == "VyOS 2026.12.24-0014-rolling"
    assert info["commit_readback_confirmed"] and info["raw_transcript_removed_after_sanitization"]
    assert info["container_limits"] == {"cpus": 1, "memory_gib": 3, "network": "none"}
    assert not info["multicast_forwarding_asserted"] and not info["rip_adjacency_asserted"]
    assert info["readback_statement_count"] == len(require_valid(READBACK).commands) == 21
    assert list(map(shlex.split, CANDIDATE.splitlines())) == list(
        map(shlex.split, READBACK.splitlines())
    )
    result = check_device("vyos", CANDIDATE, readback=READBACK)
    assert result.passed_offline_checks and result.comparison == "equivalent-model"
    model = parse("vyos", READBACK)
    assert model == parse("vyos", translate("vyos", model))
    rip = model[ROOT]["rip"]["rip-process"][0]
    assert rip["rip-interface"] == [{"name": "eth0", "send-version": "2", "receive-version": "2"}]
    assert rip["timeout"] == 195 and rip["garbage-collection"] == 125
    mc = model[ROOT]["multicast"]
    assert mc["multicast-route"] == [
        {"prefix": "198.51.100.0/24", "via": "next-hop", "next-hop": "192.0.2.2", "distance": 30}
    ]
    v4, v6 = mc["multicast-instance"]
    assert v4["static-rp"] == [
        {"address": "192.0.2.50", "group-prefix": ["239.10.0.0/16", "239.11.0.0/16"]}
    ]
    assert v6["static-rp"] == [{"address": "2001:db8:19::50", "group-prefix": ["ff3e::/32"]}]
    assert v4["multicast-link"][0]["multicast-group"] == [
        {"kind": "join", "address": "232.10.10.1", "source": ["192.0.2.51", "192.0.2.52"]}
    ]
    assert v6["multicast-link"][0]["multicast-group"] == [
        {"kind": "join", "address": "ff3e::1234", "source": ["2001:db8:19::51"]}
    ]


@pytest.mark.parametrize(
    "before,after",
    [
        ("'192.0.2.52'", "'192.0.2.53'"),
        ("'239.11.0.0/16'", "'239.12.0.0/16'"),
        ("ff3e::1234", "ff3e::1235"),
        ("timeout '195'", "timeout '196'"),
        ("distance '30'", "distance '31'"),
        ("version '3'", "version '2'"),
    ],
)
def test_drift_in_readback_fails_check(before, after):
    assert READBACK.count(before) == 1
    result = check_device("vyos", CANDIDATE, readback=READBACK.replace(before, after))
    assert not result.passed_offline_checks
    assert result.comparison == ("unavailable" if before == "version '3'" else "different")
