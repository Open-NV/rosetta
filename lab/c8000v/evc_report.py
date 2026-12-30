"""Build a selected native candidate and summary from the EVC projection."""

from collections import Counter

from lab.c8000v.replay_evc import plan, replay


def selected(path, phase="evc"):
    outcomes = replay(path, phase)
    rows = plan(phase)
    lines = []
    active = set()
    for name, parent, kind, command, alias in rows:
        if outcomes[name]["observed"] is None or (parent != "-" and parent not in active):
            continue
        lines.append(
            " " * (0 if parent == "-" else _depth(parent, rows)) + outcomes[name]["observed"]
        )
        if kind == "mode":
            active.add(name)
    return "\n".join(lines) + ("\n" if lines else "")


def _depth(parent, rows):
    by_id = {row[0]: row for row in rows}
    depth = 0
    while parent != "-":
        depth += 1
        parent = by_id[parent][1]
    return depth


def summary(path, phase="evc"):
    outcomes = replay(path, phase)
    counts = Counter(row["grade"] for row in outcomes.values())
    return {
        "confirmed": counts["readback"] + counts["baseline-default"] + counts["alternate"],
        "counts": dict(sorted(counts.items())),
        "by_id": {key: row["grade"] for key, row in outcomes.items()},
    }
