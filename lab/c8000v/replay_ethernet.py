"""Validate fixed console outcomes and a bounded Ethernet readback."""

from __future__ import annotations

import argparse
from pathlib import Path

from lab.c8000v.replay_mpls import EXPECTED, INPUT, OUTPUT
from opennv_rosetta import ConfigError

SOURCE = Path(__file__).with_name("ethernet.cfg")
PROBES = {
    "urpf": "ip verify unicast source reachable-via rx",
    "mpls": "mpls ip",
    "ldp": "mpls ldp router-id Loopback102",
}


def input_commands():
    return [
        "configure terminal",
        *[
            "exit" if line == "!" else line.strip()
            for line in SOURCE.read_text(encoding="ascii").splitlines()
        ],
        "end",
    ]


def verify(data: bytes) -> tuple[dict[str, str], str]:
    if not data.isascii() or len(data) > 4096:
        raise ConfigError("Invalid Ethernet capture size or encoding")
    raw = data.decode("ascii")
    lines = raw.splitlines()
    outcomes = {}
    if len(lines) < 3:
        raise ConfigError("Missing Ethernet probe results")
    for key, line in zip(PROBES, lines[:3], strict=True):
        if line not in (f"Probe {key} confirmed", f"Probe {key} rejected"):
            raise ConfigError("Invalid Ethernet probe result")
        outcomes[key] = line.split()[-1]
    rejected = {PROBES[key] for key, value in outcomes.items() if value == "rejected"}
    commands = [line for line in input_commands() if line not in rejected]
    body = "".join(line + "\n" for line in EXPECTED if line.strip() not in rejected)
    expected = "\n".join([*lines[:3], INPUT, *commands, "terminal length 0", OUTPUT]) + "\n" + body
    if raw != expected:
        raise ConfigError("Ethernet input and observed projection disagree")
    return outcomes, body


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("capture", type=Path)
    args = cli.parse_args()
    try:
        with args.capture.open("rb") as stream:
            outcomes, body = verify(stream.read(4097))
    except (ValueError, OSError):
        cli.exit(1, "Absent or invalid Ethernet evidence.\n")
    print(f"{len(body.splitlines())} lines matched.", outcomes)


if __name__ == "__main__":
    main()
