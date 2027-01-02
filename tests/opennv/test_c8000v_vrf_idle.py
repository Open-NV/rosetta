"""Check the timer input, filtered readback and corresponding isolated UDP traffic."""

import hashlib
import json

import pytest

from lab.c8000v import vrf_idle_peer as peer
from lab.c8000v.replay_vrf_idle import SOURCE, verify
from opennv_rosetta import ROOT, check_device, parse, translate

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
