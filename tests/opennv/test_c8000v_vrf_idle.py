"""Check the timer input, filtered readback and corresponding isolated UDP traffic."""

import hashlib
import json

import pytest

from lab.c8000v import vrf_idle_peer as peer
from lab.c8000v.replay_vrf_idle import SOURCE, verify
from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate

BASE = SOURCE.parents[2]
FOLDER = BASE / "fixtures/captures/iosxe/c8000v-vrf-idle"


def test_idle_config_matches_the_saved_case_and_explicit_timers():
    records = json.loads((BASE / "fixtures/research/iosxe.json").read_text())
    (case,) = (r for r in records if r["id"] == "iosxe-vrf-idle-overlap")
    native = SOURCE.read_text()
    assert case["native"] == native
    model = parse("iosxe", native)
    assert model[ROOT]["nat44"]["translation-timeouts"] == {
        "timeout": 14400,
        "tcp-timeout": 3600,
        "udp-timeout": 60,
        "dns-timeout": 90,
        "icmp-timeout": 75,
        "syn-timeout": 90,
        "finrst-timeout": 120,
    }
    assert check_device("iosxe", native, readback=translate("iosxe", model)).passed_offline_checks
    for timer in ("udp-timeout 300", "udp-timeout never", "udp-timeout 0"):
        changed = native.replace("udp-timeout 60", timer)
        assert check_device("iosxe", native, readback=changed).comparison == "different"


def test_partial_vrf_read_does_not_establish_a_traffic_result():
    trial = FOLDER / "trial-1"
    record = json.loads((trial / "provenance.json").read_text())
    assert record["result"] == "incomplete-readback" and record["runner_exit"] != 0
    assert record["removed"] and record["mode"] == "vrf-idle"
    assert {f.name for f in trial.iterdir()} == {"provenance.json"}


def test_timer_readback_alone_cannot_prove_session_expiry():
    folder = FOLDER / "trial-2"
    record = json.loads((folder / "provenance.json").read_text())
    assert record["result"] == "incomplete-traffic" and record["runner_exit"] != 0
    assert record["removed"] and record["selected_lines"] == 36
    cap = (folder / "filtered.txt").read_bytes()
    raw = (folder / "vrf-idle.json").read_bytes()
    assert record["filtered_sha256"] == hashlib.sha256(cap).hexdigest()
    assert record["observations_sha256"] == hashlib.sha256(raw).hexdigest()
    returned = (folder / "running-readback.cfg").read_text()
    assert cap.endswith(returned.encode())
    assert len(returned.splitlines()) == 36
    report = json.loads(raw)
    assert report["readback_sha256"] == hashlib.sha256(cap).hexdigest()
    assert not report["complete"] and len(report["events"]) == 21
    assert report["events"][-1][:3] == ["active-8", 20, "reply"]
    for step, row in zip(peer.STEPS, report["events"]):
        port = peer.port_for(step, report["ports"])
        got = peer.trunk.digest(peer.LAN if step.reply else peer.WAN, peer.packet(step, port, True))
        assert row == peer.event(step, row[3], row[4], peer.packet(step, port, False), got)
    with pytest.raises(ValueError, match="missing idle checks"):
        verify(cap, raw)


def test_active_control_survives_idle_and_original_port_can_be_reused():
    trial = FOLDER / "trial-3"
    meta = json.loads((trial / "provenance.json").read_text())
    raw = (trial / "vrf-idle.json").read_bytes()
    cap = (trial / "filtered.txt").read_bytes()
    assert meta["result"] == "matched" and meta["runner_exit"] == 0 and meta["removed"]
    assert meta["readback_attempts"] == [35, 36] and meta["unrelated_udp_packets"] == 4
    assert (
        meta["runner_sha256"][meta["candidate"]] == hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    )
    assert meta["filtered_sha256"] == hashlib.sha256(cap).hexdigest()
    assert meta["observations_sha256"] == hashlib.sha256(raw).hexdigest()
    assert cap == (FOLDER / "trial-2/filtered.txt").read_bytes()
    assert verify(cap, raw) == (trial / "running-readback.cfg").read_text()
    report = peer.replay(raw, cap)
    assert report["ports"] == [5062, 5063, 5062]
    rows = report["events"]
    assert len(rows) == 36 and sum(row[6] is not None for row in rows) == 34
    assert all(row[1] == 20 for row in rows[5:29])
    assert rows[29][3] - rows[4][4] == 180280
    for i in (29, 31):
        assert rows[i][1:3] == [10, "reply"] and rows[i][6] is None
        assert rows[i][4] - rows[i][3] >= 3000
        assert rows[i + 1][1:3] == [20, "reply"] and rows[i + 1][6]
    assert [row[:3] for row in rows[-3:]] == [
        ["resume", 10, "request"],
        ["resume", 20, "reply"],
        ["resume", 10, "reply"],
    ]


@pytest.mark.parametrize(
    "change",
    [
        "timer",
        "wrong-port",
        "shared-port",
        "lost-control",
        "stale-leak",
        "time",
        "swapped-replies",
        "missing-resume",
        "early-end",
        "wrong-stimulus",
        "unbound",
        "extra",
    ],
)
def test_trial_rejects_invalid_timing_or_forwarding_evidence(change):
    trial = FOLDER / "trial-3"
    cap = (trial / "filtered.txt").read_bytes()
    report = json.loads((trial / "vrf-idle.json").read_text())
    rows = report["events"]
    if change == "timer":
        sent, timer, rest = cap.rpartition(b"ip nat translation udp-timeout 60")
        cap = sent + timer[:-2] + b"90" + rest
        report["readback_sha256"] = hashlib.sha256(cap).hexdigest()
        with pytest.raises(ConfigError):
            verify(cap, peer.edge.encode(report))
        return
    if change == "wrong-port":
        report["ports"][2] = 5064
    if change == "shared-port":
        report["ports"][2] = report["ports"][1]
    if change == "lost-control":
        rows[30][6] = None
    if change == "stale-leak":
        rows[29][6] = rows[30][6]
    if change == "time":
        rows[5][3] = rows[4][4] + 14999
    if change == "swapped-replies":
        rows[-1], rows[-2] = rows[-2], rows[-1]
    if change == "missing-resume":
        rows.pop()
    if change == "early-end":
        report["final_quiet_ms"] = 2999
    if change == "wrong-stimulus":
        rows[31][5] = rows[29][5]
    if change == "unbound":
        cap += b"!"
    if change == "extra":
        report["extra"] = True
    with pytest.raises(ValueError):
        peer.replay(peer.edge.encode(report), cap)
