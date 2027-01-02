"""Guest-only test of RIP poison reverse and disabled split horizon."""

from __future__ import annotations

import json
import os
import select
import shlex
import subprocess
import sys
import time
from pathlib import Path

CANDIDATE = """set interfaces ethernet eth0 address '192.0.2.1/30'
set interfaces ethernet eth2 address '192.0.2.5/30'
set policy prefix-list RIP-IN-ETH0 rule 10 action 'permit'
set policy prefix-list RIP-IN-ETH0 rule 10 prefix '203.0.113.0/24'
set policy prefix-list RIP-IN-ETH0 rule 20 action 'deny'
set policy prefix-list RIP-IN-ETH0 rule 20 prefix '0.0.0.0/0'
set policy prefix-list RIP-IN-ETH0 rule 20 le '32'
set policy prefix-list RIP-IN-ETH2 rule 10 action 'permit'
set policy prefix-list RIP-IN-ETH2 rule 10 prefix '198.51.100.0/24'
set policy prefix-list RIP-IN-ETH2 rule 20 action 'deny'
set policy prefix-list RIP-IN-ETH2 rule 20 prefix '0.0.0.0/0'
set policy prefix-list RIP-IN-ETH2 rule 20 le '32'
set policy prefix-list RIP-OUT-ETH0 rule 10 action 'permit'
set policy prefix-list RIP-OUT-ETH0 rule 10 prefix '203.0.113.0/24'
set policy prefix-list RIP-OUT-ETH0 rule 20 action 'deny'
set policy prefix-list RIP-OUT-ETH0 rule 20 prefix '0.0.0.0/0'
set policy prefix-list RIP-OUT-ETH0 rule 20 le '32'
set policy prefix-list RIP-OUT-ETH2 rule 10 action 'permit'
set policy prefix-list RIP-OUT-ETH2 rule 10 prefix '198.51.100.0/24'
set policy prefix-list RIP-OUT-ETH2 rule 20 action 'deny'
set policy prefix-list RIP-OUT-ETH2 rule 20 prefix '0.0.0.0/0'
set policy prefix-list RIP-OUT-ETH2 rule 20 le '32'
set protocols rip interface eth0 send version '2'
set protocols rip interface eth0 receive version '2'
set protocols rip interface eth0 split-horizon poison-reverse
set protocols rip interface eth2 send version '2'
set protocols rip interface eth2 receive version '2'
set protocols rip interface eth2 split-horizon disable
set protocols rip network '192.0.2.0/30'
set protocols rip network '192.0.2.4/30'
set protocols rip distribute-list interface eth0 prefix-list in 'RIP-IN-ETH0'
set protocols rip distribute-list interface eth0 prefix-list out 'RIP-OUT-ETH0'
set protocols rip distribute-list interface eth2 prefix-list in 'RIP-IN-ETH2'
set protocols rip distribute-list interface eth2 prefix-list out 'RIP-OUT-ETH2'
set protocols rip timers update '10'
set protocols rip timers timeout '180'
set protocols rip timers garbage-collection '120'
"""
EXPECTED = [tuple(shlex.split(line)) for line in CANDIDATE.splitlines()]
ALLOWED = "203.0.113.0/24"
DISABLED = "198.51.100.0/24"
DENIED = "198.18.0.0/24"
NAMESPACE = "rosetta-horizon"
FAILURES = frozenset(
    (
        "preflight",
        "interfaces",
        "default_route",
        "namespace",
        "configure",
        "commit",
        "readback",
        "connected",
        "route_lookup",
        "wrong_route",
        "denied_route",
        "peer_setup",
        "peer_start",
        "peer_output",
        "peer_timeout",
        "peer_exit",
        "cleanup",
        "internal",
    )
)


class Failed(Exception):
    def __init__(self, reason: str):
        self.reason = reason if reason in FAILURES else "internal"


