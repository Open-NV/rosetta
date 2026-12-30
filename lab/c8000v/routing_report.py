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


TRANSPORT_EXITS = {
    "bmp": " exit-bmp-server-mode",
    **dict.fromkeys(("vrf-v4", "vrf-v6", "vpn4", "vpn6", "ls"), " exit-address-family"),
}


def assemble(overrides, *, transport=False):
    """Keep only the declarations supplied for each scope. Skip absent subtrees."""

    steps = plan(transport=transport)
    exits = TRANSPORT_EXITS if transport else EXITS

    def walk(parent, depth):
        for name, context, kind, command, _ in steps:
            if context != parent:
                continue
            selected = overrides.get(name, command)
            if selected is None:
                continue
            yield " " * depth + selected
            if kind == "mode":
                yield from walk(name, depth + 1)
                if name in exits:
                    yield exits[name]

    return "\n".join(walk("-", 0)) + "\n"


def selected(path, *, transport=False):
    """Keep stable changes and the preexisting port that scopes a confirmed child."""
    results = replay(path, transport=transport)
    chosen = {name: row["observed"] for name, row in results.items()}
    if transport and results["wan"]["grade"] == "preexisting":
        if any(chosen[name] for name, parent, *_ in plan(transport=True) if parent == "wan"):
            del chosen["wan"]
    return assemble(chosen, transport=transport)


def summary(path, *, transport=False):
    outcomes = replay(path, transport=transport)
    grades = {key: observation["grade"] for key, observation in outcomes.items()}
    counts = Counter(grades.values())
    return {
        "confirmed": counts["input"] + counts["alias"],
        "counts": dict(sorted(counts.items())),
        "by_id": grades,
    }
