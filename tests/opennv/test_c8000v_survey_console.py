"""Offline Tcl harness for the bounded C8000V survey helpers."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from lab.c8000v.survey_report import POINTS, setup

ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / "lab/c8000v/run-c8000v-survey.exp"
pytestmark = pytest.mark.skipif(not shutil.which("tclsh"), reason="requires Tcl")


def run_tcl(tmp_path: Path) -> tuple[subprocess.CompletedProcess[str], Path]:
    capture = tmp_path / "survey.private"
    procedures = RUNNER.read_text(encoding="utf-8")
    harness = r"""
set capture $::env(SURVEY_CAPTURE)
set trace {}
proc checked_command {command pattern label} {
    global trace
    lappend trace "command:$command:$label"
}
proc eogre_settle {seconds label} {
    global trace
    lappend trace "settle:$seconds:$label"
}
proc handoff_command {command phase before after} {
    global trace
    lappend trace "$phase:$command"
    return [list accepted]
}
proc survey_query {kind command} {
    global trace
    lappend trace "query:$kind:$command"
    if {$kind eq "version"} {
        return "xe-17.18.5|autonomous|subscription:dna-essentials:dna-advantage"
    }
    if {$kind eq "summary"} { return "usage-heading|in-use:network-essentials" }
    if {$kind eq "boot"} { return "boot:network-essentials" }
    if {$kind eq "parameter"} { return "interface:1:both|hosts|buffer:circular|size:10" }
    if {$kind eq "status"} {
        if {[string match "show monitor capture" $command]} { return "point:LAB-CAP|status:inactive|buffer:circular|size:10" }
        if {[string match "show monitor capture ROSE2" $command]} { return "point:ROSE2|status:inactive|buffer:circular|size:5" }
        return "point:LAB-CAP|status:inactive|buffer:circular|size:10"
    }
    error "unexpected survey query $kind $command"
}
"""
    script = (
        procedures
        + harness
        + r"""
set probes [list \
    [survey_fact version " Cisco IOS XE Software, Version 17.18.05 "] \
    [survey_fact version "Smart License Subscription dna-essentials dna-advantage"] \
    [survey_fact summary "No licenses are currently in use."] \
    [survey_fact boot "license boot level network-essentials"] \
    [survey_fact parameter "Status : Inactive"] \
    [survey_fact parameter "% Invalid input detected"] \
    [survey_fact version "Processor board ID PRIVATE-CANARY-NEVER-EXPORT"] \
    [survey_fact version "Smart License Perpetual PRIVATE-CANARY-NEVER-EXPORT none"] \
    [survey_fact parameter "unsupported private diagnostic"]]
