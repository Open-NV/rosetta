"""Run the actual IOS XE phase driver against a private, scripted collector."""

import os
import shutil
import subprocess
import sys

import pytest

from lab.c8000v import alert_peer, replay_edge
from opennv_rosetta import ROOT, parse, translate

DRIVER = r"""
source run-c8000v-full-readback.exp
source run-c8000v-alerts.exp
rename after real_after
proc after {ms} {}
proc set_stage_timeout {stage seconds description} {}
rename open real_open
proc open {cmd mode} {
    if {$cmd ne "|timeout 900 python3 -I /lab/alert_peer.py --observe 2>@stderr"} {
        error "unexpected collector"
    }
    return [real_open [list | $::env(TEST_PYTHON) -I $::env(TEST_PEER)] $mode]
}
set state up
set negations {}
proc checked_command {cmd prompt desc} {
    if {$cmd eq "interface GigabitEthernet1"} {
        set ::negations {}
        puts $cmd
    } elseif {[regexp {^(no )?(snmp trap|logging event) link-status$} $cmd]} {
        puts " $cmd"
        if {[string match "no *" $cmd]} { lappend ::negations " $cmd" }
    } elseif {[string match "ping *" $cmd]} {
        set ::state [expr {$::state eq "up" ? "down" : "up"}]
    }
}
proc alert_query {cmd} {
    if {$cmd eq "show snmp mib ifmib ifindex"} {
        if {$::scenario eq "wrong-index"} { return "GigabitEthernet10: Ifindex = 1" }
        return "GigabitEthernet1: Ifindex = 1"
    }
    if {[string match "show interfaces *" $cmd]} {
        if {$::scenario eq "wrong-state"} {return "GigabitEthernet1 is up, line protocol is up"}
        return "GigabitEthernet1 is $::state, line protocol is $::state"
    }
    if {$::scenario eq "wrong-port"} { return "\ninterface GigabitEthernet11\n ip nat inside\n" }
    set commands [join $::negations "\r\n"]
    if {$::scenario eq "missing-override"} { set commands "" }
    return "\r\ninterface GigabitEthernet1\r\n ip nat inside\r\n$commands\r\n"
}
if {[catch {alert_trial}]} {exit 2}
exit 0
"""

PEER = r"""
assert len(input()) == 20
assert input() == "1"
print("ready", flush=True)
for flags in ("before 1 1", "snmp-off 0 1", "logging-off 1 0", "both-off 0 0", "restored 1 1"):
    assert input() == flags
    for direction in ("down", "up"):
        print("probe\ncheck", flush=True)
        assert input() == "confirmed " + direction
        print("recorded", flush=True)
print("finished", flush=True)
"""


@pytest.mark.skipif(not shutil.which("tclsh"), reason="requires Tcl")
@pytest.mark.parametrize(
    "scenario", ["valid", "wrong-index", "wrong-state", "wrong-port", "missing-override"]
)
def test_console_drives_exact_port_and_verifies_readback(tmp_path, scenario):
    collector = tmp_path / "collector.py"
    collector.write_text(PEER)
    result = subprocess.run(
        ["tclsh"],
        cwd=replay_edge.SOURCE.parent,
        input=f"set scenario {scenario}\n" + DRIVER,
        env={**os.environ, "TEST_PYTHON": sys.executable, "TEST_PEER": str(collector)},
        timeout=10,
        text=True,
        capture_output=True,
    )
    if scenario != "valid":
        assert result.returncode == 1
        return
    assert result.returncode == 0, result.stderr
    lines = result.stdout.splitlines()
    assert len(lines) == 3 * len(alert_peer.PHASES)
    for i, (snmp, logging) in enumerate(alert_peer.PHASES.values()):
        config = "\n".join(lines[i * 3 : i * 3 + 3]) + "\n"
        model = parse("iosxe", config)
        assert parse("iosxe", translate("iosxe", model)) == model
        assert model[ROOT]["interface-logging"]["interface"] == [
            {
                "name": "GigabitEthernet1",
                "snmp-link-status": "enabled" if snmp else "disabled",
                "link-status": "enabled" if logging else "disabled",
            }
        ]
