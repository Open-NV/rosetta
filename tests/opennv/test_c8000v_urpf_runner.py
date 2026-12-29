"""Offline checks for the fixed C8000V dual-stack uRPF runner."""

from __future__ import annotations

import pytest

from lab.c8000v import replay_urpf
from opennv_rosetta import ConfigError


def capture(outcomes: dict[str, str]) -> bytes:
    lines = [f"Probe {key} {outcomes[key]}" for key in replay_urpf.PROBES]
    lines.extend(
        [
            replay_urpf.INPUT,
            *replay_urpf.input_commands(outcomes),
            "terminal length 0",
            "terminal width 512",
            replay_urpf.OUTPUT,
        ]
    )
    section = ""
    for line in replay_urpf.READBACK_ORDER:
        if line.startswith("ipv6 access-list"):
            section = "acl"
        elif line == "interface GigabitEthernet1":
            section = "gi1"
        elif line == "interface GigabitEthernet2":
            section = "gi2"
        if (
            (section == "acl" and outcomes["v6-acl-defined"] == "rejected")
            or (section == "gi1" and outcomes["gi1-present"] == "rejected")
            or (section == "gi2" and outcomes["gi2-present"] == "rejected")
        ):
            continue
        if line.strip().startswith("ip verify") or line.strip().startswith("ipv6 verify"):
            command = line.strip()
            if any(
                command == value
                for key, value in replay_urpf.PROBES.items()
                if outcomes[key] == "rejected"
            ):
                continue
        lines.append(line)
    return ("\n".join(lines) + "\n").encode("ascii")


def test_urpf_replay_keeps_independent_probe_results_and_allowlisted_projection():
    outcomes = {
        "v6-acl-defined": "confirmed",
        "gi1-present": "confirmed",
        "gi2-present": "confirmed",
        "v4-strict": "confirmed",
        "v6-strict": "rejected",
        "v4-loose": "confirmed",
        "v6-loose-named-acl": "confirmed",
    }
    verified, body = replay_urpf.verify(capture(outcomes))
    assert verified == outcomes
    assert " ipv6 verify unicast source reachable-via rx" not in body
    assert " ipv6 verify unicast source reachable-via any ROSETTA-URPF-V6-EXCEPTIONS" in body
    assert "NEVER-EXPORT" not in "\n".join(body)


def test_urpf_replay_allows_canonical_command_order_within_each_parent_only():
    outcomes = {key: "confirmed" for key in replay_urpf.PROBES}
    lines = capture(outcomes).decode("ascii").splitlines()
    body_start = lines.index(replay_urpf.OUTPUT) + 1
    start = lines.index("interface GigabitEthernet1", body_start)
    end = lines.index("interface GigabitEthernet2", body_start)
    lines[start + 1 : end] = reversed(lines[start + 1 : end])
    replay_urpf.verify(("\n".join(lines) + "\n").encode("ascii"))

    lines = capture(outcomes).decode("ascii").splitlines()
    body_start = lines.index(replay_urpf.OUTPUT) + 1
    start = lines.index("interface GigabitEthernet1", body_start)
    end = lines.index("interface GigabitEthernet2", body_start)
    line = lines.pop(start + 1)
    end -= 1
    lines.insert(end + 1, line)
    with pytest.raises(ConfigError):
        replay_urpf.verify(("\n".join(lines) + "\n").encode("ascii"))


@pytest.mark.parametrize(
    "mutation", ["status", "command", "duplicate", "unknown", "truncated", "oversized"]
)
def test_urpf_replay_rejects_tampered_or_unsafe_capture(mutation):
    data = capture({key: "confirmed" for key in replay_urpf.PROBES})
    if mutation == "status":
        data = data.replace(b"Probe v4-strict confirmed", b"Probe v4-strict ignored", 1)
    elif mutation == "command":
        data = data.replace(b"reachable-via rx", b"reachable-via any", 1)
    elif mutation == "duplicate":
        data += b" ip verify unicast source reachable-via rx\n"
    elif mutation == "unknown":
        data += b"username SECRET never-export\n"
    elif mutation == "truncated":
        data = data[:-20]
    else:
        data = b"A" * 4097
    with pytest.raises(ConfigError):
        replay_urpf.verify(data)


