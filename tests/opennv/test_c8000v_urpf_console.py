"""Fake IOS XE serial-console coverage for the bounded uRPF readback runner."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from lab.c8000v import replay_urpf

ROOT = Path(__file__).parents[2]
RUNNER = ROOT / "lab/c8000v/run-c8000v.exp"
pytestmark = pytest.mark.skipif(not shutil.which("expect"), reason="requires Tcl Expect")

CONSOLE = r"""#!/usr/bin/env python3
import os
import time
from pathlib import Path

case = os.environ["URPF_CONSOLE_CASE"]

def prompt(value):
    print(value, end="", flush=True)
    return input()

assert prompt("Would you like to enter the initial configuration dialog? [yes/no]: ") == "no"
assert prompt("Would you like to terminate autoinstall? [yes]: ") == "yes"
assert prompt("Press RETURN to get started!") == ""
assert prompt("Router>") == "enable"
assert prompt("Router#") == "configure terminal"
assert prompt("Router(config)#") == "hostname ROSETTA-C8000V"

state = "ROSETTA-C8000V(config)#"
commands = [line.strip() for line in Path(os.environ["URPF_CFG"]).read_text().splitlines() if line.strip()]
rejected = set()
reject = {
    "v6-acl-defined": "ipv6 access-list ROSETTA-URPF-V6-EXCEPTIONS",
    "gi1-present": "interface GigabitEthernet1",
    "gi2-present": "interface GigabitEthernet2",
    "v4-strict": "ip verify unicast source reachable-via rx",
    "v6-strict": "ipv6 verify unicast source reachable-via rx",
    "v4-loose": "ip verify unicast source reachable-via any",
    "v6-loose-named-acl": "ipv6 verify unicast source reachable-via any ROSETTA-URPF-V6-EXCEPTIONS",
}
if case == "v6-acl-defined":
    commands = commands[:1] + commands[3:]
for key in ("gi1-present", "gi2-present"):
    if case == key:
        name = "interface GigabitEthernet" + key[2]
        start = commands.index(name)
        end = commands.index("exit", start) + 1
        commands = commands[:start + 1] + commands[end:]
# Each reply below already ends with its own prompt. Reprinting the prompt
# before input() can let Expect consume a stale prompt as the next response.
print(state, end="", flush=True)
for command in commands:
    assert input() == command, (state, command)
    if reject.get(case) == command:
        rejected.add(command)
        print("% Invalid input detected at '^' marker.")
        print(state, end="", flush=True)
        continue
    if command.startswith("ipv6 access-list "):
        state = "ROSETTA-C8000V(config-ipv6-acl)#"
    elif command.startswith("interface "):
        state = "ROSETTA-C8000V(config-if)#"
    elif command == "exit":
        state = "ROSETTA-C8000V(config)#"
    elif command == "end":
        state = "ROSETTA-C8000V#"
    print(state, end="", flush=True)

assert input() == "end"
state = "ROSETTA-C8000V#"
print(state, end="", flush=True)
assert input() == "terminal length 0"
print(state, end="", flush=True)
assert input() == "terminal width 512"
print(state, end="", flush=True)

first="show running-config | section ^ipv6 access-list ROSETTA-"
second="show running-config | section ipv6 access-list ROSETTA-URPF-V6-EXCEPTIONS$"
if case.startswith("filtered-"):
    for index,command in enumerate((first,second)):
        assert input()==command
        if case=="filtered-duplicate-echo":
            print(command)
        if case!="filtered-missing":
            header="ipv6 access-list ROSETTA-URPF-V6-EXCEPTIONS"
            if case=="filtered-wrong":
                header="ipv6 access-list OTHER"
            if case=="filtered-sgr":
                header="\x1b[32m"+header+"\x1b[0m   "
            print(header)
        number="" if case=="filtered-disagree" and index else "sequence 10 "
        print(" "+number+"permit ipv6 2001:DB8:2::/64 any")
        if case=="filtered-extra":
            print(" deny ipv6 any any")
        print(state,end="",flush=True)
