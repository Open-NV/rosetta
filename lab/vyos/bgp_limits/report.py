"""Reconstruct a single isolated BGP limit trial from its sanitized events."""

import hashlib
import re
import shlex

from lab.vyos.bgp_limits import bundle, probe

STAGES = {
    "before": (0, 0),
    "at-limit": (1, 1),
    "repeat": (1, 1),
    "over4": (0, 1),
    "over6": (0, 0),
}


def _check(valid, what):
    if not valid:
        raise ValueError("Invalid prefix limit trial " + what)


def decode_readback(lines, approved):
    """Recover exactly once each approved command, in the order VyOS returned."""
    prefix = "read initial "
    remaining = {i: shlex.split(command) for i, command in enumerate(approved)}
    result = []
    for offset in range(0, len(approved), 8):
        line = next(lines, "")
        _check(line.startswith(prefix), "readback")
        chunk = line[len(prefix) :].split(",")
        _check(len(chunk) == min(8, len(approved) - offset), "command count")
        for token in chunk:
            _check(re.fullmatch(r"[0-9]{1,2}-[0-9]{1,5}", token), "readback index")
            index, mask = map(int, token.split("-"))
            _check(index in remaining and token == f"{index}-{mask}", "command index")
            words = remaining.pop(index)
            _check(mask < 1 << len(words), "quote mask")
            result.append(
                " ".join(f"'{word}'" if mask & (1 << i) else word for i, word in enumerate(words))
            )
    _check(not remaining, "missing settings")
    return "\n".join(result) + "\n"


def replay(progress):
    """Check ordered changes to both BGP and kernel routes, plus peer notifications."""
    lines = iter(progress.splitlines())

    def expect(value):
        _check(next(lines, None) == value, value)

    expect("start " + hashlib.sha256(bundle.archive()).hexdigest())
    for event in ("login", "shell", "verified", "started", "step baseline"):
        expect(event)
    saved = decode_readback(lines, probe.commands())
    expect("step backend 1 1")
    observations = {}
    for stage, counts in STAGES.items():
        # RFC 4486 Cease / Maximum Number of Prefixes Reached is 6/1.
        overflow = stage in ("over4", "over6")
        expect(f"step peer-{stage}" + ("-6-1" if overflow else ""))
        fields = next(lines, "").split()
        _check(len(fields) == 12 and fields[:2] == ["state", stage], "route observation")
        row = {}
        for offset, version, count in zip((2, 7), ("ipv4", "ipv6"), counts, strict=True):
            bits, first, second, local1, local2 = fields[offset : offset + 5]
            _check(bits == ("1000" if count else "0000"), "unexpected BGP routes")
            _check(first == ("peer" if count else "absent"), "unexpected next hop")
            _check(second == local1 == local2 == "absent", "unexpected additional route")
            row[version] = {"bgp": bits, "first_route": first, "second_route": second}
        if overflow:
            row["notification"] = {"session": "ipv" + stage[-1], "code": 6, "subcode": 1}
        observations[stage] = row
    for event in ("step peer-finish", "step cleanup", "pass"):
        expect(event)
    _check(next(lines, None) is None, "trailing events")
    return observations, saved
