"""Offline tests for the fixed interface PAT, BGP and notification lab."""

import shutil
import subprocess

import pytest

from lab.c8000v.replay import INPUT, OUTPUT
from lab.c8000v.replay_edge import SOURCE, verify
from opennv_rosetta import ROOT, ConfigError, parse

LINES = SOURCE.read_text().splitlines()
COMMANDS = ["exit" if line == "!" else line.strip() for line in LINES]
HEADER = "\n".join(
    [
        INPUT,
        "configure terminal",
        "no logging console",
        *COMMANDS,
        "end",
        "terminal length 0",
        OUTPUT,
        "",
    ]
)
BODY = "\n".join(line for line in LINES if line not in ("!", " no shutdown")) + "\n"


def test_selected_settings_stay_with_their_interface_and_peer():
    raw = verify((HEADER + BODY).encode())
    device = parse("iosxe", raw)[ROOT]
    (mapping,) = device["nat44"]["dynamic-mapping"]
    assert mapping["interface"] == "GigabitEthernet2" and mapping["overload"]
    (partner, other) = device["routing"]["bgp"]["neighbor"]
    assert partner["config"]["peer-controls"]["route-map-in"] == "LAB-IN"
    assert "peer-controls" not in other["config"]
    assert "no shutdown" not in raw
    assert len(raw.splitlines()) == 24


@pytest.mark.parametrize(
    "capture",
    [
        HEADER + BODY.replace("ip nat inside\n", "ip nat outside\n"),
        HEADER
        + BODY.replace(
            "interface GigabitEthernet2 overload", "interface GigabitEthernet1 overload"
        ),
        HEADER
        + BODY.replace(" no snmp trap link-status\n", "").replace(
            " no logging event link-status\n",
            " no logging event link-status\n no snmp trap link-status\n",
        ),
        HEADER + BODY.replace("LAB-IN in", "LAB-IN out"),
        HEADER + BODY.replace("neighbor 198.51.100.2 route-map", "neighbor 198.51.100.3 route-map"),
        HEADER + BODY.replace(" no logging event link-status\n", ""),
        HEADER + BODY + " no logging event link-status\n",
        HEADER + BODY + "unrelated\n",
        HEADER.replace("exit\n", "", 1) + BODY,
        HEADER + BODY.rstrip(),
    ],
)
def test_wrong_scope_or_incomplete_capture_is_rejected(capture):
    with pytest.raises(ConfigError):
        verify(capture.encode())


@pytest.mark.skipif(not shutil.which("tclsh"), reason="requires Tcl")
@pytest.mark.parametrize(
    "scenario",
    [
        "ordered",
        "wrong-parent",
        "banner",
        "duplicate",
        "truncated",
        "extra-output",
        "no-echo",
        "no-header",
        "duplicate-echo",
        "duplicate-header",
        "pre-header-only",
    ],
)
def test_stream_reader_stops_on_unverified_output(scenario):
    # Exercise the same callbacks as the booted router, without a device or serial transcript.
    program = r"""
source run-c8000v-full-readback.exp
source run-c8000v-edge.exp
set sent_commands {}
proc checked_command {cmd prompt desc} { lappend ::sent_commands $cmd }
proc stream_projection {consumer complete} {
    $consumer "end"
    if {$::scenario eq "pre-header-only"} { $consumer "hostname ROSETTA-C8000V" }
    if {$::scenario ne "no-echo"} { $consumer "show running-config" }
    if {$::scenario eq "duplicate-echo"} { $consumer "show running-config" }
    if {$::scenario ne "no-header"} { $consumer "Current configuration : 5500 bytes" }
    if {$::scenario eq "duplicate-header"} { $consumer "Current configuration : 5500 bytes" }
    set handle [open edge.cfg r]
    foreach line [split [read $handle] "\n"] {
        if {$line eq " no shutdown"} { continue }
        if {$::scenario eq "pre-header-only" && $line eq "hostname ROSETTA-C8000V"} { continue }
        if {$line eq " no snmp trap link-status"} {
            switch -- $::scenario {
                wrong-parent { $consumer "!"; $consumer "interface GigabitEthernet9" }
                banner { $consumer "banner motd ^C"; $consumer $line; $consumer "^C"; continue }
                duplicate { $consumer $line }
            }
        }
        $consumer $line
        if {$line eq "router bgp 64512"} { $consumer " bgp log-neighbor-changes" }
    }
    close $handle
    if {$::scenario ne "truncated"} { $consumer end }
    if {$::scenario eq "extra-output"} { $consumer "unexpected output after end" }
    $complete
}
if {[catch edge_readback]} { exit 2 }
puts [join $full_lines "\n"]
"""
    run = subprocess.run(
        ["tclsh"],
        input=f"set scenario {scenario}\n" + program,
        cwd=SOURCE.parent,
        capture_output=True,
        timeout=5,
        text=True,
        check=False,
    )
    if scenario == "ordered":
        assert run.returncode == 0
        assert run.stdout == BODY
    else:
        assert run.returncode == 1
        assert "mismatch" in run.stderr
        assert not run.stdout