else:
    if case!="v6-acl-defined":
        assert input()==first
        print("% Invalid input detected at '^' marker.")
        print(state,end="",flush=True)
    assert input() == "show running-config"
    if case == "repaint":
        print("console ready")
        print("\x1b[2Kshow running-config")
    if case == "before-parent":
        print("ipv6 access-list ROSETTA-URPF-V6-EXCEPTIONS")
    if case == "before-entry":
        print(" sequence 10 permit ipv6 2001:DB8:2::/64 any")
    if case == "before-error":
        print("% Invalid input detected")
    if case == "preamble-limit":
        for i in range(40):
            print("console ready")
    if case == "config-notice":
        print("*Dec 29 11:00:00.800: %SYS-5-CONFIG_I: Configured from console by console")
    print("Building configuration...")
    print("Current configuration : 4096 bytes")
    if case == "duplicate-frame":
        print("Current configuration : 1024 bytes")
    if case == "banner-echo":
        print("banner login ^C")
        print("ipv6 access-list ROSETTA-URPF-V6-EXCEPTIONS")
        print(" sequence 10 permit ipv6 2001:DB8:2::/64 any")
        print("^C")
    print("username private never-export")
    print("hostname ROSETTA-C8000V")
    if case=="premature-end":
        print("end")
    if "ipv6 access-list ROSETTA-URPF-V6-EXCEPTIONS" not in rejected:
        if case == "duplicate-header":
            print("ipv6 access-list ROSETTA-URPF-V6-EXCEPTIONS")
        elif case == "wrong-parent":
            print("ipv6 access-list OTHER-EXCEPTIONS")
            print(" sequence 10 permit ipv6 2001:DB8:2::/64 any")
            print("!")
            print("ipv6 access-list ROSETTA-URPF-V6-EXCEPTIONS")
        else:
            print("\x1b[32mipv6 access-list ROSETTA-URPF-V6-EXCEPTIONS\x1b[0m" if case == "banner-echo" else "ipv6 access-list ROSETTA-URPF-V6-EXCEPTIONS")
            ace = "sequence 10 permit ipv6 2001:DB8:2::/64 any" if case != "plain-ace" else "permit ipv6 2001:DB8:2::/64 any"
            if case == "wrong-case":
                ace = ace.replace("DB8", "db8")
            if case == "ansi-whitespace":
                print("\x1b[1m  sequence   10 permit ipv6 2001:DB8:2::/64 any  \x1b[0m")
            else:
                print(" " + ace)
            if case == "duplicate-ace":
                print(" " + ace)
            if case == "extra-ace":
                print(" deny ipv6 any any")
    print("!")
    print("interface GigabitEthernet1")
    print(" description LAB-URPF-STRICT-DUAL-STACK")
    print(" ip address 192.0.2.1 255.255.255.0")
    print(" ipv6 address 2001:DB8:1::1/64")
    if "ip verify unicast source reachable-via rx" not in rejected:
        print(" ip verify unicast source reachable-via rx")
    if "ipv6 verify unicast source reachable-via rx" not in rejected:
        print(" ipv6 verify unicast source reachable-via rx")
    print("!")
    print("interface GigabitEthernet2")
    print(" description LAB-URPF-LOOSE-DUAL-STACK")
    print(" ip address 198.51.100.1 255.255.255.0")
    print(" ipv6 address 2001:DB8:2::1/64")
    if "ip verify unicast source reachable-via any" not in rejected:
        print(" ip verify unicast source reachable-via any")
    if "ipv6 verify unicast source reachable-via any ROSETTA-URPF-V6-EXCEPTIONS" not in rejected:
        print(" ipv6 verify unicast source reachable-via any ROSETTA-URPF-V6-EXCEPTIONS")
    if case not in {"missing-end","premature-end"}:
        print("end")
    print("ROSETTA-C8000V#", end="", flush=True)


