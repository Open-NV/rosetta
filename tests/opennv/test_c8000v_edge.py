"""Offline tests for the fixed interface PAT, BGP and notification lab."""

import json
import shutil
import subprocess
from hashlib import sha256

import pytest

from lab.c8000v.replay import INPUT, OUTPUT
from lab.c8000v.replay_edge import SOURCE, verify
from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate

LINES = SOURCE.read_text().splitlines()
COMMANDS = ["exit" if line == "!" else line.strip() for line in LINES]
HEADER = "\n".join(
    [
        INPUT,
        "configure terminal",
        "hostname ROSETTA-C8000V",
        "no logging console",
        *COMMANDS[1:],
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


def test_recorded_edge_capture_keeps_notifications_nat_and_inbound_policy_separate():
    root = SOURCE.parents[2] / "fixtures/captures/iosxe/c8000v-edge"
    first = json.loads((root / "trial-1/provenance.json").read_text())
    assert first["result"] == "incomplete" and not first["verified_readback"]
    assert not (root / "trial-1/running-readback.cfg").exists()
    assert (
        sha256((root / "trial-1/input.cfg").read_bytes()).hexdigest()
        == first["runner_sha256"]["lab/c8000v/edge.cfg"]
    )
    trial = root / "trial-2"
    record = json.loads((trial / "provenance.json").read_text())
    assert record["removed"] and record["verified_readback"]
    assert record["runner_exit"] == 1 and record["replay_note"]
    assert record["runner_revision"] == "1d4cd15d6e1253f4451fccb232d311d92d7e6d35"
    assert record["runner_sha256"]["lab/c8000v/edge.cfg"] == sha256(SOURCE.read_bytes()).hexdigest()
    captured = (trial / "filtered.txt").read_bytes()
    assert (
        sha256(captured).hexdigest()
        == record["filtered_sha256"]
        == ("bf58b8cf48504e6c705ffbc5c268a3498b6a85f9b25cea731f3391f09e2fa242")
    )
    body = verify(captured)
    assert body == (trial / "running-readback.cfg").read_text()
    assert sha256(body.encode()).hexdigest() == record["readback_sha256"]
    assert len(body.splitlines()) == record["selected_lines"] == 24
    assert check_device("iosxe", BODY, readback=body).comparison == "equivalent-model"
    # Testing the selected settings cannot confirm the two port enable commands.
    assert check_device("iosxe", SOURCE.read_text(), readback=body).comparison == "different"
    model = parse("iosxe", body)
    assert parse("iosxe", translate("iosxe", model)) == model
    device = model[ROOT]
    static = device["nat44"]["static-mapping"]
    assert [(r["protocol"], r["local-address"]) for r in static] == [
        ("udp", "192.0.2.11"),
        ("tcp", "192.0.2.10"),
    ]
    assert all(r["global-port"] == 8443 and r["local-port"] == 443 for r in static)
    assert all(r["global-interface"] == "GigabitEthernet2" for r in static)
    (pat,) = device["nat44"]["dynamic-mapping"]
    assert (
        pat["interface"] == "GigabitEthernet2" and pat["access-list"] == "LAN" and pat["overload"]
    )
    policy, other = device["routing"]["bgp"]["neighbor"]
    assert (
        policy["address"] == "198.51.100.2"
        and policy["config"]["peer-controls"]["route-map-in"] == "LAB-IN"
    )
    assert "peer-controls" not in other["config"]
    assert "ip nat inside\n no snmp trap link-status\n" in body
    assert "ip nat outside\n no logging event link-status\n" in body
    for line in (" no snmp trap link-status\n", " no logging event link-status\n"):
        assert (
            check_device("iosxe", BODY, readback=body.replace(line, "")).comparison == "different"
        )


def test_reordering_is_limited_to_independent_protocols_on_xe_interface_port_forwards():
    tcp = "ip nat inside source static tcp 192.0.2.10 443 interface GigabitEthernet2 8443\n"
    udp = tcp.replace("tcp", "udp").replace("192.0.2.10", "192.0.2.11")
    more = tcp.replace("192.0.2.10", "192.0.2.12").replace("8443", "9443")
    assert check_device("iosxe", tcp + udp, readback=udp + tcp).comparison == "equivalent-model"
    assert check_device("iosxe", tcp + more, readback=more + tcp).comparison == "different"
    assert check_device("iosxe", tcp + udp, readback=udp + more).comparison == "different"
    assert check_device("ios", tcp + udp, readback=udp + tcp).comparison == "different"
    numeric = tcp.replace("interface GigabitEthernet2", "198.51.100.1")
    assert check_device("iosxe", numeric + udp, readback=udp + numeric).comparison == "different"
    assert translate("iosxe", parse("iosxe", udp + tcp)) == udp + tcp