def _env() -> dict[str, str]:
    return {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C", "HISTFILE": "/dev/null"}


def run(args, reason: str, *, stdin: bytes | None = None, timeout: float = 8.0) -> str:
    try:
        result = subprocess.run(
            args,
            input=stdin,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=timeout,
            check=False,
            env=_env(),
        )
        if result.returncode:
            raise Failed(reason)
        return result.stdout.decode("ascii", errors="strict")
    except (OSError, subprocess.TimeoutExpired, UnicodeError):
        raise Failed(reason) from None


def _json(args, reason):
    try:
        return json.loads(run(args, reason))
    except (ValueError, TypeError):
        raise Failed(reason) from None


def _rows(source: str) -> list[tuple[str, ...]]:
    result = []
    for line in source.splitlines():
        if line.strip().startswith("set "):
            try:
                result.append(tuple(shlex.split(line.strip())))
            except ValueError:
                raise Failed("readback") from None
    return result


def _initial_config() -> list[tuple[str, ...]]:
    launch = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]
    return _rows(
        run(
            launch,
            "readback",
            stdin=(
                b"unset HISTFILE\nsource /opt/vyatta/etc/functions/script-template\n"
                b"run show configuration commands\n"
            ),
            timeout=40,
        )
    )


def encode_readback(source: str, initial: list[tuple[str, ...]]) -> str:
    baseline = list(initial)
    if len(baseline) != len(set(baseline)) or any(row in EXPECTED for row in baseline):
        raise Failed("readback")
    observed = []
    for row in _rows(source):
        if row in baseline:
            baseline.remove(row)
        elif row in EXPECTED and row not in observed:
            observed.append(row)
        else:
            raise Failed("readback")
    baseline = [
        row
        for row in baseline
        if row
        not in {
            ("set", "interfaces", "ethernet", "eth0"),
            ("set", "interfaces", "ethernet", "eth2"),
        }
    ]
    if baseline or set(observed) != set(EXPECTED) or len(observed) != len(EXPECTED):
        raise Failed("readback")
    by_words = {}
    for line in source.splitlines():
        if not line.strip().startswith("set "):
            continue
        words = tuple(shlex.split(line.strip()))
        if words in EXPECTED:
            by_words[words] = line.strip().split()
    masks = []
    for words in EXPECTED:
        tokens = by_words.get(words)
        if tokens is None or len(tokens) != len(words):
            raise Failed("readback")
        mask = 0
        for i, (word, token) in enumerate(zip(words, tokens, strict=True)):
            if token == "'" + word + "'":
                mask |= 1 << i
            elif token != word:
                raise Failed("readback")
        masks.append(str(mask))
    return ",".join(masks)


def preflight():
    if (
        os.geteuid() != 0
        or sys.argv[0] != "/run/rosetta.py"
        or not Path("/opt/vyatta/etc/functions/script-template").is_file()
    ):
        raise Failed("preflight")
    links = _json(["ip", "-j", "link", "show"], "interfaces")
    observed = {
        row.get("ifname"): row.get("address", "").lower()
        for row in links
        if isinstance(row, dict) and str(row.get("ifname", "")).startswith("eth")
    }
    expected_macs = {f"eth{i}": f"52:54:00:12:34:{56 + i}" for i in range(4)}
    if observed != expected_macs:
        raise Failed("interfaces")
    if _json(["ip", "-j", "route", "show", "default"], "default_route") != []:
        raise Failed("default_route")
    if run(["ip", "netns", "list"], "namespace").strip():
        raise Failed("namespace")
    initial = _initial_config()
    if any(row[:2] == ("set", "protocols") or row[:2] == ("set", "policy") for row in initial):
        raise Failed("preflight")
    return initial


def configure(initial):
    lines = ["unset HISTFILE", "source /opt/vyatta/etc/functions/script-template", "configure"]
    lines.extend(CANDIDATE.strip().splitlines())
    lines.extend(
        [
            "printf '\\nROSETTA_HORIZON_CONFIGURED\\n'",
            "commit || exit 22",
            "printf '\\nROSETTA_HORIZON_COMMITTED\\n'",
            "exit",
        ]
    )
    launch = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]
    output = run(launch, "configure", stdin=("\n".join(lines) + "\n").encode("ascii"), timeout=120)
    if "ROSETTA_HORIZON_CONFIGURED" not in output:
        raise Failed("configure")
    if "ROSETTA_HORIZON_COMMITTED" not in output:
        raise Failed("commit")
    readback = run(
        launch,
        "readback",
        stdin=(
            b"unset HISTFILE\nsource /opt/vyatta/etc/functions/script-template\n"
            b"run show configuration commands\n"
        ),
        timeout=40,
    )
    return encode_readback(readback, initial)


