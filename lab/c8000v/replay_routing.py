"""Replay bounded C8000V observations without handling console data."""

import hashlib
import json
import sys
from pathlib import Path

PLAN = Path(__file__).with_name("routing.psv")
PLAN_SHA256 = "fcb741f2c7c1104bdb8dbbd5d7c8ecc4511423ccb731e538264a78c10619b7a1"

TRANSPORT = PLAN.with_name("transport.psv")
TRANSPORT_SHA256 = "013b482b39f6fbc2b353a50dff794c74cb5135cadedd4cceb95057da0fb02f12"
LINKS = PLAN.with_name("links.psv")
LINKS_SHA256 = "b7a8cd1f2f309c5c24c8ec23940de086fbca59f67095e3b828ea2e53e6f3ca86"
DIAGNOSTICS = {
    "accepted": {"none"},
    "rejected": {"invalid", "incomplete", "ambiguous", "unknown", "rejected"},
    "error": {"diagnostic", "unchanged-mode"},
    "skipped": {"parent"},
}


def plan(*, transport=False, links=False):
    if transport and links:
        raise ValueError("Choose a single routing plan")
    source, expected = (TRANSPORT, TRANSPORT_SHA256) if transport else (PLAN, PLAN_SHA256)
    if links:
        source, expected = LINKS, LINKS_SHA256
    data = source.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("unrecognized routing plan")
    return [line.split("|") for line in data.decode("ascii").splitlines()]


def replay(path, *, transport=False, links=False):
    data = Path(path).read_bytes()
    return replay_rows(
        data, plan(transport=transport, links=links), transport=transport, links=links
    )


def replay_rows(data, steps, *, transport=False, security=False, links=False):
    """Validate a complete projection from one of the pinned scoped plans."""
    ports = {"lan", "wan"} if (security or links) else {"wan"} if transport else set()
    if not data.endswith(b"\n") or data.count(b"\n") != len(steps):
        raise ValueError("incomplete routing capture")
    seen = {}
    outcomes = {}
    for step, line in zip(steps, data[:-1].decode("ascii").split("\n"), strict=True):
        name, parent, _, command, alias, *dependencies = step
        key, status, base, first, second, *diagnostics = line.split("|")
        blocked = parent != "-" and seen[parent][0] != "accepted"
        missing = security and any(seen[dep][0] != "accepted" for dep in dependencies[0].split())
        if transport or security or links:
            expected = DIAGNOSTICS.get(status, ())
            if security and status == "skipped" and missing and not blocked:
                expected = {"dependency"}
            if len(diagnostics) != 1 or diagnostics[0] not in expected:
                raise ValueError("invalid command diagnostic")
        elif diagnostics:
            raise ValueError("unexpected routing diagnostic")
        allowed = {"absent"}
        if name in ports:
            allowed = {"input"}
        elif transport and name in {"cef", "mpls-core", "ldp-proto", "ipv6"}:
            allowed.add("input")
        if key != name or base not in allowed:
            raise ValueError("unexpected order or nonempty baseline")
        valid = {"input", "absent"}
        if alias:
            valid.add("alias")
        if (
            status not in {"accepted", "rejected", "error", "skipped"}
            or not {first, second} <= valid
        ):
            raise ValueError("invalid routing observation")
        if (blocked or missing) != (status == "skipped"):
            raise ValueError("inconsistent command context")
        if parent != "-":
            for present, ancestor in zip((first, second), seen[parent][1:], strict=True):
                if present != "absent" and ancestor == "absent":
                    raise ValueError("missing readback context")
        seen[name] = status, first, second
        if first != second:
            grade = "unstable"
        elif status != "accepted":
            grade = status if first == "absent" else "conflict"
        elif first == "absent":
            grade = "unobserved"
        elif base == first:
            grade = "preexisting"
        elif (
            parent != "-"
            and outcomes[parent]["observed"] is None
            and not (parent in ports and outcomes[parent]["grade"] == "preexisting")
        ):
            grade = "unconfirmed-context"
        else:
            grade = first
        outcomes[name] = {
            "grade": grade,
            "observed": {"input": command, "alias": alias}.get(grade),
        }
        if transport or security or links:
            outcomes[name]["diagnostic"] = diagnostics[0]
    return outcomes


if __name__ == "__main__":
    print(json.dumps(replay(sys.argv[1]), indent=2))
