"""Test the fixed global AAA probe without starting QEMU or authenticating users."""

import shutil
import subprocess
from pathlib import Path

import pytest

from lab.c8000v import replay_accounting as probe

ROOT = Path(__file__).parents[2]


def successful():
    return "ROSETTA-C8000V accounting v1\n" + "".join(
        f"{i}|accepted|0|1|1\n" for i in range(1, len(probe.commands()) + 1)
    )


def test_all_status_rows_are_required_once_and_in_order():
    valid = successful()
    assert [r["input"] for r in probe.decode(valid)] == probe.commands()
    for line in valid.splitlines(keepends=True):
        for replacement in ("", line + line, "unknown\n"):
            with pytest.raises(ValueError):
                probe.decode(valid.replace(line, replacement))
    for replacement in ("2|rejected|0|1|1", "2|accepted|1|1|1", "02|accepted|0|1|1"):
        with pytest.raises(ValueError):
            probe.decode(valid.replace("2|accepted|0|1|1", replacement))


def test_one_or_no_matches_do_not_equal_two_matches():
    raw = successful().replace("2|accepted|0|1|1\n", "2|accepted|0|1|0\n", 1)
    row = probe.decode(raw)[1]
    assert row["first"] and not row["second"]
    raw = raw.replace("2|accepted|0|1|0", "2|rejected|0|0|0")
    assert probe.decode(raw)[1]["status"] == "rejected"
    with pytest.raises(ValueError):
        probe.decode(raw.replace("1|accepted|0|1|1", "1|accepted|0|0|0", 1))


@pytest.mark.skipif(not shutil.which("tclsh"), reason="Optional Tcl replay")
def test_fixed_probe_dispatches_only_literal_input(tmp_path):
    fixture = tmp_path / "out.txt"
    script = r"""
source run-c8000v-te.exp
source run-c8000v-accounting.exp
set capture $env(OUT)
set issued {}
proc checked_command {args} {}
proc eogre_settle {args} {}
proc fixed_read {step label ports} {
    global te_allow
    if {$step eq "baseline"} {return {one two three}}
    return [array names te_allow]
}
proc handoff_command {cmd id before after} {
    global issued
    lappend issued $cmd
    return {accepted prompt}
}
accounting_run
puts [join $issued "\n"]
"""
    proc = subprocess.run(
        ["tclsh"],
        cwd=ROOT / "lab/c8000v",
        env={"OUT": str(fixture)},
        input=script,
        capture_output=True,
        text=True,
        timeout=8,
        check=True,
    )
    assert proc.stdout.splitlines() == probe.commands()
    assert fixture.read_text() == successful()