if {$probes ne {xe-17.18.5 subscription:dna-essentials:dna-advantage no-usage boot:network-essentials status:inactive diagnostic {} perpetual:unknown:none {}}} {
    error "survey_fact classifications differ: $probes"
}
survey_run
set f [open "$capture.trace" w]
puts $f [join $trace "\n"]
close $f
"""
    )
    result = subprocess.run(
        ["tclsh"],
        env={"PATH": str(Path(shutil.which("tclsh")).parent), "SURVEY_CAPTURE": str(capture)},
        input="if {[catch {\n" + script + "\n}]} {exit 1}\n",
        capture_output=True,
        text=True,
        timeout=5,
        check=False,
    )
    return result, capture


def test_survey_facts_and_run_are_bounded_and_inert(tmp_path: Path) -> None:
    result, capture = run_tcl(tmp_path)
    assert result.returncode == 0, result.stderr
    assert set(p.name for p in tmp_path.iterdir()) == {
        "survey.private",
        "survey.private.trace",
        "survey.private.points",
    }

    output = capture.read_text(encoding="utf-8")
    trace = Path(f"{capture}.trace").read_text(encoding="utf-8").splitlines()
    assert output.count("|version|") == 2
    assert output.count("|summary|") == 2
    assert output.count("|boot|") == 2
    assert "LAB-CAP|setup|accepted|accepted|accepted" in output
    assert "ROSE2|setup|accepted|accepted|accepted" in output
    assert "LAB-CAP|first-parameter|interface:1:both|hosts|buffer:circular|size:10" in output
    assert "ROSE2|second-parameter|interface:1:both|hosts|buffer:circular|size:10" in output
    assert output.count("-status|point:LAB-CAP|status:inactive|buffer:circular|size:10") == 2
    assert output.count("-status|point:ROSE2|status:inactive|buffer:circular|size:5") == 2
    assert output.count("|cleanup|accepted") == 2
    assert output.count("|after|point:LAB-CAP|status:inactive") == 2
    assert "Active" not in output and "start" not in "\n".join(trace).lower()
    assert "account" not in output.lower() and "serial" not in output.lower()
    assert "private" not in output.lower()

    assert trace[:3] == [
        "command:end:leave survey setup",
        "command:terminal length 0:disable pagination",
        "command:terminal width 200:avoid line wrapping",
    ]
    expected = ["settle:30:survey"]
    for name in POINTS:
        expected.extend(f"survey:{line}" for line in setup(name).splitlines())
        expected.extend(
            [
                f"query:parameter:show monitor capture {name} parameter",
                f"query:status:show monitor capture {name}",
            ]
            * 2
        )
        expected.extend([f"cleanup:no monitor capture {name}", "query:status:show monitor capture"])
    expected.extend(
        [
            "query:version:show version | include Cisco IOS XE Software|Technology Package License|Perpetual|Subscription|Router operating mode|License Level|Next reload license",
            "query:summary:show license summary | include License Usage|IN USE|No licenses",
            "query:boot:show running-config | include ^license boot level",
        ]
        * 2
    )
    assert trace[3:] == expected
    assert Path(f"{capture}.points").read_text().splitlines() == output.splitlines()[6:]
    assert "PRIVATE-CANARY-NEVER-EXPORT" not in result.stdout + result.stderr


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Expect")
def test_reader_handles_control_sequences_and_ignores_console_identifiers(tmp_path):
    # A real pseudoterminal exercises the read loop, including split lines
    # and an erase-to-end-of-line sequence adjacent to the EXEC prompt.
    peer = tmp_path / "fake-console.sh"
    peer.write_text(r"""#!/bin/sh
read -r query
printf 'Private serial number not-for-logs\n'
printf 'Technology Package License Information:\n'
printf 'Smart License Perpetual network-essentials   network-advantage\n'
printf 'Smart License Subscription dna-essentials   dna-advantage\n'
printf '\033[K ROSETTA-C8000V#\033[0m'
read -r query
printf 'Status Information for Capture LAB-CAP\nInterface: GigabitEthernet1, Direction: both\n'
printf 'Status : Inactive\nBuffer Type: CIRCULAR\nBuffer Size (in MB): 10\n'
printf 'ROSETTA-C8000V#'
read -r query
""")
    script = tmp_path / "test.exp"
    script.write_text(r"""
source [lindex $argv 0]
log_user 0
set readback_timeout_seconds 2
set terms_prompt_pattern {TERMS-RESPONSE}
proc set_stage_timeout {stage budget desc} {set ::timeout $budget}
proc qemu_failure {stage} {exit 3}
spawn -noecho sh [lindex $argv 1]
puts [survey_query version {show version}]
puts [survey_query status {show monitor capture LAB-CAP}]
exit 0
""")
    result = subprocess.run(
        ["expect", "-f", str(script), str(RUNNER), str(peer)],
        text=True,
        capture_output=True,
        timeout=8,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        "package-heading|perpetual:network-essentials:network-advantage|subscription:dna-essentials:dna-advantage",
        "point:LAB-CAP|interface:1:both|status:inactive|buffer:circular|size:10",
    ]
    assert "not-for-logs" not in result.stderr