sections = {
    "show running-config | section interface GigabitEthernet1$": [
        "interface GigabitEthernet1", " description LAB-URPF-STRICT-DUAL-STACK",
        " ip address 192.0.2.1 255.255.255.0", " ipv6 address 2001:DB8:1::1/64",
        " ip verify unicast source reachable-via rx", " ipv6 verify unicast source reachable-via rx",
    ],
    "show running-config | section interface GigabitEthernet2$": [
        "interface GigabitEthernet2", " description LAB-URPF-LOOSE-DUAL-STACK",
        " ip address 198.51.100.1 255.255.255.0", " ipv6 address 2001:DB8:2::1/64",
        " ip verify unicast source reachable-via any",
        " ipv6 verify unicast source reachable-via any ROSETTA-URPF-V6-EXCEPTIONS",
    ],
}
for query, lines in sections.items():
    if case == "delayed-query":
        time.sleep(0.02)
    assert input() == query
    if (query.endswith("GigabitEthernet1$") and "interface GigabitEthernet1" in rejected) or (query.endswith("GigabitEthernet2$") and "interface GigabitEthernet2" in rejected):
        print("ROSETTA-C8000V#", end="", flush=True)
        continue
    for line in lines:
        if line.strip() in rejected:
            continue
        print(line)
    print("ROSETTA-C8000V#", end="", flush=True)
"""


def run_console(tmp_path: Path, case: str):
    emulator = tmp_path / "qemu-system-x86_64"
    emulator.write_text(CONSOLE, encoding="utf-8")
    emulator.chmod(0o700)
    capture = tmp_path / "urpf-readback.txt"
    result = subprocess.run(
        ["expect", "-f", str(RUNNER), "dummy.qcow2", str(capture)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "ROSETTA_C8000V_READBACK": "urpf",
            "URPF_CONSOLE_CASE": case,
            "URPF_CFG": str(ROOT / "lab/c8000v/urpf.cfg"),
        },
        capture_output=True,
        text=True,
        timeout=10,
    )
    return result, capture


@pytest.mark.parametrize(
    "case",
    [
        "sequence",
        "config-notice",
        "repaint",
        "filtered-both",
        "filtered-sgr",
        "plain-ace",
        "ansi-whitespace",
        "banner-echo",
        "delayed-query",
        "v6-acl-defined",
    ],
)
def test_acl_reader_accepts_only_one_ace_in_the_exact_framed_parent(tmp_path, case):
    result, capture = run_console(tmp_path, case)
    assert result.returncode == 0, result.stderr
    outcomes, body = replay_urpf.verify(capture.read_bytes())
    if case == "v6-acl-defined":
        assert outcomes["v6-acl-defined"] == "rejected"
        assert not any(line.startswith("ipv6 access-list ") for line in body)
    else:
        assert outcomes["v6-acl-defined"] == "confirmed"
        assert body[0] == replay_urpf.READBACK_ORDER[0]
        assert body[1] in {replay_urpf.READBACK_ORDER[1], replay_urpf.SEQUENCED}
    assert body.count("interface GigabitEthernet1") == 1
    assert body.count("interface GigabitEthernet2") == 1
    assert "never-export" not in result.stdout + result.stderr + capture.read_text()


@pytest.mark.parametrize(
    "case",
    [
        "wrong-parent",
        "duplicate-header",
        "duplicate-ace",
        "extra-ace",
        "wrong-case",
        "missing-end",
        "duplicate-frame",
        "premature-end",
        "before-parent",
        "before-entry",
        "before-error",
        "preamble-limit",
        "filtered-extra",
        "filtered-wrong",
        "filtered-missing",
        "filtered-disagree",
        "filtered-duplicate-echo",
    ],
)
def test_acl_reader_rejects_wrong_or_ambiguous_framed_readback(tmp_path, case):
    result, capture = run_console(tmp_path, case)
    assert result.returncode != 0
    assert not capture.exists()
    assert "never-export" not in result.stdout + result.stderr


def test_interface_queries_remain_separate_and_bounded(tmp_path):
    runner = (ROOT / "lab/c8000v/run-c8000v-urpf.exp").read_text(encoding="utf-8")
    assert "urpf_select_acl {ROSETTA-C8000V# *$}" in runner
    assert "urpf_capture_acl $prompt $expected $accepted" in runner
    assert (
        'urpf_capture_section "show running-config | section interface GigabitEthernet1$"' in runner
    )
    assert (
        'urpf_capture_section "show running-config | section interface GigabitEthernet2$"' in runner
    )
    result, capture = run_console(tmp_path, "sequence")
    assert result.returncode == 0, result.stderr
    _, body = replay_urpf.verify(capture.read_bytes())
    assert body.count("interface GigabitEthernet1") == 1
    assert body.count("interface GigabitEthernet2") == 1
