"""Exercise the isolated serial runner with a synthetic IOS XE console and no VM."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from lab.c8000v import secondary_report

LAB = Path(__file__).resolve().parents[2] / "lab/c8000v"
CONSOLE = r"""#!/usr/bin/env python3
import ipaddress
import os

def ask(prompt):
    print(prompt, end="", flush=True)
    return input()

assert ask("Would you like to enter the initial configuration dialog? [yes/no]: ") == "no"
assert ask("Would you like to terminate autoinstall? [yes]: ") == "yes"
assert ask("Press RETURN to get started!") == ""
assert ask("Router>") == "enable"
assert ask("Router#") == "configure terminal"
assert ask("Router(config)#") == "hostname ROSETTA-C8000V"
mode = "config"
scenario = os.environ["SCENARIO"]
ports = {}
relay = False
while True:
    cmd = ask("ROSETTA-C8000V" + ("("+mode+")" if mode else "") + "#")
    if cmd == "end":
        mode = ""
    elif cmd == "configure terminal":
        assert not mode
        mode = "config"
    elif cmd.startswith("terminal "):
        assert not mode
    elif cmd.startswith("show running-config | section "):
        assert not mode
        print("interface GigabitEthernet5\n description PRIVATE-STRING\n ip address 192.0.2.33 255.255.255.224 secondary")
        for port, lines in ports.items():
            print(port)
            print(" description PRIVATE-STRING")
            for line in sorted(lines, key=lambda x: not x.endswith(" secondary")):
                print(" " + line)
    elif cmd == "show running-config | include ^ip dhcp smart-relay":
        assert not mode
        if relay:
            print("ip dhcp smart-relay")
    elif cmd == "show ip route connected":
        assert not mode
        if scenario == "invalid":
            print("% Invalid input detected")
        for port, lines in ports.items():
            for line in lines:
                if line.startswith("ip address "):
                    network = ipaddress.ip_interface(line.split()[2] + "/27").network
                    print("C        " + str(network) + " is directly connected, " + port.split()[1])
    elif cmd.startswith("interface "):
        assert mode == "config"
        if scenario == "reject" and cmd.endswith(".17"):
            print("% Invalid input detected")
            continue
        active = ports.setdefault(cmd, [])
        mode = "config-subif" if "." in cmd else "config-if"
    elif cmd in ("ip dhcp smart-relay", "no ip dhcp smart-relay"):
        assert mode == "config"
        relay = not cmd.startswith("no ")
    else:
        assert mode in ("config-if", "config-subif")
        if cmd == "no ip address":
            active[:] = [line for line in active if not line.startswith("ip address ")]
        elif cmd == "no shutdown":
            pass
        elif cmd.startswith("no "):
            active.remove(cmd[3:])
        else:
            active.append(cmd)
"""


@pytest.mark.skipif(shutil.which("expect") is None, reason="requires Expect")
@pytest.mark.parametrize("scenario", ["normal", "invalid", "reject"])
def test_serial_address_plan_and_scoped_readback(tmp_path, scenario):
    fake = tmp_path / "qemu-system-x86_64"
    fake.write_text(CONSOLE)
    fake.chmod(0o700)
    capture = tmp_path / "observations.psv"
    result = subprocess.run(
        ["expect", "-f", str(LAB / "run-c8000v.exp"), "dummy.qcow2", str(capture)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "SCENARIO": scenario,
            "ROSETTA_C8000V_READBACK": "secondary",
            "ROSETTA_C8000V_SETTLE": "0",
        },
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert result.returncode == 0, result.stderr
    saved = capture.read_text()
    assert "PRIVATE-STRING" not in saved + result.stdout + result.stderr
    assert saved.endswith("complete|secondary\n") and saved.count("complete|secondary") == 1
    assert "GigabitEthernet5" not in saved
    assert "seen|relay-2|relay||ip dhcp smart-relay" in saved
    assert "seen|cleared-2|interfaces|interface GigabitEthernet1| description LAB-PLAIN" in saved
    assert "route|cleared-2|" not in saved
    if scenario == "normal":
        assert "route|two-secondary-2|GigabitEthernet2.17|198.51.100.64/27" in saved
        assert "route|one-removed-2|GigabitEthernet2.17|198.51.100.64/27" not in saved
    elif scenario == "reject":
        assert "cmd|setup-tagged-port|rejected" in saved
        assert "cmd|setup-tagged-label|" not in saved
    else:
        assert "routes|relay-1|invalid" in saved and "route|" not in saved

    if scenario != "normal":
        with pytest.raises(ValueError):
            secondary_report.replay(saved)
        return
    stages = secondary_report.replay(saved)
    assert list(stages) == list(secondary_report.STAGES)
    assert stages["relay"].startswith("ip dhcp smart-relay\n")
    assert " ip helper-address 198.18.0.10\n" in stages["relay"]
    assert " ip address" not in stages["cleared"]
    for broken in (
        saved.replace("cmd|parent-port|accepted", "cmd|parent-port|rejected", 1),
        saved.replace(" description LAB-PLAIN", " description PRIVATE", 1),
        saved.replace(" secondary\n", "\n", 1),
        saved.replace("|198.51.100.64/27", "|192.0.2.32/27", 1),
        saved.replace("seen|relay-1|relay||ip dhcp smart-relay\n", ""),
        saved.replace(" ip helper-address 198.18.0.10\n", " no ip address\n", 1),
        saved.replace("complete|secondary\n", ""),
        saved + "extra\n",
    ):
        assert broken != saved
        with pytest.raises(ValueError) as exc:
            secondary_report.replay(broken)
        assert "PRIVATE" not in str(exc.value)
