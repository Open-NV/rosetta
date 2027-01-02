"""Gate each WAN filter phase on exact IOS XE interface readback."""

import shutil
import subprocess

import pytest

from lab.c8000v.replay_vrf_filter import SOURCE

pytestmark = pytest.mark.skipif(not shutil.which("tclsh"), reason="requires Tcl")
SCRIPT = SOURCE.with_name("run-c8000v-filter.exp")
GOOD = """GigabitEthernet2 is up, line protocol is up
  Inbound access list is not set
  Outgoing access list is WAN-EGRESS"""


@pytest.mark.parametrize(
    "attached,response,accepted",
    [
        (1, GOOD, True),
        (1, GOOD.replace("WAN-EGRESS", "OTHER"), False),
        (
            1,
            GOOD.replace(
                "Inbound access list is not set", "Inbound access list is WAN-EGRESS"
            ).replace("Outgoing access list is WAN-EGRESS", "Outgoing access list is not set"),
            False,
        ),
        (1, GOOD.replace("Outgoing access list is WAN-EGRESS", ""), False),
        (1, GOOD + "\n  Outgoing access list is WAN-EGRESS", False),
        (1, GOOD.replace("is up, line protocol is up", "is down, line protocol is down"), False),
        (1, GOOD.replace("GigabitEthernet2", "GigabitEthernet3"), False),
        (
            0,
            GOOD.replace("Outgoing access list is WAN-EGRESS", "Outgoing access list is not set"),
            True,
        ),
    ],
)
def test_vrf_filter_state(attached, response, accepted):
    run = _run_state([response] * 4, attached)
    if accepted:
        assert run.returncode == 0
        assert "WAN filter verified" in run.stderr
    else:
        assert run.returncode == 1
        assert run.stdout.strip() == "unexpected-wan-filter-before"


def test_vrf_filter_state_retries_transient_noise_then_accepts_clean_readback():
    run = _run_state(["noise", GOOD], 1)
    assert run.returncode == 0
    assert run.stderr.count("WAN filter verified") == 1


def test_vrf_filter_trial_runs_before_removed_restored_in_command_order():
    script = f"""
source {{{SCRIPT}}}
set events {{}}
proc open {{args}} {{ return mock-channel }}
proc fconfigure {{args}} {{}}
proc close {{args}} {{}}
rename puts real_puts
proc puts {{args}} {{ if {{[llength $args] == 1}} {{ real_puts [lindex $args 0] }} }}
proc alert_wait {{channel phase}} {{ lappend ::events WAIT:$phase }}
proc checked_command {{command prompt description}} {{ lappend ::events CMD:$command }}
proc vrf_filter_state {{phase attached}} {{ lappend ::events STATE:$phase:$attached }}
proc full_mismatch {{why}} {{ puts $why; exit 1 }}
vrf_filter_trial
puts [join $events \\n]
"""
    run = subprocess.run(
        ["tclsh"], cwd=SCRIPT.parent, input=script, capture_output=True, text=True, timeout=5
    )
    assert run.returncode == 0
    assert run.stdout.splitlines() == [
        "WAIT:before",
        "STATE:before:1",
        "WAIT:removed",
        "CMD:configure terminal",
        "CMD:interface GigabitEthernet2",
        "CMD:no ip access-group WAN-EGRESS out",
        "CMD:end",
        "STATE:removed:0",
        "WAIT:restored",
        "CMD:configure terminal",
        "CMD:interface GigabitEthernet2",
        "CMD:ip access-group WAN-EGRESS out",
        "CMD:end",
        "STATE:restored:1",
        "WAIT:finished",
    ]


def _run_state(responses, attached):
    # Braced Tcl list items preserve CLI text literally; these fixtures contain no braces.
    response_list = " ".join("{" + response + "}" for response in responses)
    script = f"""
source {{{SCRIPT}}}
proc after {{ms}} {{}}
proc full_mismatch {{why}} {{ puts $why; exit 1 }}
set responses [list {response_list}]
set tries 0
proc alert_query {{cmd}} {{
    if {{$cmd ne "show ip interface GigabitEthernet2"}} {{ exit 2 }}
    set value [lindex $::responses $::tries]
    incr ::tries
    return $value
}}
vrf_filter_state before {attached}
puts ok
"""
    return subprocess.run(
        ["tclsh"], cwd=SCRIPT.parent, input=script, capture_output=True, text=True, timeout=5
    )
