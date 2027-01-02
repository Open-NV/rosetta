"""Gate every live dual-WAN probe on both carrier and IOS XE route selection."""

import shutil
import subprocess

import pytest

from lab.c8000v.replay_dual_wan import SOURCE

pytestmark = pytest.mark.skipif(not shutil.which("tclsh"), reason="requires Tcl")
BACKUP = "S*    0.0.0.0/0 [200/0] via 203.0.113.10"
PRIMARY = "S*    0.0.0.0/0 [1/0] via 198.51.100.10"


@pytest.mark.parametrize(
    "port,protocol,route,accepted",
    [
        ("down", "down", BACKUP, True),
        ("up", "down", BACKUP, False),
        ("down", "up", BACKUP, False),
        ("down", "down", PRIMARY, False),
        ("down", "down", BACKUP.replace("200", "1"), False),
        ("down", "down", BACKUP.replace(".10", ".11"), False),
        ("down", "down", BACKUP + "\n" + PRIMARY, False),
        ("down", "down", BACKUP.replace("0.0.0.0/0", "0.0.0.0/1"), False),
        ("down", "down", "Gateway of last resort is 203.0.113.10", False),
    ],
)
def test_wait_for_selected_backup(port, protocol, route, accepted):
    # First response still has the primary. The next response may be the expected backup.
    script = r"""
source run-c8000v-dual-wan.exp
proc after {ms} {}
proc full_mismatch {why} { puts $why; exit 1 }
set tries 0
proc alert_query {cmd} {
    if {$cmd eq "show interfaces GigabitEthernet1 | include line protocol is"} {
        incr ::tries
        return {GigabitEthernet1 is PORT, line protocol is PROTO}
    }
    if {$cmd ne "show ip route static"} { exit 2 }
    if {$::tries == 1} { return {PRIMARY} }
    return {ROUTE}
}
dual_wan_state failed down 200 203.0.113.10
puts $tries
"""
    for key, value in [("PORT", port), ("PROTO", protocol), ("PRIMARY", PRIMARY), ("ROUTE", route)]:
        script = script.replace(key, value)
    run = subprocess.run(
        ["tclsh"], cwd=SOURCE.parent, input=script, capture_output=True, text=True, timeout=5
    )
    if accepted:
        assert run.returncode == 0 and run.stdout.strip() == "2"
        assert (
            "failed confirmed primary down and default via 203.0.113.10 distance 200" in run.stderr
        )
    else:
        assert run.returncode == 1 and run.stdout.strip() == "dual-wan-state-failed"
        assert "confirmed" not in run.stderr
