"""Check the real VyOS response and both route tables without booting a guest."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.vyos.bgp_limits import bundle, probe, report
from lab.vyos.bgp_transit.peer import INBOUND
from opennv_rosetta import parse
from opennv_rosetta.bgp_filter_check import check_filters
from opennv_rosetta.openconfig import _ordered, to_openconfig

BASE = Path(__file__).resolve().parents[2]
CAPTURES = BASE / "fixtures/captures/vyos/bgp-limits"
TRIAL = CAPTURES / "trial-2"


def test_vyos_trial_preserves_both_limits_and_sessions_remain_independent():
    bundle.verify()
    info = json.loads((TRIAL / "provenance.json").read_text())
    assert info["guest_sha256"] == hashlib.sha256(bundle.archive()).hexdigest()
    assert set(info["artifacts"]) == {"readback.set", "observations.json", "progress.txt"}
    for name, digest in info["artifacts"].items():
        assert hashlib.sha256((TRIAL / name).read_bytes()).hexdigest() == digest

    records, saved = report.replay((TRIAL / "progress.txt").read_text())
    assert saved == (TRIAL / "readback.set").read_text()
    assert records == json.loads((TRIAL / "observations.json").read_text())
    assert len(saved.splitlines()) == 32
    bgp = (
        "\n".join(
            line for line in saved.splitlines() if not line.startswith("set interfaces ethernet ")
        )
        + "\n"
    )
    assert len(bgp.splitlines()) == 30
    source = (BASE / "examples/iosxe-bgp-limits-filtered.cfg").read_text()
    actual = to_openconfig(parse("vyos", bgp), platform="vyos")
    intended = to_openconfig(parse("iosxe", source), platform="iosxe")
    assert _ordered(actual) == _ordered(intended)
    check = check_filters("vyos", parse("vyos", bgp), route_cases())
    assert check["passed"] and check["prefix-limits-not-evaluated"] == 2
    assert records["before"] == {k: v for k, v in records["over6"].items() if k != "notification"}
    assert records["at-limit"] == records["repeat"]
    assert records["over4"]["ipv4"] == records["before"]["ipv4"]
    assert records["over4"]["ipv6"] == records["repeat"]["ipv6"]
    for version in (4, 6):
        assert records[f"over{version}"]["notification"] == {
            "session": f"ipv{version}",
            "code": 6,
            "subcode": 1,
        }


@pytest.mark.parametrize(
    "old,new",
    [
        ("step peer-over4-6-1", "step peer-over4-6-2"),
        ("step peer-over6-6-1", "step peer-over6-3-1"),
        ("step peer-repeat\n", ""),
        ("state at-limit 1000", "state at-limit 1100"),
        ("state repeat 1000 peer", "state repeat 1000 absent"),
        (
            "state over4 0000 absent absent absent absent 1000 peer",
            "state over4 0000 absent absent absent absent 0000 absent",
        ),
        ("step cleanup\n", ""),
        ("step backend 1 1", "step backend 1 0"),
        ("pass\n", "pass\npass\n"),
        ("read initial ", "read initial 0-0,"),
    ],
)
def test_replay_rejects_changed_or_incomplete_evidence(old, new):
    original = (TRIAL / "progress.txt").read_text()
    assert old in original
    with pytest.raises(ValueError):
        report.replay(original.replace(old, new))


def test_wrong_limit_cannot_be_recorded_as_an_approved_setting():
    rows = probe.commands()
    i = next(i for i, row in enumerate(rows) if row.endswith("maximum-prefix 1"))
    rows[i] = rows[i][:-1] + "2"
    with pytest.raises(probe.Failed):
        probe.readback(rows)


def route_cases():
    cases = json.loads((BASE / "examples/bgp-limits-routes.json").read_text())
    allowed = [
        item["prefix"]
        for item in cases
        if item["direction"] == "import" and item["expect"] == "permit"
    ]
    assert allowed == [*INBOUND[4], *INBOUND[6]]
    return cases


def test_first_trial_kept_the_limits_but_neither_route_appeared():
    first = CAPTURES / "trial-1"
    meta = json.loads((first / "provenance.json").read_text())
    for filename, digest in meta["artifacts"].items():
        assert hashlib.sha256((first / filename).read_bytes()).hexdigest() == digest
    progress = (first / "progress.txt").read_text()
    assert progress.splitlines()[0] == "start " + meta["guest_sha256"]
    assert progress.splitlines()[-2:] == [
        "state at-limit 0000 absent absent absent absent 0000 absent absent absent absent",
        "fail routes-at-limit",
    ]
    approved = (BASE / "examples/vyos-bgp-limits.set").read_text().splitlines()
    text = report.decode_readback(iter(progress.splitlines()[6:]), [*probe.PORTS, *approved])
    assert text == (first / "readback.set").read_text()
    bgp = (
        "\n".join(line for line in text.splitlines() if line.startswith("set protocols bgp "))
        + "\n"
    )
    assert to_openconfig(parse("vyos", bgp), platform="vyos") == json.loads(
        (BASE / "examples/iosxe-bgp-limits.json").read_bytes()
    )
    with pytest.raises(ValueError):
        report.replay(progress)


def test_live_candidate_and_both_announcements_match_the_source_policy():
    for name, ext in (("iosxe", "cfg"), ("vyos", "set")):
        model = parse(name, (BASE / f"examples/{name}-bgp-limits-filtered.{ext}").read_text())
        result = check_filters(name, model, route_cases())
        assert result["passed"]
        assert result["prefix-limits-not-evaluated"] == 2
