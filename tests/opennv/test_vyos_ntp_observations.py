"""Replay committed VyOS NTP changes independently of the guest runner."""

import hashlib
import json
import shlex
from pathlib import Path

import pytest

from lab.vyos.ntp_review import report
from opennv_rosetta import ConfigError, check_device, parse, translate
from opennv_rosetta.references import check_references
from opennv_rosetta.vyos_paths import require_valid
from opennv_rosetta.vyos_tree import render

ROOT = Path(__file__).parents[2]
CAPTURES = ROOT / "fixtures/captures/vyos/ntp-review"


def _capture(plan):
    return json.loads((CAPTURES / (plan + ".json")).read_text())


def _raw(plan, capture):
    """Reconstruct the allowed observation stream to exercise the private export boundary."""
    rows = []

    def read(tag, number):
        snapshot = capture["snapshots"][number]
        rows.append("begin\t" + tag)
        rows.extend("row\t" + row for row in snapshot["native"].splitlines())
        rows.extend("chrony\t" + row for row in snapshot["chrony"])
        rows.append("active\t" + str(int(snapshot["active"])))
        if plan == "recovery":
            info = snapshot["health"]
            keys = ("tracking_reply", "daemon_unreachable", "hardware_timestamp_error")
            rows.append(
                "\t".join(
                    ["health", info["state"], info["result"], *[str(int(info[k])) for k in keys]]
                )
            )
        rows.append("end\t" + tag)

    read("baseline", capture["baseline"])
    for row in capture["stages"]:
        name = row["name"]
        first, last = report.PLANS[plan].STAGES[name]
        rows.extend(f"set\t{name}\t{i}\tprompt" for i in range(first, last + 1))
        for field in ("reason", "commit"):
            rows.append(f"{field}\t{name}\t{row[field]}")
        for index, key in enumerate(("first", "repeat"), 1):
            read(f"{name}-{index}", row[key])
    return "\n".join(rows) + "\n"


@pytest.mark.parametrize("plan", ["settings", "recovery"])
def test_export_preserves_both_views_and_excludes_unexpected_input(plan):
    saved = _capture(plan)
    text = _raw(plan, saved)
    assert report.export(plan, text) == saved
    bad = [
        text.replace("time1.vyos.net", "unexpected.example.org", 1),
        text.replace("hwtimestamp eth0", "hwtimestamp eth0 unknown", 1),
        text.replace("active\t1", "active\t2", 1),
        text.replace("begin\tbaseline", "begin\tbaseline\nrow\tunframed", 1),
        text.replace("end\tbaseline", "", 1),
        text + "extra\n",
    ]
    if plan == "recovery":
        bad.append(text.replace("health\tactive", "health\tunclassified", 1))
    for candidate in bad:
        with pytest.raises(ValueError, match="Unexpected VyOS NTP observation"):
            report.export(plan, candidate)


@pytest.mark.parametrize("plan", ["settings", "recovery"])
def test_every_read_reproduces_the_committed_changes_or_the_previous_config(plan):
    capture = _capture(plan)
    module = report.PLANS[plan]
    commands = module.inputs()
    snapshots = capture["snapshots"]
    assert capture["input_sha256"] == module.DIGEST
    assert [s["name"] for s in capture["stages"]] == list(module.STAGES)
    assert snapshots[capture["baseline"]]["native"].splitlines() == report.DEFAULTS
    expected = {tuple(shlex.split(line)) for line in report.DEFAULTS}
    rejected = {
        "missing-transport": "transport",
        "rx-ntp": "hardware",
        "rx-ptp": "hardware",
        "rx-all": "hardware",
    }
    for stage in capture["stages"]:
        name = stage["name"]
        first, last = module.STAGES[name]
        if name in rejected:
            assert stage["commit"] == "diagnostic" and stage["reason"] == rejected[name]
        else:
            assert stage["commit"] == "prompt" and stage["reason"] == "unspecified"
            for cmd in commands[first : last + 1]:
                if cmd == "delete service ntp timestamp" or "receive-filter" in cmd:
                    expected = {tokens for tokens in expected if tokens[3] != "timestamp"}
                if cmd.startswith("set "):
                    expected.add(tuple(shlex.split(cmd)))
        for key in ("first", "repeat"):
            native = snapshots[stage[key]]["native"]
            tokens = [tuple(shlex.split(line)) for line in native.splitlines()]
            assert set(tokens) == expected and len(tokens) == len(expected)
    for snapshot in snapshots:
        native = snapshot["native"]
        assert require_valid(native).valid
        model = parse("vyos", native)
        assert parse("vyos", translate("vyos", model)) == parse("vyos", render(model)) == model


