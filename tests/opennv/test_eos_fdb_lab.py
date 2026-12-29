"""Offline checks for private-port cEOS frame trials. No live worker is invoked."""

import json
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

import pytest

from lab.eos.fdb import plan1, plan2, probe
from lab.eos.fdb.frames import COUNT, ENDPOINTS
from opennv_rosetta import ROOT, check_device, parse, translate

ROOT_DIR = Path(__file__).resolve().parents[2]
CAPTURES = ROOT_DIR / "fixtures/captures/eos/fdb"
ALL = (3, 4, 5)
DROP = ()
# Each tuple fixes the expected unicast and group receivers independently
# of the captured counters, plus the actual multicast configuration tokens.
FIRST_TWO = {
    "baseline": (ALL, ALL, ()),
    "one": ((4,), (3,), ("Ethernet3",)),
    "separated": (DROP, (3, 5), ("Et3,5",)),
    "range": (DROP, ALL, ("Et3-5",)),
    "list": ((5,), (3, 5), ("Et3,5",)),
    "compact": ((5,), (4, 5), ("Et4-5",)),
    "mixed": ((5,), ALL, ("Et3-5",)),
    "single": ((5,), (4,), ("Ethernet4",)),
    "aggregate": ((5,), DROP, ("Po21-22",)),
    "combined": ((5,), (3,), ("Et3", "Po21")),
    "removed": (ALL, ALL, ()),
}


def counts(*ports):
    return [4 if n in ports else 0 for n in (3, 4, 5, 6)]


def read_trial(n, plan):
    path = CAPTURES / f"trial-{n}.json"
    trial = json.loads(path.read_bytes())
    index = json.loads((ROOT_DIR / "lab/runner-history.json").read_bytes())
    info = index[f"eos/fdb/{path.name}"]
    assert info["capture_sha256"] == sha256(path.read_bytes()).hexdigest()
    assert trial["worker_sha256"] == info["runner_sha256"]["lab/eos/fdb/frames.py"]
    assert trial["plan_sha256"] == probe.signature(plan)
    assert trial["preflight"] is trial["complete"] is True
    assert list(trial["phases"]) == list(plan)
    for name, phase in trial["phases"].items():
        assert phase["commands"] == [["accepted", len(path)] for path in plan[name]], name
        assert phase["first"] == phase["repeat"]
        assert phase["first_frames"] == phase["repeat_frames"]
    return trial["phases"]


def typed_readback(readback):
    assert readback["unexpected"] == 0
    raw = "\n".join(readback["lines"]) + "\n"
    assert probe.project(raw) == readback
    candidate = parse("eos", raw)
    assert parse("eos", translate("eos", candidate)) == candidate
    if probe.MC in raw:
        review = check_device("eos", raw).candidate
        assert review.round_trip
        assert {
            "eos-fdb-port-state-unverified",
            "static-multicast-replication-and-snooping-review-required",
        } <= set(review.issues)
    return candidate[ROOT]


@pytest.mark.parametrize("number,plan", [(1, plan1.PHASES), (2, plan2.PHASES)])
def test_ordinary_mac_revisions(number, plan):
    assert COUNT == 4 and ENDPOINTS == ("labsw2", "labsw3", "labsw4", "labsw5", "labsw6")
    for name, row in read_trial(number, plan).items():
        unicast, group, tokens = FIRST_TWO[name]
        control = ALL
        data = row["first"]
        lines = data["lines"]
        if number == 1:
            # Preserve the failed control and incomplete selection. This is
            # not a valid reference for baseline flooding or port state.
            if name == "baseline":
                unicast = group = control = DROP
            if name in {"list", "compact", "mixed"}:
                group = ALL
            assert data["unexpected"] == (
                3 if name in {"separated", "range", "list", "compact", "mixed"} else 2
            )
        else:
            device = typed_readback(data)
            assert [v for v in lines if v.startswith(probe.MC)] == [
                probe.MC + " interface " + port for port in tokens
            ]
            entries = device.get("static-fdb", {}).get("entry", [])
            if tokens:
                expected = [f"Ethernet{n}" for n in group]
                if name == "aggregate":
                    expected.extend(["Port-Channel21", "Port-Channel22"])
                if name == "combined":
                    expected.append("Port-Channel21")
                assert entries == [
                    {
                        "mac-address": "0200.0000.0314",
                        "vlan": 314,
                        **({"interface": f"Ethernet{unicast[0]}"} if unicast else {"drop": True}),
                    },
                    {"mac-address": "0300.0000.0314", "vlan": 314, "multicast-interface": expected},
                ]
            else:
                assert entries == []
        if name != "baseline":
            command = probe.LINK if name == "one" else "no " + probe.LINK
            assert lines[lines.index(probe.LINK_PORT) + 1] == "   " + command
            assert ("no " + probe.LINK + " global" in lines) == (name != "one")
        assert not any(x.startswith((probe.IP, probe.IP6)) for x in lines)
        assert row["first_frames"] == {
            "unexpected": 0,
            "sent_per_target": 4,
            "received": {
                "unicast": counts(*unicast),
                "multicast": counts(*group),
                "control": counts(*control),
            },
        }, name


