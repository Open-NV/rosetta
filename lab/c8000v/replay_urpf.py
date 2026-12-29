"""Strict replay of a fixed dual-stack C8000V uRPF CLI observation."""

from __future__ import annotations

import argparse
from pathlib import Path

from opennv_rosetta import ConfigError

SOURCE = Path(__file__).with_name("urpf.cfg")
PROBES = {
    "v6-acl-defined": "ipv6 access-list ROSETTA-URPF-V6-EXCEPTIONS",
    "gi1-present": "interface GigabitEthernet1",
    "v4-strict": "ip verify unicast source reachable-via rx",
    "v6-strict": "ipv6 verify unicast source reachable-via rx",
    "gi2-present": "interface GigabitEthernet2",
    "v4-loose": "ip verify unicast source reachable-via any",
    "v6-loose-named-acl": "ipv6 verify unicast source reachable-via any ROSETTA-URPF-V6-EXCEPTIONS",
}
INPUT = "Candidate commands sent in fixed order:"
OUTPUT = "Allowlisted uRPF running-config lines matched:"
READBACK_ORDER = [
    "ipv6 access-list ROSETTA-URPF-V6-EXCEPTIONS",
    " permit ipv6 2001:DB8:2::/64 any",
    "interface GigabitEthernet1",
    " description LAB-URPF-STRICT-DUAL-STACK",
    " ip address 192.0.2.1 255.255.255.0",
    " ipv6 address 2001:DB8:1::1/64",
    " ip verify unicast source reachable-via rx",
    " ipv6 verify unicast source reachable-via rx",
    "interface GigabitEthernet2",
    " description LAB-URPF-LOOSE-DUAL-STACK",
    " ip address 198.51.100.1 255.255.255.0",
    " ipv6 address 2001:DB8:2::1/64",
    " ip verify unicast source reachable-via any",
    " ipv6 verify unicast source reachable-via any ROSETTA-URPF-V6-EXCEPTIONS",
]
SEQUENCED = " sequence 10" + READBACK_ORDER[1]
ALLOWED_READBACK = {*READBACK_ORDER, SEQUENCED}


def input_commands(outcomes: dict[str, str] | None = None) -> list[str]:
    commands = [
        line.strip() for line in SOURCE.read_text(encoding="ascii").splitlines() if line.strip()
    ]
    if outcomes is not None and outcomes["v6-acl-defined"] == "rejected":
        commands = [commands[0], *commands[3:]]
    if outcomes is not None:
        for key in ("gi1-present", "gi2-present"):
            if outcomes[key] == "rejected":
                interface = "interface GigabitEthernet" + key[2]
                start = commands.index(interface)
                end = commands.index("exit", start) + 1
                commands = [*commands[: start + 1], *commands[end:]]
    return [
        *commands,
        "end",
    ]


def verify(data: bytes) -> tuple[dict[str, str], list[str]]:
    if (
        not data.isascii()
        or len(data) > 4096
        or not data.endswith(b"\n")
        or any(ch != 10 and not 32 <= ch <= 126 for ch in data)
    ):
        raise ConfigError("Invalid uRPF capture size or encoding")
    raw = data.decode("ascii")
    lines = raw.splitlines()
    if len(lines) < len(PROBES) + 2:
        raise ConfigError("Missing uRPF probe results")
    outcomes: dict[str, str] = {}
    for key, line in zip(PROBES, lines[: len(PROBES)], strict=True):
        if line not in (f"Probe {key} confirmed", f"Probe {key} rejected"):
            raise ConfigError("Invalid uRPF probe result")
        outcomes[key] = line.split()[-1]
    if lines[len(PROBES)] != INPUT:
        raise ConfigError("Missing fixed uRPF input marker")
    expected_commands = input_commands(outcomes)
    if lines[len(PROBES) + 1 : len(PROBES) + 1 + len(expected_commands)] != expected_commands:
        raise ConfigError("uRPF candidate command sequence changed")
    cursor = len(PROBES) + 1 + len(expected_commands)
    if lines[cursor : cursor + 3] != ["terminal length 0", "terminal width 512", OUTPUT]:
        raise ConfigError("Missing bounded uRPF readback markers")
    body = lines[cursor + 3 :]
    if any(line not in ALLOWED_READBACK for line in body):
        raise ConfigError("Unexpected uRPF readback line")
    if len(body) != len(set(body)):
        raise ConfigError("Duplicate uRPF readback line")
    expected_sections: list[tuple[str, set[str]]] = []
    if outcomes["v6-acl-defined"] == "confirmed":
        expected_sections.append(
            ("acl", {READBACK_ORDER[0], SEQUENCED if SEQUENCED in body else READBACK_ORDER[1]})
        )
    if outcomes["gi1-present"] == "confirmed":
        expected_sections.append(("gi1", set(READBACK_ORDER[2:8])))
    if outcomes["gi2-present"] == "confirmed":
        expected_sections.append(("gi2", set(READBACK_ORDER[8:])))
    for key, command in PROBES.items():
        if outcomes[key] == "rejected" and key not in {
            "v6-acl-defined",
            "gi1-present",
            "gi2-present",
        }:
            section_name = "gi1" if key in {"v4-strict", "v6-strict"} else "gi2"
            for name, lines in expected_sections:
                if name == section_name:
                    lines.discard(f" {command}")
        elif (
            outcomes[key] == "confirmed"
            and (
                command
                if key in {"v6-acl-defined", "gi1-present", "gi2-present"}
                else f" {command}"
            )
            not in body
        ):
            raise ConfigError("uRPF probe accepted but canonical readback is absent")
    actual_sections: list[tuple[str, set[str]]] = []
    for line in body:
        if line == READBACK_ORDER[0]:
            actual_sections.append(("acl", {line}))
        elif line == READBACK_ORDER[2]:
            actual_sections.append(("gi1", {line}))
        elif line == READBACK_ORDER[8]:
            actual_sections.append(("gi2", {line}))
        elif actual_sections:
            actual_sections[-1][1].add(line)
        else:
            raise ConfigError("uRPF readback line appeared before its parent section")
    if len(actual_sections) != len(expected_sections):
        raise ConfigError("uRPF canonical readback has missing interface or ACL sections")
    for (actual_name, actual_lines), (expected_name, expected_lines) in zip(
        actual_sections, expected_sections, strict=True
    ):
        if actual_name != expected_name or actual_lines != expected_lines:
            raise ConfigError(
                "uRPF canonical readback has misplaced, missing, or out-of-order lines"
            )
    return outcomes, body


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("capture", type=Path)
    args = cli.parse_args()
    try:
        with args.capture.open("rb") as stream:
            outcomes, body = verify(stream.read(4097))
    except (ValueError, OSError):
        cli.exit(1, "Absent or invalid uRPF evidence.\n")
    print(f"{len(body)} allowlisted lines matched.", outcomes)


if __name__ == "__main__":
    main()
