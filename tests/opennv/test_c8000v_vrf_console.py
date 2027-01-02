"""Exercise a real Expect stream without a guest or any network access."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from lab.c8000v.replay_subnet_nat import SOURCE as SUBNET
from lab.c8000v.replay_vrf_idle import SOURCE as IDLE
from lab.c8000v.replay_vrf_mixed import SOURCE as MIXED
from lab.c8000v.replay_vrf_pat import SOURCE as UDP
from lab.c8000v.replay_vrf_static import SOURCE as STATIC
from lab.c8000v.replay_vrf_tcp import SOURCE as TCP

FILTER = Path(__file__).parents[2] / "lab/c8000v/vrf-filter.cfg"


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Expect")
@pytest.mark.parametrize(
    "scenario",
    [
        "clean",
        "retry",
        "repeated",
        "partial",
        "missing-header",
        "missing-footer",
        "different-omissions",
        "bad-timer",
    ],
)
@pytest.mark.parametrize(
    "source",
    [UDP, TCP, IDLE, STATIC, MIXED, FILTER, SUBNET],
    ids=["udp", "tcp", "idle", "static", "mixed", "filter", "subnet"],
)
def test_require_one_complete_response_before_saving(tmp_path, scenario, source):
    shutil.copyfile(source, tmp_path / source.name)
    stub = tmp_path / "router.py"
    stub.write_text(
        r"""import sys
from pathlib import Path
cfg = Path(sys.argv[2]).read_text().splitlines()
subnet = sys.argv[2] == "subnet-nat.cfg"
first, second = (" no snmp trap link-status", " no logging event link-status") if subnet else (" rd 64512:10", " rd 64512:20")
for attempt in range(1, 5):
    assert input() == "show running-config"
    if attempt == 1 or sys.argv[1] != "missing-header":
        print("Current configuration : 4100 bytes")
    green = False
    for line in cfg:
        if line.startswith("vrf definition "):
            green = line == "vrf definition GREEN"
        if sys.argv[1] == "missing-footer" and attempt == 1 and ((green and line == " exit-address-family") or (subnet and line.startswith("ip nat inside source static network "))):
            continue
        if sys.argv[1] == "different-omissions" and line == (first if attempt % 2 else second):
            continue
        if sys.argv[1] == "bad-timer" and line == "hostname ROSETTA-C8000V":
            print("ip nat translation udp-timeout 9")
        if line == " no shutdown":
            continue
        if attempt >= 2 and sys.argv[1] == "partial" and line == first:
            continue
        print(line)
    print("end")
    if sys.argv[1] == "repeated" or (attempt == 1 and sys.argv[1] in {"retry", "partial", "missing-header"}):
        print("untrusted trailer")
    print("ROSETTA-C8000V#", end="", flush=True)
"""
    )
    script = tmp_path / "lab.exp"
    script.write_text(
        r"""log_user 0
source run-c8000v-full-readback.exp
source run-c8000v-edge.exp
lassign $argv python stub scenario capture candidate
set sent_commands {}
set terms_prompt_pattern {NEVER_LAB_TERMS_MATCH}
set readback_timeout_seconds 4
proc set_stage_timeout {key seconds msg} {set ::timeout $seconds}
proc checked_command {cmd prompt desc} {lappend ::sent_commands $cmd}
proc qemu_failure {step} {exit 5}
proc after {ms} {}
spawn -noecho $python -u $stub $scenario $candidate
edge_readback $candidate
"""
    )
    capture = tmp_path / "filtered.txt"
    run = subprocess.run(
        ["expect", "-f", script, sys.executable, stub, scenario, capture, source.name],
        capture_output=True,
        text=True,
        cwd=source.parent,
        timeout=10,
    )
    if scenario in {"retry", "clean", "missing-footer"}:
        assert run.returncode == 0, run.stderr
        saved = capture.read_text()
        assert "untrusted trailer" not in saved
        assert saved.count("terminal length 0\n") == 1
        if source == SUBNET:
            assert saved.count(" no snmp trap link-status\n") == 1
            assert saved.count(" no logging event link-status\n") == 1
            assert saved.count("ip nat inside source static network ") == 2
        else:
            assert saved.count(" rd 64512:10\n") == 1
        assert saved.count(" exit-address-family\n") == source.read_text().count(
            " exit-address-family\n"
        )
        assert run.stderr.count("retrying the query") == int(scenario != "clean")
    else:
        assert run.returncode == 1 and not capture.exists(), run.stderr
        assert "mismatch" in run.stderr
        if scenario == "bad-timer":
            assert "retrying the query" not in run.stderr
        if scenario in {"repeated", "different-omissions", "partial"}:
            assert run.stderr.count("retrying the query") == 2