def test_projection_ignores_banners_and_counts_unsafe_or_unexpected_lines():
    raw = f"banner motd\n{probe.MC} interface Ethernet3\nEOF\nvlan 314\n{probe.MC} interface Ethernet9\n{probe.LINK_PORT}\n   logging event INVALID\n"
    assert probe.project(raw) == {"lines": ["vlan 314"], "unexpected": 2}
    with pytest.raises(probe.CampaignError):
        probe.project("banner login\nhidden\n")
    with pytest.raises(ValueError):
        probe.apply(None, ("hostname unknown",))


@pytest.mark.parametrize("invalid", [-1, 5, True, "4", None])
def test_frame_report_rejects_unrecognized_targets_or_counts(invalid):
    base = {
        "sent_per_target": 4,
        "received": {target: counts(3, 4, 5) for target in probe.TARGETS},
        "unexpected": 0,
    }
    assert probe.validate_counts(base) == base
    bad = deepcopy(base)
    bad["received"]["control"][2] = invalid
    for report in (
        bad,
        dict(base, sent_per_target=invalid),
        dict(base, raw=invalid),
        dict(base, received={"control": counts(3)}),
    ):
        with pytest.raises(ValueError):
            probe.validate_counts(report)


def test_mapped_groups_are_excluded_even_when_the_cli_returned_success():
    phases = read_trial(3, probe.PHASES)
    for name, phase in phases.items():
        read = phase["first"]
        typed_readback(read)
        assert phase["first_table"] == phase["repeat_table"]
        assert (
            phase["first_residue"]
            == phase["repeat_residue"]
            == {"extra": 0, "mapped_lines": 0, "multicast_lines": 0, "snooping_lines": 0}
        )
        group = {
            "ordinary": (3, 5),
            "extra": ALL,
            "fresh": (3, 5),
            "fresh-ip": (3, 5),
        }.get(name)
        unicast = {"extra": (5,), "fresh": DROP, "fresh-ip": DROP}.get(name, ALL)
        absent = {"matches": 0, "ports": []}
        assert phase["first_table"] == {
            "0300.0000.0314": {"matches": 1, "ports": [f"Et{port}" for port in group]}
            if group
            else absent,
            "0100.5e40.0301": absent,
            "3333.ff00.0314": absent,
        }
        assert phase["first_frames"] == {
            "sent_per_target": 4,
            "unexpected": 0,
            "received": {
                "unicast": counts(*unicast),
                "multicast": counts(*(group or ALL)),
                "control": counts(*ALL),
                "ipv4-mapped": counts(*ALL),
                "ipv6-mapped": counts(*ALL),
            },
        }
        lines = read["lines"]
        assert not any(x.startswith((probe.IP, probe.IP6)) for x in lines)
        assert ("no " + probe.LINK + " global" in lines) == (name == "ipv4-mapped")
        assert ("   " + probe.LINK in lines) == (name == "ipv4-mapped")
        assert ("   no " + probe.LINK in lines) == (name == "ipv6-mapped")
    assert probe.WORKER.is_file()
    assert (
        sha256(probe.WORKER.read_bytes()).hexdigest()
        == json.loads((CAPTURES / "trial-3.json").read_bytes())["worker_sha256"]
    )


def test_summary_does_not_store_unrelated_table_or_config_text():
    output = "irrelevant 1\n314 0300.0000.0314 STATIC Et3, Et5\n"
    table = probe.group_table(output)
    assert table["0300.0000.0314"] == {"matches": 1, "ports": ["Et3", "Et5"]}
    assert "irrelevant" not in str(table)
    assert probe.compare("", output)["extra"] == 2
