"""Replay three isolated SONiC trials and keep the startup mismatch visible."""

import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

from lab.sonic.bgp_filters import guest, report, run
from lab.sonic.bgp_startup import replay, supervised
from opennv_rosetta import ConfigError, check_device, cli, parse
from opennv_rosetta.sonic_bgp_active import compare_active

ROOT = Path(__file__).parents[2]
EXAMPLES = ROOT / "examples"
CAPTURES = ROOT / "fixtures/captures/sonic/bgp-startup"


def read(name):
    folder = CAPTURES / name
    manifest = json.loads((folder / "provenance.json").read_bytes())
    raw = (folder / "trial.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == manifest["artifacts"]["trial.json"]
    data = json.loads(raw)
    assert data["build"] == run.PIN["build_label"]
    assert data["image_config_id"] == run.IMAGE
    assert data["source_revision"] == run.PIN["source_revision"]
    assert data["input_sha256"] == run.digest(run.EXAMPLE.read_text())
    pinned = manifest["runner_sha256"]
    if name == "supervised":
        assert data["probe_sha256"] == pinned["lab/sonic/bgp_startup/probe.py"]
    else:
        assert data["guest_sha256"] == pinned["lab/sonic/bgp_startup/replay_guest.py"]
        assert data["traffic_sha256"] == pinned["lab/sonic/bgp_startup/traffic.py"]
        assert data["base_sha256"] == pinned["lab/sonic/bgp_filters/guest.py"]
        assert data["peer_sha256"] == run.digest(report.archived_peer(manifest))
    return data


def test_independent_guests_do_not_overlap():
    trials = [read(name) for name in ("supervised", "routing", "export-hold")]
    times = [
        datetime.fromisoformat(trial[key])
        for trial in trials
        for key in ("started_utc", "finished_utc")
    ]
    assert times == sorted(set(times))


def test_stock_supervisor_kept_all_tables_but_never_loaded_the_filters_in_either_sample():
    capture = read("supervised")
    assert capture["removed"] is True
    assert not supervised.restored(capture)
    raw = run.candidate()
    assert list(capture["stages"]) == ["initial", "restart"]
    for phase, result in capture["stages"].items():
        assert result["phase"] == "observed"
        assert result["registered"] == ["bgpcfgd"]
        assert (
            result["supervisor_sha256"]
            == "d48759e265334e8808fbaa29c4a77e376d7a5a70348cfc9ca50abefa5c69ff59"
        )
        assert len(result["samples"]) == 2
        for sample in result["samples"]:
            assert sample["services"] == {
                "bgpcfgd": "RUNNING",
                "bgpd": "RUNNING",
                "mgmtd": "RUNNING",
                "start.sh": "EXITED",
                "staticd": "RUNNING",
                "zebra": "RUNNING",
            }
            assert sample["metadata_matches"] == (phase == "restart")
            assert sample["matching_tables"] == (
                sorted(json.loads(raw)) if phase == "restart" else []
            )
            assert (
                not sample["complete_match"]
                and sample["active"] == []
                and sample["other_policy_lines"] == 0
            )
            assert not compare_active(parse("sonic", raw), "\n".join(sample["active"]))["matched"]
    check = check_device("sonic", raw, readback=raw)
    assert "sonic-bgp-filter-restore-and-running-policy-review-required" in check.candidate.issues
    assert not check.passed_offline_checks


@pytest.mark.parametrize("name", ["routing", "export-hold"])
def test_cold_replay_notifications_peer_withdrawals_and_packet_delivery(name):
    trial = read(name)
    held = name == "export-hold"
    args = replay.inputs(held)
    observed = trial["result"]
    assert (
        observed["phase"] == "complete" and "error" not in observed and "peer_error" not in observed
    )
    assert observed["database"] == {
        "DEVICE_METADATA": {
            "localhost": {
                "docker_routing_config_mode": "unified",
                "frr_mgmt_framework_config": "true",
                "use_template_render_for_restore": "false",
            }
        },
        **json.loads(args[4]),
    }
    assert observed["daemons"] == ["bfdd", "bgpd", "mgmtd", "ospfd", "pimd", "staticd", "zebra"]
    assert observed["baseline"] == [] and observed["active"] == guest.EXPECTED_ACTIVE
    assert observed["router_ids"] == ["192.0.2.109", "192.0.2.101"]
    assert observed["peer_events"] == report.EVENTS
    states = dict(report.STATES)
    if held:
        assert trial["hold_sha256"] == run.digest(args[-1])
        states["removed"] = "1011"
        assert observed["live_rules"]["release"] == observed["active"]
        before = (EXAMPLES / "sonic-bgp-filters.active.txt").read_text().splitlines()
        after = (EXAMPLES / "sonic-bgp-hold-exports.active.txt").read_text().splitlines()
        assert before == observed["active"] and after == observed["live_rules"]["hold"]
        assert compare_active(parse("sonic", args[-1]), "\n".join(after))["matched"]
        assert not compare_active(parse("sonic", args[4]), "\n".join(after))["matched"]
    else:
        assert "live_rules" not in observed and "hold_sha256" not in trial
    assert observed["routes"] == {stage: {"4": bits, "6": bits} for stage, bits in states.items()}
    assert observed["traffic"] == {
        stage: {version: {"control": 8, "allowed": count, "blocked": 0} for version in ("4", "6")}
        for stage, count in (("before", 0), ("advertised", 8), ("withdrawn", 0), ("restored", 8))
    }


@pytest.mark.parametrize(
    "change",
    [
        "no-rules",
        "wrong-order",
        "wrong-direction",
        "extra-action",
        "wrong-length",
        "missing-boundary",
        "duplicate",
        "wrong-family",
    ],
)
def test_active_filter_check_fails_closed(change):
    text = (EXAMPLES / "sonic-bgp-filters.active.txt").read_text()
    if change == "no-rules":
        text = ""
    elif change == "wrong-order":
        rows = text.splitlines()
        rows[6:10] = rows[8:10] + rows[6:8]
        text = "\n".join(rows)
    elif change == "wrong-direction":
        text = text.replace("TO-PARTNER-V6 out", "TO-PARTNER-V6 in")
    elif change == "extra-action":
        text = text.replace(
            "match ip address prefix-list LOCAL",
            "match ip address prefix-list LOCAL\n set metric 12",
        )
    elif change == "wrong-length":
        text = text.replace("ge 25 le 26", "ge 25 le 27")
    elif change == "missing-boundary":
        text = text.replace("exit-address-family", "", 1)
    elif change == "duplicate":
        text += text.splitlines()[0] + "\n"
    else:
        text = text.replace("address-family ipv6 unicast", "address-family ipv4 unicast")
    assert not compare_active(parse("sonic", run.EXAMPLE.read_text()), text)["matched"]


def test_optional_active_extract_gates_cli_and_keeps_input_private(tmp_path, monkeypatch, capsys):
    path = tmp_path / "active"
    args = [
        "rosetta",
        "check-bgp-filters",
        "sonic",
        str(run.EXAMPLE),
        "--routes",
        str(EXAMPLES / "bgp-routes-ipv4.json"),
        "--sonic-active",
        str(path),
    ]
    monkeypatch.setattr(sys, "argv", args)
    text = (EXAMPLES / "sonic-bgp-filters.active.txt").read_text()
    path.write_text("\n".join("   " + s for s in text.splitlines()))
    cli.main()
    result = json.loads(capsys.readouterr().out)
    assert result["passed"] and result["sonic-active"] == {
        "matched": True,
        "expected-lines": 32,
        "observed-lines": 32,
    }
    for bad in ("", text + "private-identifier\n"):
        path.write_text(bad)
        with pytest.raises(SystemExit) as error:
            cli.main()
        assert error.value.code == 1
        output = capsys.readouterr().out
        assert "private-identifier" not in output
        data = json.loads(output)
        assert not data["passed"] and not data["sonic-active"]["matched"]
        assert all(row["expected"] == row["actual"] for row in data["routes"])
    args[2:4] = ["iosxe", str(EXAMPLES / "iosxe-bgp-filters.cfg")]
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 2


def test_replay_comparison_rejects_unmodeled_peering_attributes():
    tables = json.loads(run.EXAMPLE.read_bytes())
    tables["BGP_NEIGHBOR"]["default|192.0.2.102"]["name"] = "example"
    with pytest.raises(ConfigError):
        compare_active(parse("sonic", json.dumps(tables)), "")


def test_supervised_exit_check_requires_both_observations_and_the_actual_rules():
    capture = read("supervised")
    first, second = capture["stages"]["restart"]["samples"]
    for row in (first, second):
        row["active"] = guest.EXPECTED_ACTIVE.copy()
        row["complete_match"] = True
    assert supervised.restored(capture)
    first["active"].pop()
    assert not supervised.restored(capture)
    first["active"] = guest.EXPECTED_ACTIVE.copy()
    second["matching_tables"].pop()
    assert not supervised.restored(capture)


def test_live_hold_examples_validate_both_directions_and_families(monkeypatch, capsys):
    argv = [
        "rosetta",
        "check-bgp-filters",
        "sonic",
        str(replay.HOLD),
        "--routes",
        str(EXAMPLES / "bgp-routes-export-hold.json"),
        "--sonic-active",
        str(EXAMPLES / "sonic-bgp-hold-exports.active.txt"),
    ]
    monkeypatch.setattr(sys, "argv", argv)
    cli.main()
    result = json.loads(capsys.readouterr().out)
    assert result["passed"] and result["sonic-active"]["matched"]
    assert [row["actual"] for row in result["routes"]] == ["permit", "deny", "deny", "deny"] * 2
    assert [row["statement"] for row in result["routes"]] == ["20", "10", "5", None] * 2
    argv[3] = str(run.EXAMPLE)
    argv[-1] = str(EXAMPLES / "sonic-bgp-filters.active.txt")
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 1
    result = json.loads(capsys.readouterr().out)
    assert not result["passed"] and result["sonic-active"]["matched"]
