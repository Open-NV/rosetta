"""Offline Tcl harness for the bounded C8000V EPC runner."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / "lab/c8000v/run-c8000v-epc.exp"
pytestmark = pytest.mark.skipif(not shutil.which("tclsh"), reason="requires Tcl")


def run_tcl(tmp_path: Path, body: str) -> subprocess.CompletedProcess[str]:
    script = RUNNER.read_text(encoding="utf-8") + body
    return subprocess.run(
        ["tclsh"],
        env={
            "PATH": str(Path(shutil.which("tclsh")).parent),
            "EPC_CAPTURE": str(tmp_path / "epc.private"),
        },
        input="if {[catch {\n" + script + "\n} message]} {puts stderr $message; exit 1}\n",
        capture_output=True,
        text=True,
        timeout=8,
        check=False,
    )


def test_epc_facts_keep_only_known_settings_counters_and_diagnostics(tmp_path: Path) -> None:
    result = run_tcl(
        tmp_path,
        r"""
set facts [list \
    [epc_fact {Monitor Capture IN1 interface GigabitEthernet 1 in}] \
    [epc_fact {monitor capture OUT2 interface GigabitEthernet2 out}] \
    [epc_fact {monitor capture REV2 match ipv4 host 198.51.100.10 host 192.0.2.53}] \
    [epc_fact {monitor capture IN1 buffer circular size 5}] \
    [epc_fact {Status Information for Capture REV2}] \
    [epc_fact {Interface: GigabitEthernet2, Direction: in}] \
    [epc_fact {Status : Inactive}] \
    [epc_fact {Buffer Type: CIRCULAR}] \
    [epc_fact {Buffer Size (in MB): 5}] \
    [epc_fact {Packets in buf: 23}] \
    [epc_fact {Packets dropped: 4}] \
    [epc_fact {% Invalid input detected}] \
    [epc_fact {unsupported command}] \
    [epc_fact {ambiguous command}] \
    [epc_fact {incomplete command}] \
    [epc_fact {Error: capture failed}] \
    [epc_fact {capture not found}] \
    [epc_fact {PRIVATE-CANARY-NEVER-EXPORT unknown private output}] \
    [epc_fact {capture IN1 started with secret payload}]]
puts [join $facts \n]
""",
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.splitlines() == [
        "config:IN1:interface:1:in",
        "config:OUT2:interface:2:out",
        "config:REV2:reverse",
        "config:IN1:buffer:circular:size:5",
        "point:REV2",
        "interface:2:in",
        "status:inactive",
        "buffer:circular",
        "size:5",
        "packets:23",
        "dropped:4",
        "diagnostic",
        "diagnostic",
        "diagnostic",
        "diagnostic",
        "diagnostic",
        "diagnostic",
        "unknown",
        "unknown",
    ]
    assert "PRIVATE-CANARY" not in result.stdout + result.stderr


def test_epc_run_uses_three_ordered_offline_phases(tmp_path: Path) -> None:
    result = run_tcl(
        tmp_path,
        r"""
set capture $::env(EPC_CAPTURE)
set trace {}
proc checked_command {command pattern label} {
    global trace
    lappend trace "config:$command"
}
proc set_stage_timeout {stage budget description} {}
proc expect {args} {}
proc survey_query {kind command name} {return "xe-17.18.5"}
proc epc_query {name command} {
    global trace
    lappend trace "query:$command"
    if {$command eq "show monitor capture"} {return empty}
    return "status:inactive"
}
proc epc_wire {out point group} {
    global trace
    lappend trace "wire:$point:$group"
}
proc after {milliseconds} {global trace; lappend trace "wait:$milliseconds"}
epc_run Router
set f [open "$capture.trace" w]
puts $f [join $trace \n]
close $f
""",
    )
    assert result.returncode == 0, result.stderr

    capture = tmp_path / "epc.private"
    assert sorted(path.name for path in tmp_path.iterdir()) == [
        "epc.private",
        "epc.private.trace",
    ]
    output = capture.read_text(encoding="utf-8")
    trace = (tmp_path / "epc.private.trace").read_text(encoding="utf-8").splitlines()
    assert output.startswith("guest|version|xe-17.18.5\n")
    assert "192.0.2.53 >" not in output and "payload" not in output.lower()
    assert "PRIVATE" not in output + result.stdout + result.stderr

    assert trace[:4] == [
        "config:terminal length 0",
        "config:terminal width 200",
        "config:configure terminal",
        "config:no logging console",
    ]
    for command in [
        "config:interface GigabitEthernet1",
        "config:ip address 192.0.2.1 255.255.255.0",
        "config:interface GigabitEthernet2",
        "config:ip address 198.51.100.1 255.255.255.0",
        "config:arp 192.0.2.53 0200.0000.0010 arpa",
        "config:arp 198.51.100.10 0200.0000.0080 arpa",
    ]:
        assert command in trace
    expected = []
    for point, port, direction, source, destination, size in [
        ("IN1", "1", "in", "192.0.2.53", "198.51.100.10", "5"),
        ("OUT2", "2", "out", "192.0.2.53", "198.51.100.10", "10"),
        ("REV2", "2", "in", "198.51.100.10", "192.0.2.53", "5"),
    ]:
        prefix = f"monitor capture {point}"
        hosts = f"match ipv4 host {source} host {destination}"
        expected.extend(
            [
                f"wire:{point}:warm",
                "query:show monitor capture",
                f"query:{prefix} interface GigabitEthernet {port} {direction}",
                f"query:{prefix} {hosts}",
                f"query:{prefix} buffer circular size {size}",
                f"query:{prefix} limit duration 60",
                f"query:show {prefix} parameter",
                f"query:show {prefix}",
                f"query:show {prefix} parameter",
                f"query:show {prefix}",
                f"query:{prefix} start",
                f"query:show {prefix}",
                f"wire:{point}:control",
                f"query:show {prefix} buffer",
                f"wire:{point}:match",
                f"query:show {prefix} buffer",
                f"query:{prefix} stop",
                f"query:show {prefix}",
                f"query:show {prefix} buffer",
                f"query:{prefix} clear",
                f"query:show {prefix} buffer",
                f"query:no {prefix}",
                "query:show monitor capture",
            ]
        )

    phase_traces = [line for line in trace if line.startswith(("wire:", "query:"))]
    assert phase_traces == expected
    assert trace.count("wait:1000") == 3
    assert "ping" not in "\n".join(trace).lower()
    assert "packet" not in "\n".join(trace).lower()
    for phase in ("IN1", "OUT2", "REV2"):
        assert output.count(f"{phase}|before|empty") == 1


def test_clear_confirmation_is_specific_to_the_temporary_buffers(tmp_path):
    result = run_tcl(
        tmp_path,
        r"""
set question {Captured data is deleted [clear]?[confirm]}
foreach name {IN1 OUT2 REV2} {
    puts [epc_clear_prompt "monitor capture $name clear" $question]
}
foreach cmd {{monitor capture IN1 stop} {monitor capture IN1 start} {monitor capture ACTUAL clear} {no monitor capture IN1}} {
    puts [epc_clear_prompt $cmd $question]
}
foreach other {{[confirm]} {Do you agree? [yes/no]} {File deleted [clear]?[confirm]} {Captured data is deleted [clear]?[confirm] unexpected}} {
    puts [epc_clear_prompt {monitor capture IN1 clear} $other]
}
""",
    )
    assert result.returncode == 0
    assert result.stdout.splitlines() == ["1"] * 3 + ["0"] * 8
