"""Strict offline verifier for the fixed C8000V IP SLA/static-route trial."""

from __future__ import annotations

import re
from pathlib import Path

from opennv_rosetta import ConfigError

SOURCE = Path(__file__).with_name("track.cfg")
HEADER = "Synthetic IOS XE tracking candidate:"
COMMAND_RESULTS = "Individual command acceptance results:"
READBACK_RESULTS = "Individual canonical readback results:"
EXPECTED = [
    "interface GigabitEthernet1",
    " description LAB-TRACK-PRIMARY-ETHERNET",
    " ip address 192.0.2.1 255.255.255.252",
    "interface GigabitEthernet2",
    " description LAB-TRACK-BACKUP-ETHERNET",
    " ip address 198.51.100.1 255.255.255.252",
    "ip sla 101",
    " icmp-echo 192.0.2.2 source-interface GigabitEthernet1",
    " frequency 10",
    " timeout 1000",
    "track 101 ip sla 101 reachability",
    "ip route 203.0.113.0 255.255.255.0 192.0.2.2 track 101",
    "ip route 203.0.113.0 255.255.255.0 198.51.100.2 250",
]
COMMAND_STATES = {
    "accepted", "rejected-invalid-input", "rejected-incomplete-command",
    "rejected-ambiguous-command", "rejected-command-error",
    "unconfirmed-context", "skipped-after-failure",
}
READBACK_STATES = {"matched", "not-present", "duplicate", "unavailable"}


def verify_status(raw: bytes) -> str:
    if raw == b"complete\n":
        return "complete"
    if raw == b"preexisting-track\n":
        return "preexisting-track"
    raise ConfigError("Invalid fixed tracking result status")


def verify(capture: bytes) -> dict[str, list[str]]:
    try:
        fixed = SOURCE.read_bytes()
    except OSError:
        raise ConfigError("Fixed tracking candidate is absent") from None
    if fixed != ("\n".join(EXPECTED) + "\n").encode("ascii"):
        raise ConfigError("Fixed tracking candidate changed")
    if (
        not capture.isascii() or len(capture) > 4096 or not capture.endswith(b"\n")
        or any(byte < 32 and byte not in (9, 10) or byte == 127 for byte in capture)
    ):
        raise ConfigError("Unexpected fixed tracking capture encoding or size")
    lines = capture.decode("ascii").splitlines()
    end = 1 + len(EXPECTED)
    commands_end = end + 1 + len(EXPECTED)
    readbacks_end = commands_end + 1 + len(EXPECTED)
    if (
        len(lines) != readbacks_end or lines[0] != HEADER
        or lines[1:end] != EXPECTED or lines[end] != COMMAND_RESULTS
        or lines[commands_end] != READBACK_RESULTS
    ):
        raise ConfigError("Unexpected fixed tracking artifact structure")
    commands, readbacks = [], []
    for index, line in enumerate(lines[end + 1:commands_end], 1):
        match = re.fullmatch(rf"command {index} ([a-z-]+)", line)
        if not match or match[1] not in COMMAND_STATES:
            raise ConfigError("Invalid tracking command result")
        commands.append(match[1])
    for index, line in enumerate(lines[commands_end + 1:readbacks_end], 1):
        match = re.fullmatch(rf"readback {index} ([a-z-]+)", line)
        if not match or match[1] not in READBACK_STATES:
            raise ConfigError("Invalid tracking readback result")
        readbacks.append(match[1])
    if "skipped-after-failure" in commands:
        first = commands.index("skipped-after-failure")
        if (
            first == 0
            or commands[first - 1] == "accepted"
            or any(c != "skipped-after-failure" for c in commands[first:])
        ):
            raise ConfigError("Invalid tracking skip sequence")
    return {"commands": commands, "readbacks": readbacks}


def matched(evidence: dict[str, list[str]]) -> bool:
    return (
        evidence["commands"] == ["accepted"] * len(EXPECTED)
        and evidence["readbacks"] == ["matched"] * len(EXPECTED)
    )


if __name__ == "__main__":
    import argparse
    import sys

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--status", type=Path, required=True)
    args = parser.parse_args()
    try:
        if verify_status(args.status.read_bytes()) != "complete":
            raise ConfigError("Tracking preflight did not pass")
        evidence = verify(args.capture.read_bytes())
    except (OSError, ConfigError, ValueError):
        print("C8000V tracking artifact rejected.", file=sys.stderr)
        raise SystemExit(1)
    if not matched(evidence):
        print("C8000V tracking capture valid. Command or readback unconfirmed.", file=sys.stderr)
        raise SystemExit(2)
    print("C8000V tracking artifact verified. All 13 commands and readbacks matched.")
