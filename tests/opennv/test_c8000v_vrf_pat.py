"""Cross-check the CLI selection, native readback and the packet report together."""

import json
import shutil
import subprocess

import pytest

from lab.c8000v import vrf_pat_peer as peer
from lab.c8000v.replay import INPUT, OUTPUT
from lab.c8000v.replay_vrf_pat import SOURCE, verify
from opennv_rosetta import ConfigError, check_device

BASE = SOURCE.parents[2]
LINES = SOURCE.read_text().splitlines()
BODY = "\n".join(line for line in LINES if line not in {"!", " no shutdown"}) + "\n"
HEADER = "\n".join(
    [
        INPUT,
        "configure terminal",
        LINES[0],
        "no logging console",
        *("exit" if line == "!" else line.strip() for line in LINES[1:]),
        "end",
        "terminal length 0",
        OUTPUT,
        "",
    ]
)
CAPTURE = (HEADER + BODY).encode()


def test_research_input_matches_fixed_guest_candidate():
    records = json.loads((BASE / "fixtures/research/iosxe.json").read_text())
    (case,) = (r for r in records if r["id"] == "iosxe-vrf-tagged-overlap")
    assert case["native"] == SOURCE.read_text()
    assert check_device("iosxe", BODY, readback=BODY).passed_offline_checks
    traffic = peer.edge.encode(peer.expected([5101, 5102], CAPTURE))
    assert verify(CAPTURE, traffic) == BODY
    with pytest.raises(ValueError):
        peer.replay(traffic, CAPTURE + b"!")


@pytest.mark.parametrize(
    "bad",
    [
        HEADER.replace("exit-address-family", "exit", 1) + BODY,
        HEADER + BODY.replace(" BLUE\n ip address", " GREEN\n ip address", 1),
        HEADER + BODY.replace(" global", "", 1),
        HEADER + BODY.replace("vrf BLUE overload", "vrf GREEN overload"),
        HEADER
        + BODY.replace("dot1Q 10", "dot1Q 20").replace(
            "dot1Q 20\n vrf forwarding GREEN", "dot1Q 10\n vrf forwarding GREEN"
        ),
        HEADER
        + BODY.replace("rd 64512:10", "rd 64512:20").replace(
            "GREEN\n rd 64512:20", "GREEN\n rd 64512:10"
        ),
        HEADER + BODY.replace(" ip nat inside\n", "", 1),
        HEADER + BODY + "ip nat inside source list LAN interface GigabitEthernet2 overload\n",
    ],
)
def test_rebinding_report_hash_does_not_disguise_wrong_configuration(bad):
    capture = bad.encode()
    with pytest.raises(ConfigError):
        verify(capture, peer.edge.encode(peer.expected([5101, 5102], capture)))


@pytest.mark.skipif(not shutil.which("tclsh"), reason="requires Tcl")
@pytest.mark.parametrize(
    "scenario", ["ok", "swapped", "wrong-parent", "wrong-vrf", "missing-global", "extra"]
)
def test_serial_projection_checks_parent_interfaces_and_routing_tables(scenario):
    script = r"""
source run-c8000v-full-readback.exp
source run-c8000v-edge.exp
set sent_commands {}
proc checked_command {cmd prompt desc} { lappend ::sent_commands $cmd }
proc stream_projection {consumer complete} {
    $consumer "show running-config"
    $consumer "Current configuration : 4200 bytes"
    set handle [open vrf-pat.cfg r]
    foreach line [split [read $handle] "\n"] {
        if {$line eq " no shutdown"} { continue }
        if {$line eq " address-family ipv4"} { $consumer " !" }
        if {$line eq " encapsulation dot1Q 10" && $::scenario eq "swapped"} {
            set line " encapsulation dot1Q 20"
        }
        if {$line eq " vrf forwarding GREEN" && $::scenario eq "wrong-parent"} {
            $consumer "interface GigabitEthernet3"
        }
        if {$line eq " rd 64512:10" && $::scenario eq "wrong-vrf"} {
            set line " rd 64512:20"
        }
        if {$::scenario eq "missing-global"} { regsub { global$} $line "" line }
        $consumer $line
        if {$line eq "interface GigabitEthernet1"} { $consumer " no ip address" }
    }
    close $handle
    if {$::scenario eq "extra"} { $consumer "ip route 0.0.0.0 0.0.0.0 198.51.100.10" }
    $consumer end
    $complete
}
if {[catch {edge_readback vrf-pat.cfg}]} { exit 2 }
puts [join $full_lines "\n"]
"""
    run = subprocess.run(
        ["tclsh"],
        input=f"set scenario {scenario}\n" + script,
        cwd=SOURCE.parent,
        text=True,
        timeout=5,
        capture_output=True,
        check=False,
    )
    if scenario == "ok":
        assert run.returncode == 0 and run.stdout == BODY
    else:
        assert run.returncode == 1 and "mismatch" in run.stderr and not run.stdout
