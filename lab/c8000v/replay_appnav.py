"""Replay the bounded C8000V AppNav command/readback projection."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

PLAN = Path(__file__).with_name("appnav.psv")
PLAN_SHA256 = "bde7c9ae6edc7717e766a33023ca4002eefc8e1844513e6064bd90e64637bd15"
STATUSES = {"accepted", "rejected", "error", "unchanged", "skipped"}


def _plan() -> list[tuple[str, str]]:
    data = PLAN.read_bytes()
    if hashlib.sha256(data).hexdigest() != PLAN_SHA256:
        raise ValueError("unrecognized AppNav plan")
    try:
        rows = [line.split("|") for line in data.decode("ascii").splitlines()]
    except UnicodeDecodeError as exc:
        raise ValueError("invalid AppNav plan encoding") from exc
    if len(rows) != 15 or any(len(row) != 4 for row in rows):
        raise ValueError("invalid AppNav plan shape")
    return [(row[0], row[1]) for row in rows]


def replay(text: str) -> dict:
    """Validate a selected projection and return statuses and two readbacks.

    The result deliberately keeps command prompt outcomes separate from
    presence in each running-config readback.
    """
    if not isinstance(text, str) or len(text) > 2048 or not text.isascii():
        raise ValueError("invalid AppNav projection size or encoding")
    if not text.endswith("\n") or any(ord(c) < 32 and c != "\n" for c in text):
        raise ValueError("invalid AppNav projection framing")
    lines = text[:-1].split("\n")
    if len(lines) != 17:
        raise ValueError("incomplete or extra AppNav projection rows")

    expected = _plan()
    by_status = {status: [] for status in sorted(STATUSES)}
    states: dict[str, str] = {}
    for (row_id, parent), line in zip(expected, lines[:15], strict=True):
        fields = line.split("|")
        if len(fields) != 3:
            raise ValueError("malformed AppNav command row")
        actual_id, status = fields[1], fields[2]
        if fields[0] != "command" or actual_id != row_id or status not in STATUSES:
            raise ValueError("unknown or reordered AppNav command row")
        if parent == "global" and status == "skipped":
            raise ValueError("AppNav top-level command cannot be skipped")
        if parent != "global":
            parent_ok = states[parent] == "accepted"
            if (status == "skipped") == parent_ok:
                raise ValueError("AppNav child status conflicts with parent decision")
        states[row_id] = status
        by_status[status].append(row_id)

    readback: dict[str, list[str]] = {}
    known = {row_id for row_id, _ in expected}
    for line, stage in zip(lines[15:], ("first", "repeat"), strict=True):
        fields = line.split("|")
        if len(fields) != 3 or fields[:2] != ["read", stage]:
            raise ValueError("malformed or reordered AppNav readback")
        ids = [] if fields[2] == "" else fields[2].split(",")
        if any(item not in known for item in ids) or len(ids) != len(set(ids)):
            raise ValueError("unknown or duplicate AppNav readback id")
        readback[stage] = ids
    return {"by_status": by_status, "readback": readback}


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("projection", type=Path)
    args = cli.parse_args()
    try:
        data = args.projection.read_bytes()
        if len(data) > 2048:
            raise ValueError("projection too large")
        result = replay(data.decode("ascii"))
    except (OSError, UnicodeDecodeError, ValueError):
        cli.exit(1, "Absent or invalid AppNav projection.\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
