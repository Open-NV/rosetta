"""Cross-check the CLI selection, native readback and the packet report together."""

import hashlib
import json
import shutil
import subprocess

import pytest

from lab.c8000v import vrf_pat_peer as peer
from lab.c8000v.replay import INPUT, OUTPUT
from lab.c8000v.replay_edge import verify_projection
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
    if {[$complete] eq "discard-and-reread"} { full_mismatch "incomplete-test-readback" }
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


@pytest.mark.skipif(not shutil.which("tclsh"), reason="requires Tcl")
@pytest.mark.parametrize(
    "mode",
    [
        "vrf-pat",
        "vrf-tcp",
        "vrf-idle",
        "vrf-static",
        "vrf-mixed",
        "vrf-filter",
        "edge-traffic",
        "link-alerts",
        "dual-wan",
    ],
)
def test_private_trunk_option_is_scoped_to_the_first_vrf_pat_nic(mode):
    source = SOURCE.with_name("run-c8000v.exp").read_text()
    setup = source[source.index("set rip_peer [expr") : source.index('set_stage_timeout "boot"')]
    # Intercept the generated command before any emulator can run.
    script = (
        f"set env(ROSETTA_C8000V_READBACK) {mode}\n"
        "set image fixture.qcow2\nproc spawn {args} { puts [join $args \\n] }\n" + setup
    )
    run = subprocess.run(["tclsh"], input=script, capture_output=True, text=True, timeout=5)
    assert run.returncode == 0 and not run.stderr
    args = run.stdout.splitlines()
    trunk = (
        ",ctrl_vlan=off"
        if mode in {"vrf-pat", "vrf-tcp", "vrf-idle", "vrf-static", "vrf-mixed", "vrf-filter"}
        else ""
    )
    devices = [
        "virtio-net-pci,netdev=isolated0,mac=52:54:00:12:34:56" + trunk,
        "virtio-net-pci,netdev=isolated1,mac=52:54:00:12:34:57",
    ]
    if mode == "dual-wan":
        devices.append("virtio-net-pci,netdev=isolated2,mac=52:54:00:12:34:58")
        assert args[args.index("-qmp") + 1] == "unix:/tmp/rosetta-link.sock,server=on,wait=off"
    assert [arg for arg in args if arg.startswith("virtio-net-pci,")] == devices
    assert [arg for arg in args if arg.startswith("socket,id=")] == [
        f"socket,id=isolated{i},udp=127.0.0.1:{21701 + i},localaddr=127.0.0.1:{21711 + i}"
        for i in range(len(devices))
    ]


def recorded(number):
    folder = BASE / f"fixtures/captures/iosxe/c8000v-vrf-pat/trial-{number}"
    meta = json.loads((folder / "provenance.json").read_bytes())
    capture = (folder / "filtered.txt").read_bytes()
    traffic = (folder / "vrf-pat.json").read_bytes()
    assert meta["trial"] == number and meta["mode"] == "vrf-pat"
    assert meta["platform"] == "iosxe" and meta["release"] == "17.18.5"
    assert meta["removed"] and meta["resources"]["network"] == "none"
    assert meta["filtered_sha256"] == hashlib.sha256(capture).hexdigest()
    assert meta["observations_sha256"] == hashlib.sha256(traffic).hexdigest()
    assert (
        meta["runner_sha256"][meta["candidate"]] == hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    )
    assert json.loads(traffic)["readback_sha256"] == meta["filtered_sha256"]
    observed = verify_projection(capture, SOURCE, 29, ())
    assert observed == (folder / "running-readback.cfg").read_text()
    assert len(observed.splitlines()) == meta["selected_lines"] == 29
    return meta, capture, traffic


def test_first_guest_returned_configuration_but_failed_before_nat():
    meta, capture, traffic = recorded(1)
    assert meta["runner_exit"] == 1 and meta["lan_ctrl_vlan"] == "default"
    report = json.loads(traffic)
    assert report["arp_confirmed"] == [0] and not report["observed"] and not report["complete"]
    with pytest.raises(ValueError):
        verify(capture, traffic)


def test_second_guest_discarded_noisy_console_response():
    folder = BASE / "fixtures/captures/iosxe/c8000v-vrf-pat/trial-2"
    meta = json.loads((folder / "provenance.json").read_bytes())
    assert meta["trial"] == 2 and meta["runner_exit"] == 1 and meta["removed"]
    assert meta["result"] == "incomplete" and meta["lan_ctrl_vlan"] == "off"
    assert "filtered_sha256" not in meta and "observations_sha256" not in meta
    assert not (folder / "filtered.txt").exists() and not (folder / "vrf-pat.json").exists()


def test_overlapping_clients_returned_on_their_own_lan():
    meta, capture, traffic = recorded(3)
    assert meta["runner_exit"] == 0 and meta["result"] == "matched"
    assert meta["lan_ctrl_vlan"] == "off"
    assert capture == recorded(1)[1]
    assert len(verify(capture, traffic).splitlines()) == 29
    report = json.loads(traffic)
    assert report["arp_confirmed"] == [0, 10, 20]
    assert report["ports"] == [5062, 5063]
    assert report["unmapped_port"] == 65529 and report["silent_seconds"] == 3
    assert [(vlan, step) for vlan, step, _ in report["observed"]] == [
        (10, "request"),
        (20, "request"),
        (20, "reply"),
        (10, "reply"),
    ]


@pytest.mark.parametrize(
    "change",
    [
        "swapped-ports",
        "same-port",
        "missing-arp",
        "lost-reply",
        "wrong-tenant",
        "no-control",
        "incomplete",
        "forged-digest",
    ],
)
def test_recorded_exchange_rejects_drift_and_partial_evidence(change):
    _, capture, traffic = recorded(3)
    report = json.loads(traffic)
    if change == "swapped-ports":
        report["ports"].reverse()
    elif change == "same-port":
        report["ports"][1] = report["ports"][0]
    elif change == "missing-arp":
        report["arp_confirmed"].pop()
    elif change == "lost-reply":
        report["observed"].pop()
    elif change == "wrong-tenant":
        report["observed"][-1][0] = 20
    elif change == "no-control":
        report["silent_seconds"] = 0
    elif change == "incomplete":
        report["complete"] = False
    elif change == "forged-digest":
        report["observed"][-1][-1] = report["observed"][-2][-1]
    with pytest.raises(ValueError):
        peer.replay(peer.edge.encode(report), capture)
