"""Verify only the allowlisted bit projection from the sealed C8000V NAT64 probe."""

import argparse
import hashlib
import re
from pathlib import Path

LAB = Path(__file__).resolve().parent
PLANS = {
    "nat64.cfg": "ae16c417e4de5836af6e32bcf3601e542b8a1e116dad86ce446afa02e1737113",
    "nat64-pool-variant.cfg": "d68a39df87bff95e078539b03bad7115c69715fa582ccb477bc6e63f960be4b7",
}
NUMBERED_PLANS = {
    "nat64-numbered.cfg": "f9501a8b17cefb1055d2d84433dc1047007239ec4a5e932afe94ecf892e2432c",
    "nat64-pool-variant.cfg": PLANS["nat64-pool-variant.cfg"],
}
STATUSES = {"accepted", "invalid", "ambiguous", "incomplete", "diagnostic", "skipped"}
PARENTS = {2: 5, 6: 9, 10: 12}
MATCHED_COMMANDS = tuple(n for n in range(1, 18) if n not in PARENTS.values())


def require(valid):
    if not valid:
        raise ValueError("Invalid NAT64 projection")


def verify(raw: bytes, *, numbered: bool = False):
    require(
        0 < len(raw) <= 1024 and raw.endswith(b"\n") and all(c == 10 or 32 <= c <= 126 for c in raw)
    )
    rows = raw.decode("ascii").splitlines()
    plans = NUMBERED_PLANS if numbered else PLANS
    require(len(rows) == (8 if numbered else 7) and rows[0] == "C8000V NAT64 projection v1")
    for n, (name, digest) in enumerate(plans.items(), 1):
        require(
            hashlib.sha256((LAB / name).read_bytes()).hexdigest() == digest
            and rows[n] == f"{name} {digest}"
        )
    before = rows[3].removeprefix("before ")
    after = rows[5].removeprefix("after ")
    require(rows[3] == "before " + before and re.fullmatch("[01]{14}", before))
    require(rows[5] == "after " + after and re.fullmatch("[01]{14}", after))
    require(re.fullmatch(r"unmodeled (0|[1-9][0-9]{0,2})", rows[6]))
    outcomes = rows[4].split(" ")
    require(outcomes[0] == "outcomes" and len(outcomes) == 18 and set(outcomes[1:]) <= STATUSES)
    expected_skips = set()
    for parent, exit_command in PARENTS.items():
        if outcomes[parent] != "accepted":
            expected_skips.update(range(parent + 1, exit_command + 1))
        else:
            require(outcomes[exit_command] == "accepted")
    require({n for n, result in enumerate(outcomes) if result == "skipped"} == expected_skips)
    old = {n for n, b in zip(MATCHED_COMMANDS, before, strict=True) if b == "1"}
    new = {n for n, b in zip(MATCHED_COMMANDS, after, strict=True) if b == "1"}
    require(old <= {1, 2, 6})
    for parent, exit_command in PARENTS.items():
        if new.intersection(range(parent + 1, exit_command)):
            require(parent in new)
    for n in new - old:
        require(outcomes[n] in {"accepted", "diagnostic"})
    details = {}
    if numbered:
        require(re.fullmatch(r"alternate-ace (none|unnumbered|prefix|bare)", rows[7]))
        form = rows[7].split()[1]
        if form != "none":
            require(10 in new and 11 not in new and int(rows[6].split()[1]) > 0)
            require(outcomes[11] in {"accepted", "diagnostic"})
        details["alternate_ace"] = form
    return {
        **details,
        "before": before,
        "after": after,
        "outcomes": outcomes[1:],
        "unmodeled": int(rows[6].split()[1]),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument(
        "--numbered", action="store_true", help="Require the explicit IPv6 ACL sequence plan"
    )
    args = parser.parse_args()
    try:
        with args.input.open("rb") as stream:
            result = verify(stream.read(1025), numbered=args.numbered)
    except (ValueError, OSError):
        parser.exit(1, "NAT64 projection failed verification\n")
    print(
        f"Stored {result['after'].count('1')} of 14 scoped settings, {result['unmodeled']} unexpected lines. Alternate pool command {result['outcomes'][-1]}."
    )
