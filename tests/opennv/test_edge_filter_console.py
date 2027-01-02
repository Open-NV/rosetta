"""Exercise the edge ACL console trial and its exact interface readbacks."""

import shutil
import subprocess

import pytest

from lab.c8000v.replay_vrf_filter import SOURCE

pytestmark = pytest.mark.skipif(not shutil.which("tclsh"), reason="requires Tcl")
SCRIPT = SOURCE.with_name("run-c8000v-edge-filter.exp")


def _run_state(gi1, gi2):
    script = f"""
source {{{SCRIPT}}}
proc after {{ms}} {{}}
proc full_mismatch {{why}} {{ puts $why; exit 1 }}
set gi1 {{{gi1}}}
set gi2 {{{gi2}}}
proc alert_query {{cmd}} {{
    if {{$cmd eq "show ip interface GigabitEthernet1"}} {{ return $::gi1 }}
    if {{$cmd eq "show ip interface GigabitEthernet2"}} {{ return $::gi2 }}
    exit 2
}}
edge_filter_state before "not set" SERVER-OUT WAN-IN "not set"
puts ok
"""
    return subprocess.run(
        ["tclsh"], cwd=SCRIPT.parent, input=script, capture_output=True, text=True, timeout=5
    )


UP1 = """GigabitEthernet1 is up, line protocol is up
  Inbound access list is not set
  Outgoing access list is SERVER-OUT"""
UP2 = """GigabitEthernet2 is up, line protocol is up
  Inbound access list is WAN-IN
  Outgoing access list is not set"""


@pytest.mark.parametrize(
    "gi1,gi2,accepted",
    [
        (UP1, UP2, True),
        (
            UP1.replace("Outgoing access list is SERVER-OUT", "Inbound access list is SERVER-OUT"),
            UP2,
            False,
        ),
        (UP1 + "\n  Outgoing access list is OTHER", UP2, False),
        (
            UP1,
            UP2.replace("Inbound access list is WAN-IN", "Outgoing access list is WAN-IN"),
            False,
        ),
        (UP1.replace("is up, line protocol is up", "is down, line protocol is down"), UP2, False),
        (UP1.replace("  Inbound access list is not set", ""), UP2, False),
        (UP1, UP2.replace("GigabitEthernet2 is up", "GigabitEthernet3 is up"), False),
    ],
)
def test_edge_filter_state_requires_exact_up_up_bindings(gi1, gi2, accepted):
    run = _run_state(gi1, gi2)
    if accepted:
        assert run.returncode == 0
        assert "edge filters verified before" in run.stderr
    else:
        assert run.returncode == 1
        assert run.stdout.strip() in {
            "edge-filter-before-GigabitEthernet1",
            "edge-filter-before-GigabitEthernet2",
        }


def test_edge_filter_trial_simulates_all_four_stages_and_commands():
    script = f"""
source {{{SCRIPT}}}
set events {{}}
set gi1in "not set"
set gi1out SERVER-OUT
set gi2in WAN-IN
set gi2out "not set"
set selected ""
proc after {{ms}} {{}}
proc open {{args}} {{ return mock-channel }}
proc fconfigure {{args}} {{}}
proc close {{args}} {{}}
rename puts real_puts
proc puts {{args}} {{
    if {{[llength $args] == 2 && [lindex $args 0] eq "mock-channel"}} {{
        lappend ::events SEND:[lindex $args 1]
    }} elseif {{[llength $args] == 1}} {{ real_puts [lindex $args 0] }}
}}
proc alert_wait {{channel phase}} {{ lappend ::events WAIT:$phase }}
proc checked_command {{command prompt description}} {{
    lappend ::events CMD:$command
    if {{$command eq "interface GigabitEthernet1" || $command eq "interface GigabitEthernet2"}} {{
        set ::selected $command
    }} elseif {{$command eq "no ip access-group WAN-IN in"}} {{ set ::gi2in "not set" }} elseif {{$command eq "ip access-group WAN-IN in"}} {{ set ::gi2in WAN-IN }} elseif {{$command eq "no ip access-group SERVER-OUT out"}} {{ set ::gi1out "not set" }} elseif {{$command eq "ip access-group SERVER-OUT out"}} {{ set ::gi1out SERVER-OUT }}
}}
proc alert_query {{command}} {{
    if {{$command eq "show ip interface GigabitEthernet1"}} {{
        return "GigabitEthernet1 is up, line protocol is up\\n  Inbound access list is $::gi1in\\n  Outgoing access list is $::gi1out"
    }}
    if {{$command eq "show ip interface GigabitEthernet2"}} {{
        return "GigabitEthernet2 is up, line protocol is up\\n  Inbound access list is $::gi2in\\n  Outgoing access list is $::gi2out"
    }}
    exit 2
}}
proc full_mismatch {{why}} {{ real_puts $why; exit 1 }}
edge_filter_trial
puts [join $events \\n]
"""
    run = subprocess.run(
        ["tclsh"], cwd=SCRIPT.parent, input=script, capture_output=True, text=True, timeout=5
    )
    assert run.returncode == 0, run.stderr
    assert run.stdout.splitlines() == [
        "WAIT:before",
        "SEND:before",
        "WAIT:input_open",
        "CMD:configure terminal",
        "CMD:interface GigabitEthernet2",
        "CMD:no ip access-group WAN-IN in",
        "CMD:end",
        "SEND:input_open",
        "WAIT:output_open",
        "CMD:configure terminal",
        "CMD:interface GigabitEthernet2",
        "CMD:ip access-group WAN-IN in",
        "CMD:interface GigabitEthernet1",
        "CMD:no ip access-group SERVER-OUT out",
        "CMD:end",
        "SEND:output_open",
        "WAIT:restored",
        "CMD:configure terminal",
        "CMD:interface GigabitEthernet1",
        "CMD:ip access-group SERVER-OUT out",
        "CMD:end",
        "SEND:restored",
        "WAIT:finished",
    ]
