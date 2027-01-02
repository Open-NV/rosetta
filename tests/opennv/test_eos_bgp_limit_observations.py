"""Readbacks and route samples on an isolated cEOS 4.35.8M instance per experiment."""

import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

import pytest

from lab.eos.limits import invoke
from opennv_rosetta import ROOT, check_device, parse, translate

BASE = Path(__file__).parents[2]
EOS = BASE / "fixtures/captures/eos"
CAPTURES = EOS / "prefix-limits"
P = ["203.0.113.0/26", "203.0.113.64/26", "203.0.113.128/26", "203.0.113.192/26"]
EXPECTED = {
    "hard": ("3", {"maximum-prefix": 3}, 0),
    "count": ("3 warning-limit 2", {"maximum-prefix": 3, "threshold-routes": 2}, 0),
    "percent": ("3 warning-limit 50 percent", {"maximum-prefix": 3, "threshold-percent": 50}, 0),
    "warning": ("3 warning-only", {"maximum-prefix": 3, "warning-only": True}, 3),
    "combined": (
        "3 warning-limit 2 warning-only",
        {"maximum-prefix": 3, "threshold-routes": 2, "warning-only": True},
        3,
    ),
    "unlimited": ("0", {"maximum-prefix": 0}, 4),
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.parametrize("experiment", EXPECTED)
def test_separate_guest_provenance_and_full_configuration_replay(experiment):
    path = CAPTURES / f"{experiment}-{2 if experiment == 'percent' else 1}"
    trial = json.loads((path / "trial.json").read_text())
    events = json.loads((path / "exchange.json").read_text())
    assert trial["release"] == "4.35.8M"
    assert trial["image"] == "cEOSarm-lab-4.35.8M.tar.xz"
    assert trial["archive_sha512"] in (BASE / "lab/eos/run.sh").read_text()
    assert trial["runner_revision"] == (
        "11526d940f151c4ff6f99a2d444505f742bc55f6"
        if experiment == "combined"
        else "5e2a2c9dc14ba8b2ebed9f49ba38af4996e4f715"
    )
    assert set(trial["runner_sha256"]) == {
        "lab/eos/" + f
        for f in (
            "run.sh",
            "routing_session.py",
            "cli_session.py",
            "peer/invoke.py",
            "peer/prepare.py",
            "peer/peer_worker.py",
            "limits/invoke.py",
            "limits/worker.py",
        )
    }
    # Original modes predate the combined early-warning follow-up.
    historical = {
        "lab/eos/run.sh": "850b150e8d8b68751a80983bf7aded314c7b12ea0a1ab25f2445fd40f4525efc",
        "lab/eos/limits/invoke.py": "382838fec74b0fd9143a2357e58b2762650b361c6df1f0a5323a4e6a0f099ecb",
    }
    if experiment == "combined":
        historical = {
            "lab/eos/run.sh": "57fb3275fbbf73138e3381b66eb3a91ffff2561cf38a13137429bbd9e8774c45"
        }
    historical["lab/eos/peer/peer_worker.py"] = (
        "d24d261d970cd6b81bb7ad309e5aa25130b238271c449c4eb3dfac870ae50cc9"
    )
    for name, sha in trial["runner_sha256"].items():
        assert historical.get(name, digest(BASE / name)) == sha
    assert trial["baseline_sha256"] == {
        f"routing/{name}": digest(EOS / "routing" / name)
        for name in ("candidate.txt", "running-readback.cfg")
    }
    assert trial["artifacts"] == {
        name: digest(path / name)
        for name in ("observed.cfg", "limit-commands.txt", "exchange.json")
    }
    assert trial["resources"] == {"cpus": 1, "network": "none", "peer_namespace": "rosetta-peer"}
    assert events["mode"] == "limit-" + experiment
    assert events["scope"] == "isolated-ipv4-ebgp"
    assert events["network"] == "none" and events["namespace"] == "rosetta-peer"
    assert (
        datetime.fromisoformat(trial["started_utc"])
        < datetime.fromisoformat(events["captured_utc"])
        <= datetime.fromisoformat(trial["finished_utc"])
    )
    for key in ["warning_timing_verified", "persistence_tested", "forwarding_tested"]:
        assert events[key] is False
    action, expected, _ = EXPECTED[experiment]
    limit = f"neighbor 192.0.2.102 maximum-routes {action}"
    assert events["max_command"] == limit
    assert (path / "limit-commands.txt").read_text().splitlines() == [
        "configure",
        "router bgp 64512",
        limit,
        "end",
    ]
    readback = (path / "observed.cfg").read_text()
    assert readback == invoke.scoped_bgp(readback, "limit-" + experiment)
    front, _, process = (EOS / "routing/running-readback.cfg").read_text().partition("router bgp ")
    assert readback.replace("   " + limit + "\n", "") == "router bgp " + process
    full = front + readback
    data = parse("eos", full)
    bgp = data[ROOT]["routing"]["bgp"]
    assert bgp["config"]["local-as"] == 64512
    (peer,) = bgp["neighbor"]
    assert peer["address"] == "192.0.2.102"
    assert peer["config"]["remote-as"] == 64513
    assert peer["config"]["peer-controls"] == {"profile": "eos", **expected}
    rendered = translate("eos", data)
    assert parse("eos", rendered) == data
    assert check_device("eos", full, readback=rendered).comparison in (
        "identical",
        "equivalent-model",
    )


@pytest.mark.parametrize("experiment", EXPECTED)
def test_peer_overflow_at_an_exact_prefix_boundary(experiment):
    path = CAPTURES / f"{experiment}-{2 if experiment == 'percent' else 1}"
    events = json.loads((path / "exchange.json").read_text())
    assert events["control_prefix_received"] is True
    assert events["stage"] == "finished"
    assert events["result"] == json.loads((path / "trial.json").read_text())["outcome"] == "matched"
    _, _, retained = EXPECTED[experiment]
    assert events["signal"] == ("no_cease_in_window" if retained else "maximum_cease")
    wanted = {
        "baseline": [],
        "one": P[:1],
        "two": P[:2],
        "three": P[:3],
        "repeat": P[:3],
        "excess": P[:retained],
    }
    if retained:
        wanted.update(remove_one=[P[0], *P[2:retained]], drain=[], retry=P[3:], empty=[])
    assert list(events["selected"]) == list(wanted)
    assert events["selected"] == wanted
    samples = events["peer_log_samples"]
    assert list(samples) == ["baseline", "one", "two", "three", "repeat", "excess"]
    assert samples["baseline"] == {}
    for sample in samples.values():
        assert all(
            re.fullmatch(r"BGP[A-Z0-9_]*-[0-7]-[A-Z0-9_]+", name) and type(n) is int and n > 0
            for name, n in sample.items()
        )
    early = "BGP-5-IF_MAXROUTESEARLYWARNING"
    limit = "BGP-5-IF_MAXROUTESLIMIT"
    warning = "BGP-5-IF_MAXROUTESWARNING"
    expected_counts = {
        "hard": {limit: 1},
        "count": {early: 1, limit: 1},
        "percent": {early: 1, limit: 1},
        "warning": {warning: 1},
        "combined": {early: 1, warning: 1},
        "unlimited": {},
    }
    assert samples["excess"] == expected_counts[experiment]
    if experiment in {"count", "percent", "combined"}:
        assert samples["repeat"] == {early: 1}


def test_failed_baseline_stays_separate_and_runs_do_not_overlap():
    times = []
    for path in CAPTURES.glob("*/trial.json"):
        trial = json.loads(path.read_text())
        times.append(
            tuple(datetime.fromisoformat(trial[k]) for k in ("started_utc", "finished_utc"))
        )
    assert len(times) == 7
    times.sort()
    for first, second in zip(times, times[1:]):
        assert first[0] < first[1] <= second[0] < second[1]
    failed = json.loads((CAPTURES / "percent-1/trial.json").read_text())
    assert failed["stage"] == "baseline" and failed["outcome"] == "incomplete"
    assert failed["limit_command_attempted"] is False and failed["peer_started"] is False
    assert "unexpected prompt" in failed["reason"]


@pytest.mark.parametrize("number", (1, 2))
def test_exact_campaign_targets_and_original_input_are_checked_separately(number):
    from lab.eos.campaign.validate_report import validate_report

    root = EOS / "prefix-boundaries"
    path = root / f"trial-{number}.json"
    source = root / ("provenance.json" if number == 1 else "provenance-2.json")
    meta = json.loads(source.read_text())
    doc = json.loads(path.read_text())
    assert meta["artifact_sha256"] == digest(path)
    assert meta["configuration_only"] and meta["release"] == "4.35.8M"
    assert meta["archive_sha512"] in (BASE / "lab/eos/run.sh").read_text()
    assert meta["runner_revision"] == (
        "5e2a2c9dc14ba8b2ebed9f49ba38af4996e4f715"
        if number == 1
        else "11526d940f151c4ff6f99a2d444505f742bc55f6"
    )
    historical = (
        {
            "lab/eos/run.sh": "850b150e8d8b68751a80983bf7aded314c7b12ea0a1ab25f2445fd40f4525efc",
            "lab/eos/campaign/run.py": "e5cb2136e633785ba4a9533def73784b1ba2e59b3b216cec30e056ed9d82c887",
        }
        if number == 1
        else {
            "lab/eos/run.sh": "57fb3275fbbf73138e3381b66eb3a91ffff2561cf38a13137429bbd9e8774c45",
            "lab/eos/campaign/run.py": "678b76ee70f25f7e791b65e8c152ae151ba85a2bc7350e9db011da391ca32351",
        }
    )
    assert set(meta["runner_sha256"]) == {
        f"lab/eos/{name}"
        for name in (
            "run.sh",
            "cli_session.py",
            "campaign/run.py",
            "campaign/validate_report.py",
            f"campaign/prefix-limits-v{number}.json",
        )
    }
    for name, value in meta["runner_sha256"].items():
        assert historical.get(name, digest(BASE / name)) == value
    assert (
        datetime.fromisoformat(meta["started_utc"])
        < datetime.fromisoformat(doc["captured_utc"])
        <= datetime.fromisoformat(meta["finished_utc"])
    )
    assert doc["network_mode"] == "none" and not doc["raw_cli_output_retained"]
    assert doc["case_set_id"] == f"eos-prefix-limits-v{number}"
    assert len(validate_report(path)) == len(doc["cases"]) == (12 if number == 1 else 8)
    normalized = set()
    failures = {}
    peers = set()
    for case in doc["cases"]:
        name = case["id"]
        start, bgp, remote, limit, end = [s["command"] for s in case["commands"]]
        assert (start, bgp, end) == ("configure", "router bgp 64512", "end")
        peer = remote.split()[1]
        assert peer not in peers
        peers.add(peer)
        assert limit.startswith("neighbor " + peer + " maximum-routes ")
        native = "\n   ".join((bgp, remote, limit)) + "\n"
        if case["status"] != "passed":
            failures[name] = (case["cli_status"], case["status"])
            assert case["missing"] == ["   " + limit]
            assert case["readback"] == [bgp, "   " + remote]
            continue
        assert case["readback"] == case["expected_readback"]
        observed = "\n".join(case["readback"]) + "\n"
        data = parse("eos", observed)
        assert parse("eos", translate("eos", data)) == data
        audit = check_device("eos", native, readback=observed)
        if native != observed:
            normalized.add(name)
            assert native.replace(" warning-limit 0", "") == observed
            assert audit.comparison == "different"
            assert "eos-bgp-zero-warning-count-readback-review-required" in audit.candidate.issues
            assert parse("eos", native) != data
        else:
            assert audit.comparison == "identical"
    assert normalized == (
        set() if number == 1 else {"caps-zero-count-bare", "caps-zero-count-warning-only"}
    )
    assert failures == (
        {
            "routes-zero-count": ("accepted", "readback_mismatch"),
            "routes-percentage-zero": ("cli_rejected", "cli_rejected"),
        }
        if number == 1
        else {}
    )
