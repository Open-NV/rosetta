"""Replay the actual serial phase sequence without a live router."""

import shutil
import subprocess
from pathlib import Path

import pytest

from lab.c8000v.replay_cdp_wire import counts, replay


@pytest.fixture
def data(tmp_path):
    if not shutil.which("tclsh"):
        pytest.skip("Tcl is required for the serial plan dry run")
    root = Path(__file__).parents[2] / "lab/c8000v"
    shutil.copy(root / "cdp-filter.psv", tmp_path)
    script = tmp_path / "offline.tcl"
    script.write_text(
        (root / "run-c8000v-cdp-filter.exp").read_text()
        + "\n"
        + (root / "run-c8000v-cdp-wire.exp")
        .read_text()
        .replace("after 8000", "after 0")
        .replace("after 25000", "after 0")
        + r"""
set capture wire.psv
set cdp_prompt_name Router
set mode ""
proc checked_command {command prompt label} {
    global mode
    switch -exact -- $command {
        end {set mode ""}
        "configure terminal" - exit {set mode config}
        "cdp tlv-list LAB-GLOBAL" - "cdp tlv-list LAB-EDGE" {set mode config-tlv-list}
        "interface GigabitEthernet1" - "interface GigabitEthernet2" {set mode config-if}
    }
    set full $::cdp_prompt_name
    if {$mode ne ""} {append full "($mode)"}
    append full "#"
    if {![regexp $prompt $full]} {error "mode mismatch $label"}
}
proc cdp_filter_probe {phase command before enters expected} {
    global mode
    if {$mode ne $before || $mode ne $expected} {error "unexpected mode"}
    if {[string match "no *" $command] != ($phase in {inherit restored})} {error "wrong action"}
    return accepted
}
proc cdp_filter_readback {phase} {
    global current
    set current $phase
    return {interface}
}
proc exec {args} {
    global current
    switch $current {
        baseline - restored {return "4 4 4 4 3 3 3 3"}
        global - inherit {return "4 0 4 0 3 0 3 0"}
        override {return "4 4 0 4 3 0 3 0"}
    }
}
cdp_wire_run
"""
    )
    subprocess.run(["tclsh", script.name], cwd=tmp_path, timeout=5, check=True)
    assert (tmp_path / "wire-status.txt").read_text() == "complete\n"
    return (tmp_path / "wire.psv").read_bytes()


def test_program_and_independent_link_checks(data):
    assert counts(replay(data)) == (5, 5)
    for wrong in [b"0 0 0 0 3 0 3 0", b"4 0 4 0 3 0 3 0", b"4 4 0 4 3 3 0 3"]:
        assert counts(replay(data.replace(b"4 4 0 4 3 0 3 0", wrong))) == (4, 5)
    assert counts(replay(data.replace(b"override|accepted", b"override|error"))) == (4, 5)


def test_observations_fail_closed(data):
    for bad in [
        data[:-1],
        data + b"extra\n",
        data.replace(b"4 4 0 4", b"3 4 0 4"),
        data.replace(b"4 4 0 4", b"104 4 0 4"),
        data.replace(b"read|baseline", b"read|global"),
    ]:
        with pytest.raises(ValueError):
            replay(bad)


def test_wire_predictions_match_configured_per_port_lists():
    import json

    from lab.c8000v.replay_cdp_wire import EXPECTED
    from opennv_rosetta import ROOT, parse, translate
    from opennv_rosetta.cdp import selected_filter

    root = Path(__file__).parents[2]
    commands = (root / "lab/c8000v/cdp-filter.psv").read_text().splitlines()
    cases = {
        case["id"]: case["native"]
        for case in json.loads((root / "fixtures/research/iosxe.json").read_bytes())
    }
    for phase, expected in EXPECTED.items():
        state = "global" if phase == "inherit" else phase
        raw = cases["iosxe-cdp-filter-wire-" + state]
        model = parse("iosxe", raw)
        assert parse("ios", translate("ios", model)) == model
        config = model[ROOT]["system"]["config"]
        assert (config["cdp-enabled"], config["cdp-version"], config["cdp-timer"]) == (True, 2, 5)
        ports = model[ROOT]["interfaces"]["interface"]
        assert len(ports) == 2 and all(row["config"]["cdp-enabled"] for row in ports)
        if phase != "baseline":
            for line in commands:
                key, cmd = line.split("|")
                if key.endswith("-exit") or key.endswith("-apply"):
                    continue
                assert cmd in raw
        for index, fields in enumerate(expected, 1):
            choice = selected_filter(model, f"GigabitEthernet{index}") or {}
            blocked = choice.get("blocked-tlv", [])
            assert (
                tuple(
                    int(member not in blocked) for member in ("capability", "version", "platform")
                )
                == fields
            )


def test_verified_two_link_observations_match_scoped_commands(tmp_path):
    import hashlib
    import json

    from lab.batch import Job, case_counts
    from lab.c8000v.replay_cdp_filter import select_readback

    fixtures = Path(__file__).parents[2] / "fixtures"
    folder = fixtures / "captures/iosxe/c8000v-cdp-filter"
    previous = json.loads((folder / "trial-3/provenance.json").read_bytes())
    assert previous["outcome"] == "timeout" and previous["trial"]["exit_code"] != 0
    assert not (folder / "trial-3/projection.psv").exists()
    data = (folder / "trial-4/projection.psv").read_bytes()
    meta = json.loads((folder / "trial-4/provenance.json").read_bytes())
    assert meta["capture_sha256"] == hashlib.sha256(data).hexdigest()
    assert meta["network"] == "none" and meta["removed"]
    report = replay(data)
    assert counts(report) == (5, 5)
    assert sum(link[0] for stage in report.values() for link in stage["links"]) == 48
    assert report["override"]["links"] == [[4, 4, 0, 4], [5, 0, 5, 0]]
    cases = {
        case["id"]: case["native"]
        for case in json.loads((fixtures / "research/iosxe.json").read_bytes())
    }
    for phase, stage in report.items():
        raw = cases[meta["source_fixtures"][phase]]
        assert set(select_readback(raw)) == set(stage["read"])
    (tmp_path / "captures").mkdir()
    (tmp_path / "captures/c8000v-cdp-wire.psv").write_bytes(data)
    assert case_counts(Job("c8000v", ("cdp-wire",)), tmp_path) == {"passed": 5, "failed": 0}
