"""Check the bounded, sanitized C8000V MPLS/uRPF projection."""

from __future__ import annotations

import argparse
from pathlib import Path

from opennv_rosetta import ConfigError

SOURCE = Path(__file__).with_name("mpls.cfg")
INPUT = "Synthetic CLI input confirmed by IOS XE prompts:"
OUTPUT = "Allowlisted lines matched while streaming full show running-config output:"
EXPECTED = [
    "hostname ROSETTA-C8000V",
    "mpls ldp router-id Loopback102",
    "interface Loopback102",
    " description LAB-MPLS-LDP-ID",
    " ip address 198.51.100.102 255.255.255.255",
    "interface GigabitEthernet1",
    " description LAB-MPLS-URPF-DOCUMENTATION-LINK",
    " ip address 192.0.2.0 255.255.255.254",
    " ip verify unicast source reachable-via rx",
    " mpls ip",
]


def input_commands() -> list[str]:
    commands = ["configure terminal"]
    for row in SOURCE.read_text(encoding="ascii").splitlines():
        if row == "hostname ROSETTA-C8000V":
            commands.append(row)
        elif row == "!":
            commands.append("exit")
        else:
            commands.append(row.strip())
    commands.append("end")
    return commands


def verify(capture: bytes) -> str:
    if len(capture) > 4096 or not capture.isascii():
        raise ConfigError("Unexpected capture size or encoding")
    commands = input_commands()
    header = "\n".join([INPUT, *commands, "terminal length 0", OUTPUT]) + "\n"
    if len(commands) != 16 or not capture.startswith(header.encode("ascii")):
        raise ConfigError("Wrong CLI input sequence")
    body = capture[len(header) :].decode("ascii")
    if body != "".join(f"{line}\n" for line in EXPECTED):
        raise ConfigError("Unrecognized MPLS/uRPF projection")
    return body


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("capture", type=Path)
    args = cli.parse_args()
    try:
        with args.capture.open("rb") as stream:
            verify(stream.read(4097))
    except (OSError, ConfigError, ValueError):
        cli.exit(1, "Absent or invalid filtered MPLS/uRPF artifact.\n")
    print(
        "16 config inputs and 10 selected lines matched. LDP peer and forwarding state remain unverified."
    )


if __name__ == "__main__":
    main()
