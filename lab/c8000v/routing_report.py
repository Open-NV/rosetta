"""Summarize a scoped projection. Delimiters are structural, not observations."""

from collections import Counter

from lab.c8000v.replay_routing import plan, replay

EXITS = {
    "policy": "!",
    "ospf": "!",
    "session": " exit-peer-session",
    "peer-policy": " exit-peer-policy",
    "ipv4": " exit-address-family",
    "ipv6": " exit-address-family",
}


def assemble(overrides):
    """Keep only the declarations supplied for each scope. Skip absent subtrees."""

    def walk(parent, depth):
        for name, context, kind, command, _ in plan():
            if context != parent:
                continue
            selected = overrides.get(name, command)
            if selected is None:
                continue
            yield " " * depth + selected
            if kind == "mode":
                yield from walk(name, depth + 1)
                if name in EXITS:
                    yield EXITS[name]

    return "\n".join(walk("-", 0)) + "\n"


def selected(path):
    """Rebuild only stable settings using exact text from the pinned plan."""
    return assemble({name: row["observed"] for name, row in replay(path).items()})


def summary(path):
    outcomes = replay(path)
    grades = {key: observation["grade"] for key, observation in outcomes.items()}
    counts = Counter(grades.values())
    return {
        "confirmed": counts["input"] + counts["alias"],
        "counts": dict(sorted(counts.items())),
        "by_id": grades,
    }
