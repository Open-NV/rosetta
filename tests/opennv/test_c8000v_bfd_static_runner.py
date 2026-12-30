"""Static BFD selection, context controls, aliases and private peer launch."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from lab.c8000v import replay_bfd_path as replay

LAB = Path(__file__).resolve().parents[2] / "lab/c8000v"
MOCK = r"""#!/usr/bin/env python3
import os,sys
def ask(text):
    print(text,end="",flush=True)
    return input()
assert "socket,id=isolated0,udp=127.0.0.1:21701,localaddr=127.0.0.1:21711" in sys.argv
assert "socket,id=isolated1,udp=127.0.0.1:21702,localaddr=127.0.0.1:21712" in sys.argv
assert ask("Would you like to enter the initial configuration dialog? [yes/no]: ") == "no"
assert ask("Would you like to terminate autoinstall? [yes]: ") == "yes"
assert ask("Press RETURN to get started!") == ""
assert ask("Router>") == "enable"
assert ask("Router#") == "configure terminal"
assert ask("Router(config)#") == "hostname ROSETTA-C8000V"
state = "(config)"
parent = ""
mode = os.environ["SCENARIO"]
ports = {"interface GigabitEthernet1":[],"interface GigabitEthernet2":[]}
routes = []
while True:
    value=ask("ROSETTA-C8000V"+state+"#")
    if value == "end":
        state = parent = ""
    elif value in ("terminal width 200","terminal length 0"):
        assert state == ""
    elif value == "configure terminal":
        assert state == ""
        state = "(config)"
    elif value == "show running-config":
        assert state == ""
        print("hostname ROSETTA-C8000V")
        print("! PRIVATE-UNSELECTED")
        for name, lines in ports.items():
            print(name)
            for line in lines:
                if line != " no shutdown" or mode == "explicit":
                    print(line)
        for route in routes:
            if mode == "missing" and route.endswith(" 200"):
                continue
            print(route.replace("Ethernet1","Ethernet 1") if mode == "alias" else route)
        print("end")
    elif value in ports:
        assert state == "(config)"
        parent=value
        state="(config-if)"
    elif value == "exit":
        assert state == "(config-if)"
        state="(config)"
        parent=""
    elif value.startswith("ip route "):
        assert state == "(config)"
        if mode=="reject":
            print("% Invalid input detected")
        else:
            routes.append(value)
    else:
        assert parent and state=="(config-if)"
        ports[parent].append(" "+value)
"""


def example():
    rows = [replay.MARKER]
    for n in range(1, 17):
        b = int(n in {1, 7, 15, 16})
        a = int(n not in {6, 10, 15, 16})
        rows.append(f"{n}|{b}|{a}|{a}")
    return ("\n".join(rows) + "\n").encode()


@pytest.mark.parametrize(
    "bad,change",
    [
        (b"1|1|1|1", b"1|0|1|1"),
        (b"14|0|1|1", b"14|0|0|1"),
        (b"3|0|1|1", b"3|1|1|1"),
        (b"15|1|0|0", b"15|1|1|0"),
        (b"16|1|0|0", b"16|1|0|3"),
        (b"5|0|1|1", b"5|0|2|1"),
        (b"13|0|1|1", b"14|0|1|1"),
        (b"14|0|1|1", b"14|0|1|1\nuntrusted"),
    ],
)
def test_fail_closed(bad, change):
    data = example()
    replay.verify(data)
    with pytest.raises(ValueError):
        replay.verify(data.replace(bad, change))


@pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")
@pytest.mark.parametrize(
    "scenario", ["joined", "alias", "explicit", "reject", "missing", "peer-failed"]
)
def test_pseudo_console(tmp_path, scenario):
    fake = tmp_path / "qemu-system-x86_64"
    fake.write_text(MOCK)
    fake.chmod(0o700)
    stub = tmp_path / "timeout"
    stub.write_text(
        '#!/bin/sh\n[ "$*" = "330 python3 -E -s -m lab.c8000v.bfd_path" ] || exit 2\ntouch "$MARK"\n[ "$SCENARIO" != peer-failed ]\n'
    )
    stub.chmod(0o700)
    mark = tmp_path / "invoked"
    out = tmp_path / "trial.txt"
    result = subprocess.run(
        ["expect", "-f", str(LAB / "run-c8000v.exp"), "image", str(out)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "MARK": str(mark),
            "SCENARIO": scenario,
            "ROSETTA_C8000V_READBACK": "bfd-static",
            "ROSETTA_C8000V_SETTLE": "0",
        },
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert "PRIVATE-UNSELECTED" not in result.stdout + result.stderr
    if scenario == "reject":
        assert result.returncode != 0 and not mark.exists() and not out.exists()
        return
    assert mark.exists(), result.stderr
    assert (result.returncode == 0) == (scenario != "peer-failed"), result.stderr
    assert b"PRIVATE-UNSELECTED" not in out.read_bytes()
    if scenario == "missing":
        with pytest.raises(ValueError, match="missing-selected"):
            replay.verify(out.read_bytes())
    else:
        a, b = replay.verify(out.read_bytes())
        assert a == b and "no shutdown" not in a
        assert ("ip route static bfd GigabitEthernet 1 " in a) == (scenario == "alias")
