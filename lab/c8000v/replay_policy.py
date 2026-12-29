"""Decode only known command outcomes and the ordered, selected policy rows."""

from __future__ import annotations

import re
import sys
from hashlib import sha256
from pathlib import Path

SOURCE = Path(__file__).with_name("policy.cfg")
DIGEST = "f199d7a72001186b9539701271eb497f52a1599e74fa26b4fa868c30b3504b24"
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
PARENT = {10: 9, 11: 9, 12: 9, 13: 9, 16: 15, 17: 15}


def candidate() -> list[str]:
    raw = SOURCE.read_bytes()
    if sha256(raw).hexdigest() != DIGEST:
        raise ValueError("policy candidate changed")
    return raw.decode("ascii").splitlines()


def verify(capture: bytes) -> dict:
    source = candidate()
    if (
        not 0 < len(capture) <= 4096
        or not capture.endswith(b"\n")
        or re.search(rb"[^\x20-\x7e\n]", capture)
    ):
        raise ValueError("invalid policy capture bytes")
    rows = capture.decode("ascii").splitlines()
    n = len(source)
    if not n + 2 <= len(rows) <= 3 * n + 2 or rows[0] != "policy-v1":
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
            or (match[2] == "uppercase" and match[1] not in {"3", "4"})
        ):
            raise ValueError("invalid policy observation")
        projection.append((int(match[1]), match[2]))
    if rows[-1] == "scope incomplete" and projection:
        raise ValueError("unbounded readback")
    return {"commands": commands, "observed": projection, "scope": rows[-1].split()[1]}


def matched(data: dict) -> bool:
    n = len(candidate())
    ids = [i for i, _ in data["observed"]]
    if data["scope"] != "complete" or data["commands"] != ["accepted"] * n:
        return False
    if sorted(ids) != list(range(1, n + 1)):
        return False
    parent = None
    for i in ids:
        if i not in PARENT:
            parent = i
        elif parent != PARENT[i]:
            return False
    return all(ids.index(a) < ids.index(b) for a, b in ORDERED)


def selected_config(data: dict) -> str:
    if not matched(data):
        raise ValueError("no complete policy observation")
    source = candidate()
    return "".join(
        (source[i - 1] if style == "exact" else source[i - 1].replace("db8", "DB8")) + "\n"
        for i, style in data["observed"]
    )


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(2)
    try:
        data = verify(Path(sys.argv[1]).read_bytes())
    except (OSError, ValueError):
        sys.exit("Invalid or unavailable policy evidence.")
    print("C8000V policy results verified. Selected statements matched:", matched(data))
    sys.exit(0 if matched(data) else 1)
