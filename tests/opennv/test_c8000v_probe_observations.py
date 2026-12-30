"""Replay the focused 17.18.05 reads offline, keeping different views separate."""

import json
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate

REPO = Path(__file__).resolve().parents[2]
TRIAL = REPO / "fixtures/captures/iosxe/c8000v-probe/trial-1"
PLAN = (REPO / "lab/c8000v/probe.psv").read_text().splitlines()
PHASES = ("before", "apply-1", "apply-2", "change-1", "change-2")
VIEWS = ("normal", "defaults", "port1", "port2", "console", "acl", "acl-display")


@pytest.fixture(scope="module")
def observations():
    data = (TRIAL / "projection.txt").read_bytes()
    assert (
        sha256(data).hexdigest()
        == "2e202f71c21a58b5bd2e907991142b41241cc62ab5d892f4c8ebf811be53de14"
    )
    responses = defaultdict(list)
    records = iter(data.decode("ascii").splitlines())
    pending = next(records)
    for phase in PHASES:
        if phase.endswith("-1"):
            for row in PLAN:
                step, key, _, _ = row.split("|")
                if step == phase[:-2]:
                    assert pending == f"cmd|{key}|accepted"
                    pending = next(records)
        for view in VIEWS[:-1] if phase == "before" else VIEWS:
            assert pending == f"read|{phase}|{view}|ok"
            pending = next(records, "")
            while pending.startswith("seen|"):
                _, snapshot, name, parent, line = pending.split("|")
                assert (snapshot, name) == (phase, view)
                responses[phase, view].append((parent, line))
                pending = next(records, "")
    assert pending == "" and next(records, None) is None
    return responses


def test_trial_links():
    info = json.loads((TRIAL / "provenance.json").read_bytes())
    assert info["owned_container_removed"] and info["exit_code"] == 0
    assert (info["command_count"], info["query_count"]) == (len(PLAN), 34)
    assert set(info["artifact_sha256"]) == {
        "projection.txt",
        "apply.cfg",
        "change.cfg",
        "acl-display.txt",
    }
    for name, digest in info["artifact_sha256"].items():
        assert sha256((TRIAL / name).read_bytes()).hexdigest() == digest
    assert (
        sha256((REPO / info["candidate"]).read_bytes()).hexdigest()
        == info["runner_sha256"][info["candidate"]]
    )


@pytest.mark.parametrize(
    "stage,timeout,interval,lifetime",
    [("apply", 45, (120, 40), 600), ("change", 60, (150, 50), 601)],
)
def test_repeated_ordinary_selections(observations, stage, timeout, interval, lifetime):
    lines = []
    for view in ("normal", "port1", "port2", "console", "acl"):
        parent = ""
        for header, command in observations[stage + "-1", view]:
            if (header, command) not in observations[stage + "-2", view]:
                continue
            if header != parent:
                lines.append(header)
                parent = header
            lines.append(command)
        if parent:
            lines.append("!")
    text = (TRIAL / f"{stage}.cfg").read_text()
    assert text == "\n".join(lines) + "\n"
    doc = parse("iosxe", text)
    assert parse("iosxe", translate("iosxe", doc)) == doc
    device = doc[ROOT]
    assert device["system"]["config"] == {"iosxe-ssh-timeout-seconds": timeout}
    wan, mgmt = (row["config"] for row in device["interfaces"]["interface"])
    assert wan["name"] == "GigabitEthernet1"
    assert wan["address"] == ["192.0.2.2/24", "2001:db8:30::2/64"]
    assert wan["neighbor-discovery"] == {
        "router-lifetime-s": lifetime,
        "max-interval-s": interval[0],
        "min-interval-s": interval[1],
    }
    assert wan["gateway-group"] == [
        {
            "protocol": "vrrp",
            "group-id": 1,
            "family": "ipv4",
            "profile": "iosxe",
            "ipv4-address": "192.0.2.1",
        }
    ]
    assert mgmt == {"name": "GigabitEthernet2", "vrf": "Mgmt-vrf", "address": ["198.51.100.10/24"]}
    if stage == "apply":
        assert "enabled" not in wan and "console" not in device
    else:
        assert wan["enabled"] is False
        assert device["console"]["line"] == [
            {"name": "console:0", "exec-timeout-minutes": 5, "exec-timeout-seconds": 30}
        ]


def test_defaults_and_intermittent_lines_are_not_promoted(observations):
    assert observations["before", "port1"] == [("interface GigabitEthernet1", " shutdown")]
    assert ("", "ip ssh time-out 120") in observations["before", "defaults"]
    for phase in PHASES:
        assert ("", "ip ssh version 2") in observations[phase, "defaults"]
        assert ("", "ip ssh version 2") not in observations[phase, "normal"]
        if phase != "before":
            assert ("", "ip routing") in observations[phase, "defaults"]
            assert ("", "ip routing") not in observations[phase, "normal"]
    assert observations["apply-1", "console"] == []
    assert observations["apply-2", "console"] == [("line con 0", " exec-timeout 15 30")]


def test_acl_operational_view_preserves_rule_order_without_claiming_config(observations):
    text = (TRIAL / "acl-display.txt").read_text()
    header, *entries = text.splitlines()
    assert header == "IPv6 access list LAB6"
    for phase in PHASES[1:]:
        assert observations[phase, "acl"] == []
        assert observations[phase, "acl-display"] == [(header, row) for row in entries]
    with pytest.raises(ConfigError):
        parse("iosxe", text)
    requested = [row.split("|")[-1] for row in PLAN if "|ipv6 access-list LAB6|" in row]
    assert [entry.strip().lower() for entry in entries] == requested
    config = "ipv6 access-list LAB6\n" + "".join(" " + line.strip() + "\n" for line in entries)
    doc = parse("iosxe", config)
    assert parse("iosxe", translate("iosxe", doc)) == doc
    rules = doc[ROOT]["access-lists"]["cli-acl"][0]["access-entry"]
    assert [(r["sequence"], r["action"]) for r in rules] == [(10, "deny"), (30, "permit")]
    assert rules[0]["destination-port"] == {"operator": "range", "first": 5000, "last": 5100}


def test_console_short_header_keeps_the_same_line_identity():
    short = "line con 0\n exec-timeout 5 30\n"
    full = short.replace("con 0", "console 0")
    assert translate("iosxe", parse("iosxe", short)) == full
    for source in (short + full, short.replace("con 0", "con 1"), short.replace("con 0", "co 0")):
        with pytest.raises(ConfigError):
            parse("iosxe", source)
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", short)
