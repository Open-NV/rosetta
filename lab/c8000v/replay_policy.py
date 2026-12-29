"""Decode only known command outcomes and the ordered, selected policy rows."""

from __future__ import annotations

import re
import sys
from hashlib import sha256
from pathlib import Path

SOURCE = Path(__file__).with_name("policy.cfg")
DIGEST = "f199d7a72001186b9539701271eb497f52a1599e74fa26b4fa868c30b3504b24"
LARGE_DIGEST = "a18d695a9a0bb13bf1529566541450a4fefff2155556a3b532271b5ee60e9347"
REJECT = frozenset(
    {
        "rejected-invalid-input",
        "rejected-incomplete-command",
        "rejected-ambiguous-command",
        "rejected-command-error",
        "unconfirmed-context",
    }
)
# The two ordered ACLs must not change first-match behavior. Sequence labels
# establish the order for prefix lists and route maps independently.
ORDERED = ((5, 6), (7, 8))


def candidate(mode="policy") -> list[str]:
    if mode not in {"policy", "largecomm"}:
        raise ValueError("unknown policy mode")
    raw = SOURCE.with_name(mode + ".cfg").read_bytes()
    if sha256(raw).hexdigest() != (DIGEST if mode == "policy" else LARGE_DIGEST):
        raise ValueError("policy candidate changed")
    return raw.decode("ascii").splitlines()


def verify(capture: bytes, mode="policy") -> dict:
    source = candidate(mode)
    if (
        not 0 < len(capture) <= 4096
        or not capture.endswith(b"\n")
        or re.search(rb"[^\x20-\x7e\n]", capture)
    ):
        raise ValueError("invalid policy capture bytes")
    rows = capture.decode("ascii").splitlines()
    n = len(source)
    if not n + 2 <= len(rows) <= 3 * n + 2 or rows[0] != mode + "-v1":
        raise ValueError("invalid policy capture layout")
    commands = []
    halted = False
    for number, row in enumerate(rows[1 : n + 1], 1):
        label = f"command {number} "
        value = row.removeprefix(label)
        if row != label + value or (
            value != "skipped-after-failure" if halted else value not in REJECT | {"accepted"}
        ):
            raise ValueError("invalid policy command result")
        commands.append(value)
        halted = value != "accepted"
    if rows[-1] not in {"scope complete", "scope incomplete", "scope unexpected"}:
        raise ValueError("invalid policy boundary")
    projection = []
    for row in rows[n + 1 : -1]:
        match = re.fullmatch(r"observed ([1-9][0-9]?) (exact|uppercase)", row)
        if (
            not match
            or int(match[1]) > n
            or (match[2] == "uppercase" and (mode != "policy" or match[1] not in {"3", "4"}))
        ):
            raise ValueError("invalid policy observation")
        projection.append((int(match[1]), match[2]))
    if rows[-1] == "scope incomplete" and projection:
        raise ValueError("unbounded readback")
    return {"commands": commands, "observed": projection, "scope": rows[-1].split()[1]}


def matched(data: dict, mode="policy") -> bool:
    source = candidate(mode)
    n = len(source)
    ids = [i for i, _ in data["observed"]]
    if data["scope"] != "complete" or data["commands"] != ["accepted"] * n:
        return False
    if sorted(ids) != list(range(1, n + 1)):
        return False
    parents = {}
    parent = None
    for i, line in enumerate(source, 1):
        if line.startswith(" "):
            parents[i] = parent
        else:
            parent = i
    parent = None
    for i in ids:
        if i not in parents:
            parent = i
        elif parent != parents[i]:
            return False
    pairs = ORDERED if mode == "policy" else ((1, 2),)
    return all(ids.index(a) < ids.index(b) for a, b in pairs)


def selected_config(data: dict, mode="policy") -> str:
    if not matched(data, mode):
        raise ValueError("no complete policy observation")
    source = candidate(mode)
    return "".join(
        (source[i - 1] if style == "exact" else source[i - 1].replace("db8", "DB8")) + "\n"
        for i, style in data["observed"]
    )


if __name__ == "__main__":
    if len(sys.argv) not in {2, 3}:
        sys.exit(2)
    try:
        mode = sys.argv[2] if len(sys.argv) == 3 else "policy"
        data = verify(Path(sys.argv[1]).read_bytes(), mode)
    except (OSError, ValueError):
        sys.exit("Invalid or unavailable policy evidence.")
    print("C8000V policy results verified. Selected statements matched:", matched(data, mode))
    sys.exit(0 if matched(data, mode) else 1)