def test_runner_is_fixed_and_uses_only_private_c8000v_guest_links():
    from pathlib import Path

    root = Path(__file__).parents[2]
    runner = (root / "lab/c8000v/run-c8000v-urpf.exp").read_text()
    cfg = (root / "lab/c8000v/urpf.cfg").read_text()
    container = (root / "lab/c8000v/run-container.sh").read_text()
    dockerfile = (root / "lab/c8000v/Dockerfile").read_text()
    assert "interface GigabitEthernet1" in runner and "interface GigabitEthernet2" in runner
    assert "ipv6 verify unicast source reachable-via any ROSETTA-URPF-V6-EXCEPTIONS" in cfg
    assert "ip verify unicast source reachable-via rx" in cfg
    assert "ip verify unicast source reachable-via any" in cfg
    assert "--network none" in (root / "lab/c8000v/run.sh").read_text()
    assert '"${ROSETTA_C8000V_READBACK:-scoped}" = urpf' in container
    assert "COPY urpf.cfg run-c8000v-urpf.exp replay_urpf.py /lab/" in dockerfile
    assert "exec " not in runner and "interact" not in runner


@pytest.mark.parametrize(
    "rejected_probe",
    [
        None,
        "v6-acl-defined",
        "gi1-present",
        "gi2-present",
        "v4-strict",
        "v6-strict",
        "v4-loose",
        "v6-loose-named-acl",
    ],
)
def test_synthetic_expect_console_preserves_independent_urpf_results(tmp_path, rejected_probe):
    import os
    import shutil
    import subprocess
    from pathlib import Path

    if not shutil.which("expect"):
        pytest.skip("requires Tcl Expect")
    root = Path(__file__).parents[2]
    emulator = tmp_path / "qemu-system-x86_64"
    emulator.write_text(
        """#!/usr/bin/env python3
import os
from pathlib import Path
scenario = os.environ["URPF_REJECT"]
def prompt(value):
    print(value, end="", flush=True)
    return input()
print("Cisco IOS XE Software, Version synthetic")
assert prompt("Would you like to enter the initial configuration dialog? [yes/no]: ") == "no"
assert prompt("Would you like to terminate autoinstall? [yes]: ") == "yes"
assert prompt("Press RETURN to get started!") == ""
assert prompt("Router>") == "enable"
assert prompt("Router#") == "configure terminal"
assert prompt("Router(config)#") == "hostname ROSETTA-C8000V"
state = "ROSETTA-C8000V(config)#"
commands = [line.strip() for line in Path(os.environ["URPF_CFG"]).read_text().splitlines() if line.strip()]
if scenario == "v6-acl-defined":
    commands = commands[:1] + commands[3:]
for interface_key in ("gi1-present", "gi2-present"):
    if scenario == interface_key:
        interface = "interface GigabitEthernet" + interface_key[2]
        start = commands.index(interface)
        end = commands.index("exit", start) + 1
        commands = commands[:start + 1] + commands[end:]
probe = {
    "ipv6 access-list ROSETTA-URPF-V6-EXCEPTIONS": "v6-acl-defined",
    "interface GigabitEthernet1": "gi1-present",
    "interface GigabitEthernet2": "gi2-present",
    "ip verify unicast source reachable-via rx": "v4-strict",
    "ipv6 verify unicast source reachable-via rx": "v6-strict",
    "ip verify unicast source reachable-via any": "v4-loose",
    "ipv6 verify unicast source reachable-via any ROSETTA-URPF-V6-EXCEPTIONS": "v6-loose-named-acl",
}
rejected = set()
for command in commands:
    assert prompt(state) == command, (state, command)
    if probe.get(command) == scenario:
        rejected.add(command)
        print("% Invalid input detected")
        print(state, end="", flush=True)
        continue
    if command.startswith("ipv6 access-list "):
        state = "ROSETTA-C8000V(config-ipv6-acl)#"
    elif command == "exit":
        state = "ROSETTA-C8000V(config)#"
    elif command.startswith("interface "):
        state = "ROSETTA-C8000V(config-if)#"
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
if scenario != "v6-acl-defined":
    assert input() == "show running-config | section ^ipv6 access-list ROSETTA-"
    print("% Invalid input detected at '^' marker.")
    print(state, end="", flush=True)
assert input() == "show running-config"
print("Building configuration...")
print("Current configuration : 4096 bytes")
print("hostname ROSETTA-C8000V")
if "ipv6 access-list ROSETTA-URPF-V6-EXCEPTIONS" not in rejected:
    print("ipv6 access-list ROSETTA-URPF-V6-EXCEPTIONS")
    print(" permit ipv6 2001:DB8:2::/64 any")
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
print("end")
print(state, end="", flush=True)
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
    assert input() == query
    for line in lines:
        if scenario == "v6-acl-defined" and query.startswith("show running-config | section ipv6 access-list"):
            continue
        if scenario == "gi1-present" and query.startswith("show running-config | section interface GigabitEthernet1"):
            continue
        if scenario == "gi2-present" and query.startswith("show running-config | section interface GigabitEthernet2"):
            continue
        command = line.strip()
        if command in rejected:
            continue
        print(line)
    print("ROSETTA-C8000V#", end="", flush=True)
""",
        encoding="utf-8",
    )
    emulator.chmod(0o700)
    capture_path = tmp_path / "urpf-readback.txt"
    result = subprocess.run(
        ["expect", "-f", str(root / "lab/c8000v/run-c8000v.exp"), "dummy.qcow2", str(capture_path)],
        env={
            **os.environ,
            "PATH": str(tmp_path) + os.pathsep + os.environ["PATH"],
            "ROSETTA_C8000V_READBACK": "urpf",
            "URPF_REJECT": rejected_probe or "none",
            "URPF_CFG": str(root / "lab/c8000v/urpf.cfg"),
        },
        text=True,
        capture_output=True,
        timeout=8,
    )
    assert result.returncode == 0, result.stderr
    outcomes, body = replay_urpf.verify(capture_path.read_bytes())
    expected = {
        key: (
            "rejected"
            if key == rejected_probe
            or (rejected_probe == "gi1-present" and key in {"v4-strict", "v6-strict"})
            or (rejected_probe == "gi2-present" and key in {"v4-loose", "v6-loose-named-acl"})
            else "confirmed"
        )
        for key in replay_urpf.PROBES
    }
    assert outcomes == expected
    if rejected_probe:
        assert f" {replay_urpf.PROBES[rejected_probe]}" not in body
    assert "NEVER-EXPORT" not in result.stdout + result.stderr


def test_numbered_permit_and_section_ownership():
    raw = capture(dict.fromkeys(replay_urpf.PROBES, "confirmed"))
    plain = replay_urpf.READBACK_ORDER[1].encode()
    numbered = replay_urpf.SEQUENCED.encode()
    before, after = raw.split(replay_urpf.OUTPUT.encode())
    prefix = before + replay_urpf.OUTPUT.encode()
    _, lines = replay_urpf.verify(prefix + after.replace(plain, numbered))
    assert lines[1] == numbered.decode()
    for bad in [
        after.replace(plain, plain + b"\n" + numbered),
        after.replace(plain, numbered.replace(b"10 ", b"20 ")),
        after.replace(b"192.0.2.1", b"203.0.113.7"),
        after.replace(b"\n", b"\v"),
        after[:-1],
    ]:
        with pytest.raises(ConfigError):
            replay_urpf.verify(prefix + bad)
    a, b = [b" " + replay_urpf.PROBES[k].encode() for k in ("v4-strict", "v4-loose")]
    with pytest.raises(ConfigError):
        replay_urpf.verify(prefix + after.replace(a, b"$").replace(b, a).replace(b"$", b))
