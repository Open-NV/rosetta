"""Compare handoff trials without treating a missing line as a configured default."""

from __future__ import annotations

import argparse
import json
from itertools import groupby
from pathlib import Path

from .replay_handoff import replay, rows


def selected_config(payload: bytes) -> str:
    """Reconstruct only selected, repeated lines, ordered by the fixed plan."""
    results = replay(payload)["by_id"]
    lines = []
    for parent, block in groupby(rows(), key=lambda row: row[1]):
        children = [
            (" " if parent else "") + (expected or command)
            for key, _, command, expected in block
            if results[key] == "matched"
        ]
        if children:
            if parent:
                lines.append(parent)
            lines.extend(children)
            if parent:
                lines.append("!")
    return "".join(line + "\n" for line in lines)


def compare(first: bytes, second: bytes) -> dict:
    """Require two distinct trial inputs at the call site. Parse each independently."""
    left, right = (replay(payload)["by_id"] for payload in (first, second))
    return {
        "matched_in_both": [key for key in left if left[key] == right[key] == "matched"],
        "same_other_result": {
            key: left[key] for key in left if left[key] == right[key] != "matched"
        },
        "different_results": {
            key: [left[key], right[key]] for key in left if left[key] != right[key]
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--compare", type=Path, help="Second independent projection")
    group.add_argument("--selected", action="store_true", help="Print selected lines in plan order")
    args = parser.parse_args()
    if args.selected:
        print(selected_config(args.first.read_bytes()), end="")
    else:
        if args.first.samefile(args.compare):
            parser.error("Provide distinct trials")
        print(json.dumps(compare(args.first.read_bytes(), args.compare.read_bytes()), indent=2))


if __name__ == "__main__":
    main()