def test_chrony_settings_and_service_state_are_distinct():
    data = _capture("settings")
    directives = set()
    added = {
        "transport": {
            "ptpport 10319",
            "server 192.0.2.123 iburst prefer xleave port 10319 minpoll 4 maxpoll 8 presend 5 extfield F323",
        },
        "servers": {
            "server 2001:db8::123 iburst minpoll 6 maxpoll 10",
            "server time.example.org iburst nts minpoll 6 maxpoll 10",
            "pool pool.example.org iburst noselect minpoll 6 maxpoll 10",
        },
        "clock": {"local stratum 8", "allow 192.0.2.0/24", "allow 2001:db8:10::/64"},
        "bind": {"bindaddress 127.0.0.1", "bindacqaddress 127.0.0.1"},
        "timestamp": {"hwtimestamp eth0"},
        "rx-none": {"hwtimestamp eth0 rxfilter none"},
    }
    for stage in data["stages"]:
        if stage["name"] == "rx-none":
            directives.remove("hwtimestamp eth0")
        directives.update(added.get(stage["name"], set()))
        for key in ("first", "repeat"):
            snapshot = data["snapshots"][stage[key]]
            assert set(snapshot["chrony"]) == directives
            assert snapshot["active"] == (not any(v.startswith("hwtimestamp ") for v in directives))


def test_recovery_from_each_change_on_an_independent_boot():
    data = _capture("recovery")
    expected = {
        "eth0": ["hwtimestamp eth0"],
        "none": ["hwtimestamp eth0 rxfilter none"],
        "wildcard": ["hwtimestamp *"],
    }
    snapshots = data["snapshots"]
    for stage in data["stages"]:
        for key in ("first", "repeat"):
            item = snapshots[stage[key]]
            name = stage["name"]
            if name.startswith("remove-"):
                assert item == snapshots[data["baseline"]]
            assert item["chrony"] == expected.get(name, [])
            responding = name not in ("eth0", "none")
            assert item["active"] is responding
            assert item["health"]["tracking_reply"] is responding
            assert item["health"]["daemon_unreachable"] is not responding
            assert item["health"]["result"] == ("success" if responding else "exit-code")
            if not responding:
                candidate = check_device("vyos", item["native"]).candidate
                assert candidate.round_trip
                assert "vyos-ntp-service-health-after-commit-review-required" in candidate.issues


def test_capture_digests():
    evidence = _capture("provenance")
    for plan in report.PLANS:
        assert (
            hashlib.sha256((CAPTURES / (plan + ".json")).read_bytes()).hexdigest()
            == evidence[plan]["capture_sha256"]
        )
        assert evidence[plan]["input_sha256"] == report.PLANS[plan].DIGEST


def test_closed_world_bindings_need_addresses_on_the_right_interfaces():
    rows = json.loads((ROOT / "fixtures/research/vyos.json").read_text())
    native = next(r["native"] for r in rows if r["id"] == "vyos-ntp-vrf-bound")
    assert not check_references(parse("vyos", native))
    changed = native.replace("set service ntp vrf NTP-MGMT", "set service ntp vrf MISSING")
    assert {r.code for r in check_references(parse("vyos", changed))} == {
        "vyos-ntp-vrf",
        "vyos-ntp-interface",
        "vyos-ntp-source-interface",
        "vyos-ntp-source-address",
    }
    assert not check_references(parse("vyos", "set service ntp timestamp interface all"))
    assert (
        check_references(parse("vyos", "set service ntp timestamp interface eth0"))[0].code
        == "vyos-ntp-timestamp-interface"
    )


@pytest.mark.parametrize(
    "options",
    [
        ["timestamp interface eth0 receive-filter invalid"],
        [
            "timestamp interface eth0 receive-filter none",
            "timestamp interface eth0 receive-filter all",
        ],
        ["server time.example.org prefer"] * 2,
        ["server time.example.org", "server TIME.example.org"],
        ["server 192.0.2.999"],
        ["server bad..example.org"],
        ["server -bad.example.org"],
        ["server 192.0.2.1 minpoll 25"],
        ["server 192.0.2.1 presend 11"],
        ["server 192.0.2.1 minpoll 8", "server 192.0.2.1 maxpoll 5"],
        ["source-address 192.0.2.1", "source-address 192.0.2.2"],
        ["listen-address ::1", "listen-address 2001:db8::1"],
        ["allow-client address 192.0.2.0/24"] * 2,
        ["local-stratum 16"],
        ["leap-second hold"],
    ],
)
def test_invalid_ntp_commands_fail_closed(options):
    with pytest.raises(ConfigError):
        parse("vyos", "\n".join("set service ntp " + s for s in options))


@pytest.mark.parametrize("option", ["minpoll 24", "maxpoll 0"])
def test_single_poll_setting_that_conflicts_with_an_implicit_default_requires_review(option):
    result = check_device("vyos", "set service ntp server 192.0.2.1 " + option)
    assert result.candidate.round_trip
    assert "vyos-ntp-poll-bounds-and-defaults-review-required" in result.candidate.issues


def test_recovery_comparison_distinguishes_outages_from_transient_restart_states():
    expected = _capture("recovery")
    actual = _capture("recovery")
    snapshot = actual["snapshots"][actual["stages"][0]["first"]]
    snapshot["health"]["state"] = "failed"
    assert report.counts(actual, expected) == {"passed": 7, "failed": 0}
    snapshot["health"]["tracking_reply"] = True
    snapshot["health"]["daemon_unreachable"] = False
    assert report.counts(actual, expected) == {"passed": 6, "failed": 1}
