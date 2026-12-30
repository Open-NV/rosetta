"""Validate the private, fixed C8000V BFD command/readback projection."""

from __future__ import annotations

import argparse
from pathlib import Path

SOURCE = Path(__file__).with_name("bfd.cfg")
MARKER = "ROSETTA-C8000V BFD projection v1"
FIELDS = ("id", "status", "baseline", "first", "repeat")
COMMAND_IDS = {
    ("", "interface GigabitEthernet1"): "gi1-header",
    ("interface GigabitEthernet1", "ip address 192.0.2.2 255.255.255.252"): "gi1-address",
    ("interface GigabitEthernet1", "no ip redirects"): "gi1-redirects",
    ("interface GigabitEthernet1", "bfd interval 300 min_rx 300 multiplier 3"): "gi1-interval",
    ("interface GigabitEthernet1", "no bfd echo"): "gi1-echo",
    ("", "interface GigabitEthernet2"): "gi2-header",
    ("interface GigabitEthernet2", "ip address 203.0.113.1 255.255.255.0"): "gi2-address",
    ("interface GigabitEthernet2", "no ip redirects"): "gi2-redirects",
    ("interface GigabitEthernet2", "bfd interval 500 min_rx 500 multiplier 5"): "gi2-interval",
    ("interface GigabitEthernet2", "bfd echo"): "gi2-echo",
}
STATUS = {
    "accepted",
    "rejected",
    "error",
    "preexisting",
    "parent-rejected",
    "parent-error",
    "blocked-prerequisite",
}


def rows() -> list[tuple[str, str, str]]:
    """Return the exact fixed command rows represented by bfd.cfg."""
    text = SOURCE.read_text(encoding="ascii")
    expected = (
        "interface GigabitEthernet1\n"
        " ip address 192.0.2.2 255.255.255.252\n"
        " no ip redirects\n"
        " bfd interval 300 min_rx 300 multiplier 3\n"
        " no bfd echo\n"
        " exit\n"
        "interface GigabitEthernet2\n"
        " ip address 203.0.113.1 255.255.255.0\n"
        " no ip redirects\n"
        " bfd interval 500 min_rx 500 multiplier 5\n"
        " bfd echo\n"
        " exit\n"
    )
    if text != expected:
        raise ValueError("fixed BFD plan changed")
    result = []
    parent = ""
    for line in text.splitlines():
        if line.strip() == "exit":
            parent = ""
        elif line.startswith("interface "):
            parent = ""
            key = (parent, line)
            result.append((COMMAND_IDS[key], parent, line))
            parent = line
        else:
            command = line.strip()
            key = (parent, command)
            if key not in COMMAND_IDS:
                raise ValueError("unexpected fixed BFD command")
            result.append((COMMAND_IDS[key], parent, command))
    if len(result) != len(COMMAND_IDS):
        raise ValueError("incomplete fixed BFD plan")
    return result


def _observation(value: str) -> bool:
    if value not in {"0", "1"}:
        raise ValueError("invalid BFD readback observation")
    return value == "1"


def verify(data: bytes) -> tuple[dict[str, str], dict[str, str]]:
    if (
        not data.isascii()
        or len(data) > 4096
        or not data.endswith(b"\n")
        or any(ch != 10 and not 32 <= ch <= 126 for ch in data)
    ):
        raise ValueError("invalid BFD projection size or encoding")
    expected = rows()
    lines = data.decode("ascii").splitlines()
    if len(lines) != len(expected) + 1 or lines[0] != MARKER:
        raise ValueError("missing or extra fixed BFD rows")

    outcomes: dict[str, str] = {}
    statuses: dict[str, str] = {}
    for expected_row, line in zip(expected, lines[1:], strict=True):
        fields = line.split("|")
        if len(fields) != len(FIELDS):
            raise ValueError("malformed BFD result row")
        row_id, status, baseline_raw, first_raw, repeat_raw = fields
        if row_id != expected_row[0] or status not in STATUS:
            raise ValueError("unknown or reordered BFD result")
        baseline, first, repeat = map(_observation, (baseline_raw, first_raw, repeat_raw))
        if status == "preexisting" and not baseline:
            raise ValueError("preexisting BFD result lacks baseline evidence")
        if status == "accepted" and baseline and expected_row[1] != "":
            raise ValueError("accepted BFD command was already present at baseline")

        if expected_row[1] == "":
            # fixed_scan discards frames without either original Ethernet port.
            if not (baseline and first and repeat):
                raise ValueError("incomplete BFD interface anchor")
            if status not in {"accepted", "rejected", "error"}:
                raise ValueError("invalid BFD interface-header status")
        else:
            parent_status = statuses[
                "gi1-header" if expected_row[1].endswith("1") else "gi2-header"
            ]
            if parent_status != "accepted":
                if status != f"parent-{parent_status}":
                    raise ValueError("BFD child sent after unsuccessful interface header")
            elif status.startswith("parent-"):
                raise ValueError("BFD child has an unexplained parent status")
            elif baseline and status != "preexisting":
                raise ValueError("BFD child was already present at baseline")
            elif not baseline:
                prefix, setting = row_id.split("-")
                ready = {"accepted", "preexisting"}
                blocked = setting == "echo" and (
                    statuses[f"{prefix}-interval"] not in ready
                    or (prefix == "gi2" and statuses["gi2-redirects"] not in ready)
                )
                if blocked != (status == "blocked-prerequisite"):
                    raise ValueError("BFD command inconsistent with prerequisite status")
        statuses[row_id] = status

        if status == "preexisting":
            outcome = "preexisting-stable" if first and repeat else "preexisting-changed"
        elif status == "accepted":
            if first and repeat:
                outcome = "observed-stable"
            elif not first and not repeat:
                outcome = "accepted-unobserved"
            else:
                outcome = "accepted-readback-unstable"
        elif status == "rejected":
            outcome = "rejected-observed" if first or repeat else "rejected"
        elif status == "error":
            outcome = "error-observed" if first or repeat else "error"
        else:
            outcome = status
        outcomes[row_id] = outcome
    return outcomes, statuses


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("capture", type=Path, help="private BFD projection file")
    args = cli.parse_args()
    try:
        with args.capture.open("rb") as stream:
            outcomes, _ = verify(stream.read(4097))
    except (OSError, ValueError):
        cli.exit(1, "Absent or invalid BFD projection.\n")
    counts: dict[str, int] = {}
    for outcome in outcomes.values():
        counts[outcome] = counts.get(outcome, 0) + 1
    print("Validated fixed BFD projection:", counts)


if __name__ == "__main__":
    main()
