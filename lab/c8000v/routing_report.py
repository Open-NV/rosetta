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


def assemble(overrides, *, transport=False, links=False):
    """Keep only the declarations supplied for each scope. Skip absent subtrees."""

    steps = plan(transport=transport, links=links)
    exits = {} if links else TRANSPORT_EXITS if transport else EXITS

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


def selected(path, *, transport=False, links=False):
    """Keep stable changes and the preexisting port that scopes a confirmed child."""
    results = replay(path, transport=transport, links=links)
    chosen = {name: row["observed"] for name, row in results.items()}
    for port in ("lan", "wan") if links else ("wan",) if transport else ():
        if results[port]["grade"] == "preexisting" and any(
            chosen[name]
            for name, parent, *_ in plan(transport=transport, links=links)
            if parent == port
        ):
            del chosen[port]
    return assemble(chosen, transport=transport, links=links)


def complete_link_subset(path):
    """Extract independent settings for replay. Keep the full projection separately.

    The fixed plan places each referenced tracker before its clients. Require all
    planned children for each tracker, including any thresholds or delays.
    """
    observations = replay(path, links=True)
    steps = plan(links=True)
    chosen = {name: row["observed"] for name, row in observations.items()}
    confirmed = set()
    for name, parent, _, command, _ in steps:
        if parent != "-":
            continue
        children = [key for key, owner, *_ in steps if owner == name]
        if name in {"wan", "lan"}:
            if observations[name]["grade"] == "preexisting" and any(chosen[c] for c in children):
                chosen[name] = command
        elif command.startswith("track "):
            if chosen[name] and all(
                chosen[c]
                and (not chosen[c].startswith("object ") or chosen[c].split()[1] in confirmed)
                for c in children
            ):
                confirmed.add(command.split()[1])
            else:
                chosen[name] = None
        elif " track " in command and command.split()[-1] not in confirmed:
            chosen[name] = None
    return assemble(chosen, links=True)


def summary(path, *, transport=False, links=False):
    outcomes = replay(path, transport=transport, links=links)
    grades = {key: observation["grade"] for key, observation in outcomes.items()}
    counts = Counter(grades.values())
    return {
        "confirmed": counts["input"] + counts["alias"],
        "counts": dict(sorted(counts.items())),
        "by_id": grades,
    }
