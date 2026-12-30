"""Bounded commit/readback check for two fixed static RIPv2 policies."""

from __future__ import annotations

import shlex
import sys

if __package__:
    from lab.vyos.rip import probe as base
else:
    import base_probe as base

CANDIDATE = """set interfaces ethernet eth4 address '192.0.2.13/30'
set interfaces ethernet eth4 disable
set protocols rip interface eth4
set protocols rip interface eth4 send version '2'
set protocols rip interface eth4 receive version '2'
set protocols rip redistribute static route-map 'RIP-STATIC-24'
set protocols static route 203.0.113.0/24 next-hop 192.0.2.14
set policy prefix-list RIP-STATIC-24 rule 10 action permit
set policy prefix-list RIP-STATIC-24 rule 10 prefix 203.0.113.0/24
set policy route-map RIP-STATIC-24 rule 10 action permit
set policy route-map RIP-STATIC-24 rule 10 match ip address prefix-list RIP-STATIC-24
set interfaces ethernet eth5 address '192.0.2.17/30'
set interfaces ethernet eth5 disable
set protocols rip interface eth5
set protocols rip interface eth5 send version '2'
set protocols rip interface eth5 receive version '2'
set protocols rip redistribute static route-map 'RIP-STATIC-25'
set protocols static route 198.51.100.128/25 next-hop 192.0.2.18
set policy prefix-list RIP-STATIC-25 rule 20 action permit
set policy prefix-list RIP-STATIC-25 rule 20 prefix 198.51.100.128/25
set policy route-map RIP-STATIC-25 rule 20 action permit
set policy route-map RIP-STATIC-25 rule 20 match ip address prefix-list RIP-STATIC-25
"""
EXPECTED = [tuple(shlex.split(line)) for line in CANDIDATE.splitlines()]
CASE_CANDIDATES = ("\n".join(CANDIDATE.splitlines()[:11]) + "\n", "\n".join(CANDIDATE.splitlines()[11:]) + "\n")
CASE_EXPECTED = [[tuple(shlex.split(line)) for line in text.splitlines()] for text in CASE_CANDIDATES]
EMPTY_PARENTS = {("set", "interfaces", "ethernet", f"eth{i}") for i in (4, 5)}
FAILURES = frozenset(("preflight", "interfaces", "default_route", "configure", "commit", "readback", "internal"))


def require(condition: bool, reason: str) -> None:
    if not condition:
        raise base.Failed(reason)


def preflight() -> list[tuple[str, ...]]:
    require(
        base.os.geteuid() == 0
        and sys.argv[0] == "/run/rosetta.py"
        and base.Path("/opt/vyatta/etc/functions/script-template").is_file(),
        "preflight",
    )
    links = base._json(["ip", "-j", "link", "show"], "interfaces")
    require(isinstance(links, list), "interfaces")
    observed = sorted(
        (row.get("ifname"), str(row.get("address", "")).lower())
        for row in links
        if isinstance(row, dict) and str(row.get("ifname", "")).startswith("eth")
    )
    expected = [(f"eth{i}", f"52:54:00:12:34:{56 + i}") for i in range(6)]
    require(observed == expected, "interfaces")
    require(base._json(["ip", "-j", "route", "show", "default"], "default_route") == [], "default_route")
    initial = base._initial_config()
    for row in initial:
        require(row not in EXPECTED, "preflight")
        require(row[:2] not in {("set", "protocols"), ("set", "policy")}, "preflight")
        if row[:3] == ("set", "interfaces", "ethernet") and len(row) > 4:
            require(row[3] not in {"eth4", "eth5"} or row[4] == "hw-id", "preflight")
    return initial


def _project(source, initial, encode):
    # A populated VyOS config node can lose its standalone "set" line.
    # Encode that absence only for the known parent of both version leaves.
    expected = base.EXPECTED
    observed = base._all_set_lines(source)
    parent = expected[2]
    if parent in observed:
        return encode(source, initial)
    if not (parent[:4] == ("set", "protocols", "rip", "interface")
        and expected[3] == parent + ("send", "version", "2")
        and expected[4] == parent + ("receive", "version", "2")):
        raise base.Failed("readback")
    try:
        base.EXPECTED = expected[:2] + expected[3:]
        masks = encode(source, initial).split(",")
        masks.insert(2, "-")
        return ",".join(masks)
    finally:
        base.EXPECTED = expected


def _apply(candidate: str, expected: list[tuple[str, ...]], initial: list[tuple[str, ...]]) -> str:
    encode=base.encode_readback
    original = base.CANDIDATE, base.EXPECTED, base.EMPTY_PARENTS
    try:
        base.CANDIDATE, base.EXPECTED, base.EMPTY_PARENTS = candidate, expected, EMPTY_PARENTS
        base.encode_readback = lambda source, baseline: _project(source,baseline,encode)
        return base.configure_and_readback(initial)
    finally:
        base.encode_readback = encode
        base.CANDIDATE, base.EXPECTED, base.EMPTY_PARENTS = original


def _replace_static_redistribution(initial: list[tuple[str, ...]]) -> str:
    # Preserve any existing hardware identifier and baseline interface parent.
    commands = [
        "delete interfaces ethernet eth4 address 192.0.2.13/30",
        "delete interfaces ethernet eth4 disable",
        "delete protocols rip interface eth4",
        "delete protocols rip redistribute static",
        "delete protocols static route 203.0.113.0/24",
        "delete policy route-map RIP-STATIC-24",
        "delete policy prefix-list RIP-STATIC-24",
    ]
    if not any(row[:4] == ("set", "interfaces", "ethernet", "eth4") for row in initial):
        commands[:2] = ["delete interfaces ethernet eth4"]
    candidate = "\n".join([*commands, CASE_CANDIDATES[1]])
    return _apply(candidate, CASE_EXPECTED[1], initial)


def main() -> int:
    print("\nROSETTA_STARTED", flush=True)
    try:
        initial = preflight()
        first = _apply(CASE_CANDIDATES[0], CASE_EXPECTED[0], initial)
        print("ROSETTA_RIP_STATIC_READBACK_24 " + first, flush=True)
        second = _replace_static_redistribution(initial)
        print("ROSETTA_RIP_STATIC_READBACK_25 " + second, flush=True)
        print("ROSETTA_RIP_STATIC PASS", flush=True)
        return 0
    except base.Failed as exc:
        reason = exc.reason if exc.reason in FAILURES else "internal"
    except Exception:
        reason = "internal"
    print("ROSETTA_RIP_STATIC FAIL " + reason, flush=True)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