def routes(prefix):
    rows = _json(["ip", "-4", "-j", "route", "show", "exact", prefix], "route_lookup")
    if not isinstance(rows, list) or any(
        not isinstance(row, dict) or row.get("dst") != prefix for row in rows
    ):
        raise Failed("route_lookup")
    return rows


def _child_event(child, timeout):
    if not select.select([child.stdout], [], [], timeout)[0]:
        return None
    line = child.stdout.readline(100)
    if line not in {b"STARTED\n", b"OBSERVED\n", b"DONE\n"}:
        raise Failed("peer_output")
    return line.strip()


def exchange(child):
    if _child_event(child, 12) != b"STARTED":
        raise Failed("peer_start")
    deadline = time.monotonic() + 48
    observed = False
    while time.monotonic() < deadline:
        event = _child_event(child, 0.5)
        if event == b"OBSERVED":
            if observed:
                raise Failed("peer_output")
            observed = True
            break
    if not observed:
        raise Failed("peer_timeout")
    child.stdin.write(b"EXIT\n")
    if _child_event(child, 5) != b"DONE" or child.wait(timeout=3) != 0 or child.stdout.read(1):
        raise Failed("peer_exit")
    allowed = routes(ALLOWED)
    disabled = routes(DISABLED)
    if (
        len(allowed) != 1
        or allowed[0].get("gateway") != "192.0.2.2"
        or allowed[0].get("dev") != "eth0"
    ):
        raise Failed("wrong_route")
    if (
        len(disabled) != 1
        or disabled[0].get("gateway") != "192.0.2.6"
        or disabled[0].get("dev") != "eth2"
    ):
        raise Failed("wrong_route")
    if routes(DENIED):
        raise Failed("denied_route")


def probe():
    created = False
    try:
        initial = preflight()
        masks = configure(initial)
        print("ROSETTA_RIP_HORIZON_READBACK " + masks, flush=True)
        if run(["ip", "-j", "route", "show", "default"], "default_route").strip() not in (
            "[]",
            "[\n]\n",
        ):
            raise Failed("default_route")
        run(["ip", "netns", "add", NAMESPACE], "namespace")
        created = True
        for interface, address in (("eth1", "192.0.2.2/30"), ("eth3", "192.0.2.6/30")):
            run(["ip", "link", "set", "dev", interface, "netns", NAMESPACE], "peer_setup")
            run(["ip", "-n", NAMESPACE, "address", "add", address, "dev", interface], "peer_setup")
            run(["ip", "-n", NAMESPACE, "link", "set", "dev", interface, "up"], "peer_setup")
        cmd = ["ip", "netns", "exec", NAMESPACE, sys.executable, "-I", "/run/rosetta.py", "peer"]
        with subprocess.Popen(
            cmd,
            env=_env(),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            bufsize=0,
        ) as child:
            exchange(child)
    finally:
        if created:
            run(["ip", "netns", "del", NAMESPACE], "cleanup")
            if run(["ip", "netns", "list"], "cleanup").strip():
                raise Failed("cleanup")


def main():
    if sys.argv[1:] == ["peer"]:
        import rip_peer

        return rip_peer.main()
    print("\nROSETTA_STARTED", flush=True)
    try:
        probe()
        print("ROSETTA_RIP_HORIZON PASS", flush=True)
        return 0
    except Failed as exc:
        print("ROSETTA_RIP_HORIZON FAIL " + exc.reason, flush=True)
        return 1
    except Exception:
        print("ROSETTA_RIP_HORIZON FAIL internal", flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
