"""Validate the isolated Catalyst accounting projection without any raw output."""

import hashlib
import re
import sys
from pathlib import Path

PLAN = Path(__file__).with_name("accounting.cfg")
EXPECTED = "b58f1e7e9a9d1a645bbadc70f465ef43b8ff7a902d826698a23630aae403bf1e"


def commands():
    raw = PLAN.read_bytes()
    if hashlib.sha256(raw).hexdigest() != EXPECTED:
        raise ValueError("Accounting plan digest mismatch")
    return raw.decode("ascii").splitlines()


def decode(text):
    lines = text.splitlines()
    plan = commands()
    if (
        not text.isascii()
        or len(text) > 1024
        or not text.endswith("\n")
        or len(lines) != len(plan) + 1
        or lines[0] != "ROSETTA-C8000V accounting v1"
    ):
        raise ValueError("Incomplete accounting projection")
    observations = []
    for i, (command, value) in enumerate(zip(plan, lines[1:], strict=True), 1):
        match = re.fullmatch(r"([1-9][0-9]?)\|(accepted|error|rejected)\|0\|([01])\|([01])", value)
        if not match or int(match[1]) != i:
            raise ValueError("Invalid status or pre-existing command")
        a, b = match[3] == "1", match[4] == "1"
        if match[2] != "accepted" and (a or b):
            raise ValueError("A rejected command cannot count as read back")
        if i == 1 and not (match[2] == "accepted" and a and b):
            raise ValueError("Missing AAA activation")
        observations.append(
            {"index": i, "input": command, "status": match[2], "first": a, "second": b}
        )
    return observations


def main():
    observations = decode(Path(sys.argv[1]).read_text(encoding="ascii"))
    retained = sum(x["first"] and x["second"] for x in observations)
    print("Accounting exact matches in both reads", retained, "of", len(observations))
    return 0 if retained == len(observations) else 3


if __name__ == "__main__":
    raise SystemExit(main())
