"""Decode only the fixed synthetic VyOS trial, never a console transcript."""

import hashlib
import re
import shlex

from lab.vyos.bgp_transit import bundle, peer, probe


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def decode_readback(lines, phase):
    # The guest transmits command numbers and quote positions, never free text.
    # Keep the order and quoting the device actually returned.
    commands = [shlex.split(line) for line in probe.planned()]
    expected = set(range(50))
    if phase == "removed":
        expected -= {46, 48}
    encoded = []
    decoded = []
    for offset in range(0, len(expected), 10):
        line = next(lines, "")
        prefix = "read " + phase + " "
        check(line.startswith(prefix), "Missing readback")
        chunk = line[len(prefix) :].split(",")
        check(len(chunk) == min(10, len(expected) - offset), "Wrong readback size")
        for token in chunk:
            check(re.fullmatch(r"\d{1,2}-\d{1,5}", token), "Invalid command reference")
            number, mask = map(int, token.split("-"))
            check(number in expected, "Unexpected command")
            words = commands[number]
            check(mask < 1 << len(words), "Invalid quote positions")
            decoded.append(
                " ".join(f"'{word}'" if mask & (1 << i) else word for i, word in enumerate(words))
            )
        encoded.extend(chunk)
    try:
        check(probe.masks(decoded, expected) == encoded, "Invalid command encoding")
    except probe.Failed as exc:
        raise ValueError("Incomplete or duplicate readback") from exc
    return "\n".join(decoded) + "\n"


def replay(progress):
    """Require a complete run, including withdrawal and re-advertisement on both sessions."""
    lines = iter(progress.splitlines())

    def expect(value):
        check(next(lines, None) == value, "Missing or unexpected event at " + value)

    digest = hashlib.sha256(bundle.archive()).hexdigest()
    for line in (
        "start " + digest,
        "login",
        "shell",
        "verified",
        "started",
        "step baseline",
        "step commit-initial",
    ):
        expect(line)
    reads = {"initial": decode_readback(lines, "initial")}
    expect("step endpoints")
    stages = {}
    for stage in ("before", "advertised", "withdrawn", "restored", "removed", "replaced"):
        traffic = stage not in ("removed", "replaced")
        if not traffic:
            expect("step peer-remove" if stage == "removed" else "step peer-replace")
            expect("step commit-" + stage)
            reads[stage] = decode_readback(lines, stage)
        expect("step peer-" + stage)
        learned = stage not in {"before", "withdrawn"}
        # Independent expectations in the same order as the guest's four routes.
        bits = "1001" if stage == "removed" else ("1011" if learned else "0011")
        fib = ["peer" if learned else "absent", "absent", "blackhole", "blackhole"]
        state = next(lines, "").split(" ")
        check(state == ["state", stage] + [bits, *fib] * 2, "Route mismatch at " + stage)
        counts = []
        if traffic:
            counts = next(lines, "").split(" ")
            check(
                counts == ["counts", stage] + ["8", "8" if learned else "0", "0"] * 2,
                "Packet mismatch at " + stage,
            )
            expect("step peer-check")
        stages[stage] = {}
        for index, version in enumerate((4, 6)):
            prefixes = (*peer.INBOUND[version], *peer.OUTBOUND[version])
            start = 2 + 5 * index
            data = {
                "bgp_routes": [
                    route
                    for route, present in zip(prefixes, state[start], strict=True)
                    if present == "1"
                ],
                "forwarding_table": dict(zip(prefixes, state[start + 1 : start + 5], strict=True)),
                "received_by_peer": [] if stage == "removed" else [peer.OUTBOUND[version][0]],
            }
            if traffic:
                offset = 2 + 3 * index
                data["udp_received"] = dict(
                    zip(
                        ("control", "allowed", "denied"),
                        map(int, counts[offset : offset + 3]),
                        strict=True,
                    )
                )
            stages[stage]["ipv" + str(version)] = data
    expect("step peer-finish")
    expect("step cleanup")
    expect("pass")
    check(next(lines, None) is None, "Unexpected trailing data")
    return {
        "guest_sha256": digest,
        "readback_commands": {name: len(text.splitlines()) for name, text in reads.items()},
        "udp_sent_per_target_per_stage": 8,
        "stages": stages,
    }, reads
