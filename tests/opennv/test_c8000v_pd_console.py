"""Exercise the actual Expect workflow offline with a disposable serial stand-in."""

import os
import subprocess
from pathlib import Path

import pytest

from lab.c8000v.replay_pd import replay

LAB = Path(__file__).resolve().parents[2] / "lab/c8000v"
CONSOLE = r"""#!/usr/bin/env python3
import os
scenario = os.environ["SCENARIO"]
assert input("Router#") == "configure terminal"
assert input("Router(config)#") == "hostname ROSETTA-C8000V"
mode, parent = "(config)", ""
rows = {"": [], "interface GigabitEthernet1": [], "interface GigabitEthernet2": []}
reads = 0
while True:
    line = input("ROSETTA-C8000V" + mode + "#")
    if line == "end":
        mode, parent = "", ""
    elif line == "configure terminal":
        mode = "(config)"
    elif line.startswith("terminal "):
        continue
    elif line == "show running-config":
        reads += 1
        print("hostname ROSETTA-C8000V")
        print("banner motd ^C\nipv6 dhcp pool LAB-MANUAL\n prefix-delegation pool LAB-V6PD\n^C")
        if reads == 1 and scenario == "dirty":
            print("ipv6 dhcp pool LAB-MANUAL")
        for name, entries in rows.items():
            if name:
                print(name)
            for command in entries:
                if reads == 3 and scenario == "changed" and command == "ipv6 dhcp server LAB-MANUAL":
                    continue
                print((" " if name else "") + command)
        print("end")
    elif line == "interface GigabitEthernet1":
        mode, parent = "(config-if)", line
    elif line.startswith("ipv6 dhcp pool "):
        if scenario == "no-pool" and line.endswith("LAB-MANUAL"):
            print("% Invalid input detected at marker")
            continue
        mode, parent = "(config-dhcpv6)", line
        rows[parent] = []
    elif line.startswith("prefix-delegation ") and not parent:
        raise RuntimeError("sent a child after a rejected parent")
    elif scenario == "rejected" and line.endswith("lifetime infinite"):
        print("% Incomplete command.")
    elif scenario == "drift" and line.startswith("prefix-delegation "):
        mode = "(config-if)"
    elif scenario == "rewrite" and line.endswith(" iaid 7"):
        rows[parent].append(line[:-1] + "00000007")
    else:
        rows[parent].append(line)
"""


@pytest.mark.parametrize(
    "scenario", ["ok", "changed", "dirty", "no-pool", "rejected", "drift", "rewrite"]
)
def test_prefix_delegation_console(tmp_path, scenario):
    fake = tmp_path / "qemu-system-x86_64"
    fake.write_text(CONSOLE)
    fake.chmod(0o700)
    selected = tmp_path / "selected.psv"
    result = subprocess.run(
        ["expect", "-f", str(LAB / "run-c8000v.exp"), "image", str(selected)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "ROSETTA_C8000V_READBACK": "dhcpv6-pd",
            "ROSETTA_C8000V_SETTLE": "0",
            "SCENARIO": scenario,
        },
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert "00030001" not in result.stdout + result.stderr
    if scenario in {"dirty", "drift"}:
        assert result.returncode != 0 and not selected.exists()
        return
    assert result.returncode == 0, result.stderr
    observed = replay(selected.read_bytes())
    expected = {
        "ok": {"matched": 24},
        "rewrite": {"matched": 22, "rewritten": 2},
        "changed": {"matched": 23, "changed": 1},
        "rejected": {"matched": 23, "rejected": 1},
        "no-pool": {"matched": 12, "parent-rejected": 12},
    }
    assert observed["counts"] == expected[scenario]
