"""Index diagnostic examples separately from persistent device configuration."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def index():
    by_feature = {}
    for path in sorted((ROOT / "fixtures/operations").glob("*.json")):
        for case in json.loads(path.read_text()):
            key = (path.stem, case["feature"])
            by_feature.setdefault(key, []).append(case)
    return by_feature


def guide(operations):
    lines = [
        "# Operational commands and Manager queries",
        "",
        "These examples inspect running state, query controller inventory, send probes or initiate a capture. Rosetta treats them as data. The regression suite verifies that none is accepted as persistent configuration. CI and lab runners do not execute these examples. Manager GET examples contain only a path and a synthetic identifier where required.",
        "",
        "Review the linked platform, release and prerequisites for each example. Limit live captures to approved isolated interfaces and sanitize all results. Even read-only output can expose addresses, license data or packet contents.",
        "",
        "The [gap report](gaps.csv) lists these IDs separately from configuration examples. [Controller preview fixtures](../fixtures/manager/README.md) cover the saved Manager API responses. Neither collection proves a device change or a successful software upgrade.",
    ]
    previous = None
    for (platform, feature), cases in sorted(operations.items()):
        if platform != previous:
            lines.extend(
                [
                    "",
                    f"## [{platform}](../fixtures/operations/{platform}.json)",
                    "",
                    "| Feature | Command or request | Scope and source |",
                    "|---|---|---|",
                ]
            )
            previous = platform
        for case in cases:
            note = case["assumption"].replace("|", "\\|")
            lines.append(
                f"| {feature} | `{case['native']}` | {note} [Reference]({case['source']}) |"
            )
    return "\n".join(lines) + "\n"
