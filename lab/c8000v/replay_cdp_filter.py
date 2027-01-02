"""Validate the bounded C8000V CDP TLV filter projection."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

PLAN = Path(__file__).with_name("cdp-filter.psv")
PLAN_SHA256 = "5728a5b4631fa40ee1cabef23b6253469475d95e018f418e2e90eb2d3bb06c0d"
STATUSES = {"accepted", "rejected", "error", "unchanged", "skipped"}
ROWS = [
    ("global-list", "global"),
    ("global-platform", "global-list"),
    ("global-capability", "global-list"),
    ("global-cos", "global-list"),
    ("global-exit", "global-list"),
    ("global-apply", "global"),
    ("edge-list", "global"),
    ("edge-version", "edge-list"),
    ("edge-native-vlan", "edge-list"),
    ("edge-mgmt-address", "edge-list"),
    ("edge-exit", "edge-list"),
    ("interface", "global"),
    ("interface-apply", "interface"),
]
SCOPED_LINES = {
    "global-list": ("global", "cdp tlv-list LAB-GLOBAL"),
    "global-platform": ("global-list", "platform"),
    "global-capability": ("global-list", "capability"),
    "global-cos": ("global-list", "cos"),
    "global-apply": ("global", "cdp filter-tlv-list LAB-GLOBAL"),
    "edge-list": ("global", "cdp tlv-list LAB-EDGE"),
    "edge-version": ("edge-list", "version"),
    "edge-native-vlan": ("edge-list", "native-vlan"),
    "edge-mgmt-address": ("edge-list", "mgmt-address"),
    "interface": ("global", "interface GigabitEthernet1"),
    "interface-apply": ("interface", "cdp filter-tlv-list LAB-EDGE"),
}


def _plan() -> None:
    data = PLAN.read_bytes()
    if hashlib.sha256(data).hexdigest() != PLAN_SHA256:
        raise ValueError("unrecognized CDP filter plan")
    rows = [line.split("|") for line in data.decode("ascii").splitlines()]
    expected = [[key, SCOPED_LINES[key][1] if key in SCOPED_LINES else "exit"] for key, _ in ROWS]
    if rows != expected:
        raise ValueError("invalid CDP filter plan")


def select_readback(text: str) -> list[str]:
    """Select only exact planned lines under their expected config parent."""
    if not isinstance(text, str) or not text.isascii() or len(text) > 16000:
        raise ValueError("invalid CDP readback size or encoding")
    scope = "global"
    selected: list[str] = []
    reverse = {(parent, line): row_id for row_id, (parent, line) in SCOPED_LINES.items()}
    for raw in text.splitlines():
        if not raw.strip():
            continue
        if not raw[0].isspace():
            row_id = reverse.get(("global", raw.rstrip()))
            scope = row_id if row_id in {"global-list", "edge-list", "interface"} else "global"
        elif scope != "global" and raw.startswith(" ") and not raw[1].isspace():
            row_id = reverse.get((scope, raw.strip()))
        else:
            continue
        if row_id:
            selected.append(row_id)
    if len(selected) != len(set(selected)):
        raise ValueError("duplicate CDP readback line")
    return selected


def parse_read(line, stage):
    known = set(SCOPED_LINES)
    fields = line.split("|")
    if len(fields) != 3 or fields[:2] != ["read", stage]:
        raise ValueError("Malformed CDP readback phase")
    ids = fields[2].split(",") if fields[2] else []
    if not set(ids) <= known or len(ids) != len(set(ids)):
        raise ValueError("malformed or invalid CDP readback")
    scope = "global"
    for row_id in ids:
        expected = SCOPED_LINES[row_id][0]
        if expected == "global":
            scope = row_id if row_id in {"interface", "global-list", "edge-list"} else "global"
        elif expected != scope:
            raise ValueError("CDP readback outside its configured scope")
    return ids


def replay(text: str) -> dict:
    """Validate command outcomes and scoped selected-read observations."""
    _plan()
    if not isinstance(text, str) or len(text) > 2048 or not text.isascii():
        raise ValueError("invalid CDP projection size or encoding")
    if not text.endswith("\n") or any(ord(ch) < 32 and ch != "\n" for ch in text):
        raise ValueError("invalid CDP projection framing")
    lines = text[:-1].split("\n")
    activation = {}
    if lines[0].startswith("activation|"):
        values = lines.pop(0).split("|")
        states_allowed = {"disabled", "advertising-configured", "unknown"}
        if (
            len(values) != 4
            or values[1] not in states_allowed
            or values[2] not in {"accepted", "rejected", "error"}
            or values[3] not in states_allowed
        ):
            raise ValueError("Invalid CDP activation record")
        activation = {"before": values[1], "activation": values[2], "after": values[3]}
    if len(lines) != len(ROWS) + 2:
        raise ValueError("incomplete or extra CDP projection rows")
    states: dict[str, str] = {}
    by_status = {item: [] for item in sorted(STATUSES)}
    for (row_id, parent), line in zip(ROWS, lines[: len(ROWS)], strict=True):
        fields = line.split("|")
        if (
            len(fields) != 3
            or fields[0] != "command"
            or fields[1] != row_id
            or fields[2] not in STATUSES
        ):
            raise ValueError("unknown or reordered CDP command row")
        status = fields[2]
        if parent == "global" and status == "skipped":
            raise ValueError("A global probe cannot be skipped")
        if row_id.endswith("-exit") and status not in {"accepted", "skipped"}:
            raise ValueError("Unexpected command mode transition")
        if status == "unchanged" and row_id not in {"global-list", "edge-list", "interface"}:
            raise ValueError("Only a mode transition can leave the prompt unchanged")
        if parent != "global":
            parent_ok = states[parent] == "accepted"
            if (status == "skipped") == parent_ok:
                raise ValueError("CDP child status conflicts with parent decision")
        states[row_id] = status
        by_status[status].append(row_id)
    readback = {}
    for line, stage in zip(lines[len(ROWS) :], ("first", "repeat"), strict=True):
        readback[stage] = parse_read(line, stage)
    return {"by_status": by_status, "readback": readback, **activation}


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
        cli.exit(1, "Absent or invalid CDP filter projection.\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
