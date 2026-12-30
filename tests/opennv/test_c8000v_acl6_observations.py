"""Validate real packet counts and compare only literal captured configuration lines."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.c8000v import replay_acl6 as replay
from opennv_rosetta import ROOT, check_device, parse, translate

BASE = Path(__file__).resolve().parents[2] / "fixtures/captures/iosxe/c8000v-acl6"


@pytest.mark.parametrize("trial", [1, 2])
def test_ethernet_controls_and_direction_changes(trial):
    d = BASE / f"trial-{trial}"
    record = json.loads((d / "provenance.json").read_bytes())
    assert record["owned_container_removed"] and record["exit_code"] == 0
    assert record["resources"]["network"] == "none" and not record["hardware_tested"]
    assert not record["startup_persistence_tested"] and not record["all_checks_matched"]
    assert record["artifact_sha256"] == {
        f.name: hashlib.sha256(f.read_bytes()).hexdigest()
        for f in d.iterdir()
        if f.name != "provenance.json"
    }
    report = replay.decode((d / "projection.txt").read_bytes())
    assert report["commands_accepted"] and report["display_matched"]
    assert report["traffic_matched"] and not report["matched"]
    policy = (d / "policy.cfg").read_text()
    assert check_device("iosxe", replay.POLICY, readback=policy).comparison == "equivalent-model"
    assert translate("iosxe", parse("iosxe", policy)) == replay.POLICY + "!\n"
    for name, state in report["stages"].items():
        traffic = state["traffic"]
        assert record["traffic"][name] == traffic
        assert traffic["ready"] and not traffic["duplicates"]
        assert traffic["received"] == (
            {"4999": 3, "5000": 0, "5050": 0, "5100": 0, "5101": 3}
            if name in {"inbound", "outbound"}
            else dict.fromkeys(replay.PORTS, 3)
        )
        for view, expected in record["configuration_views"][name].items():
            assert state[view]["matches"] == expected
            if view != "display" and expected:
                assert "\n".join([state[view]["header"], *state[view]["entries"]]) + "\n" == policy
        if trial == 2:
            assert record["ports"][name] == {"1": True, "2": True}
            assert all(s["matches"] for s in state["ports"].values())
            assert state["late"]["matches"]
        if name in {"inbound", "outbound"}:
            path = d / f"{name}.cfg"
            if name == "outbound" and trial == 1:
                assert not path.exists() and state["full"]["bindings"] == []
                continue
            (binding,) = state["full"]["bindings"]
            assert (
                path.read_text()
                == f"interface GigabitEthernet{binding['port']}\n{binding['line']}\n" + policy
            )
            src = replay.POLICY + replay.render_bindings(replay.BINDINGS[name])
            assert check_device("iosxe", src, readback=path.read_text()).passed_offline_checks
    states = report["stages"]
    if trial == 1:
        assert report["section_matched"] and not report["full_matched"]
    else:
        assert report["full_matched"] and report["late_matched"] and report["ports_matched"]
        assert not report["section_matched"]
        assert states["unbound"]["section"]["header"] is None
        assert states["unbound"]["section"]["entries"] == []


def test_message_rejection_incomplete_views_and_numeric_rewrite():
    d = BASE / "trial-2"
    commands = (d / "messages-input.cfg").read_text()
    assert commands == "ipv6 access-list EDGE-MSG\n" + "".join(
        " " + line.split("|")[-1] + "\n" for line in replay.MESSAGES.read_text().splitlines()
    )
    result = replay.decode((d / "projection.txt").read_bytes())["messages"]
    assert result["commands"] == json.loads((d / "provenance.json").read_text())["message_commands"]
    assert [k for k, v in result["commands"].items() if v != "accepted"] == ["pieces"]
    for name, numbers in [
        ("full", [10, 30, 40, 50, 70]),
        ("section", [10, 30, 40, 50, 70, 80, 90, 100, 110, 120]),
    ]:
        view = (d / f"messages-{name}.cfg").read_text()
        assert view == "ipv6 access-list EDGE-MSG\n" + "\n".join(result[name]["lines"]) + "\n"
        assert not result[name]["matches"]
        model = parse("iosxe", view)
        entries = model[ROOT]["access-lists"]["cli-acl"][0]["access-entry"]
        assert [rule["sequence"] for rule in entries] == numbers
        assert entries[1]["icmp-type-number"] == 2 and entries[1]["icmp-code"] == 0
        assert entries[2]["icmp-type"] == "port-unreachable"
        assert entries[3]["icmp-code"] == 0 and entries[3]["log-input"]
        assert parse("iosxe", translate("iosxe", model)) == model
        assert check_device("iosxe", commands, readback=view).comparison == "different"
    before = "ipv6 access-list EDGE-MSG\n deny icmp any any 1 4 sequence 40\n"
    after = "ipv6 access-list EDGE-MSG\n sequence 40 deny icmp any any port-unreachable\n"
    assert check_device("iosxe", before, readback=after).comparison == "equivalent-model"
    assert (
        check_device("iosxe", before.replace("1 4", "1"), readback=after).comparison == "different"
    )
    assert check_device("ios", before, readback=after).comparison == "different"


def test_rejected_combination_requires_review_and_remains_editable():
    text = "ipv6 access-list EDGE-MSG\n deny udp any any fragments log-input sequence 60\n"
    result = check_device("iosxe", text, readback=text)
    assert not result.passed_offline_checks and result.candidate.round_trip
    assert result.candidate.issues == ("iosxe-ipv6-udp-fragments-log-input-c8000v-review-required",)
    assert check_device("ios", text).passed_offline_checks
    for keyword in ("fragments", "log-input"):
        assert check_device("iosxe", text.replace(" " + keyword, "")).passed_offline_checks
