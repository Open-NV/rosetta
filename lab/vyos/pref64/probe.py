#!/usr/bin/env python3
"""Bounded VyOS PREF64 configuration and exact readback probe."""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

CANDIDATE = """set interfaces ethernet eth0 address 2001:db8:100::1/64
set service router-advert interface eth0 interval max 600
set service router-advert interface eth0 nat64prefix 2001:db8::/32
set service router-advert interface eth0 nat64prefix 2001:db8:4000::/40 valid-lifetime 1200
set service router-advert interface eth0 nat64prefix 2001:db8:4800::/48
set service router-advert interface eth0 nat64prefix 2001:db8:5600::/56 valid-lifetime 1800
set service router-advert interface eth0 nat64prefix 2001:db8:6400::/64
set service router-advert interface eth0 nat64prefix 64:ff9b::/96 valid-lifetime 3600
"""
EXPECTED = tuple(tuple(shlex.split(line)) for line in CANDIDATE.splitlines() if line)
FAILURES = frozenset(
    {
        "preflight",
        "interfaces",
        "routes",
        "configure",
        "commit",
        "readback",
        "internal",
        "baseline",
        "missing",
        "unexpected",
    }
)


class Failed(Exception):
    def __init__(self, reason: str):
        self.reason = reason if reason in FAILURES else "internal"


def run(args, reason: str, *, stdin: bytes | None = None, timeout: float = 8.0) -> str:
    try:
        result = subprocess.run(
            args,
            input=stdin,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=timeout,
            check=False,
            env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C", "HISTFILE": "/dev/null"},
        )
        if result.returncode:
            raise Failed(reason)
        return result.stdout.decode("ascii", errors="strict")
    except (OSError, subprocess.TimeoutExpired, UnicodeError):
        raise Failed(reason) from None


def rows(source: str) -> list[tuple[str, ...]]:
    result = []
    for line in source.splitlines():
        if line.strip().startswith("set "):
            try:
                result.append(tuple(shlex.split(line.strip())))
            except ValueError:
                raise Failed("readback") from None
    return result


def read_config() -> list[tuple[str, ...]]:
    launch = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]
    source = run(
        launch,
        "readback",
        stdin=b"unset HISTFILE\nsource /opt/vyatta/etc/functions/script-template\nrun show configuration commands\n",
        timeout=40,
    )
    return rows(source)


def verify_preflight(*, paired: bool = False) -> list[tuple[str, ...]]:
    script = Path("/run/rosetta.py")
    if os.geteuid() != 0 or Path(__file__).resolve() != (script / "fixed.py" if paired else script):
        raise Failed("preflight")
    if not Path("/opt/vyatta/etc/functions/script-template").is_file():
        raise Failed("preflight")
    links = json.loads(run(["ip", "-j", "link", "show"], "interfaces"))
    by_name = {row.get("ifname"): row for row in links if isinstance(row, dict)}
    expected = {"eth0": "52:54:00:12:34:56"}
    if paired:
        expected["eth1"] = "52:54:00:12:34:57"
    if {
        name: row.get("address", "").lower()
        for name, row in by_name.items()
        if isinstance(name, str) and name.startswith("eth")
    } != expected:
        raise Failed("interfaces")
    routes = json.loads(run(["ip", "-j", "route", "show", "default"], "routes"))
    if not isinstance(routes, list) or routes:
        raise Failed("routes")
    routes6 = json.loads(run(["ip", "-j", "-6", "route", "show", "default"], "routes"))
    if not isinstance(routes6, list) or routes6:
        raise Failed("routes")
    return read_config()


def encode_readback(source: str, initial: list[tuple[str, ...]]) -> str:
    baseline = list(initial)
    if len(baseline) != len(set(baseline)) or any(row in EXPECTED for row in baseline):
        raise Failed("preflight")
    observed = []
    rendered = {}
    for line in source.splitlines():
        if not line.strip().startswith("set "):
            continue
        try:
            words = tuple(shlex.split(line.strip()))
        except ValueError:
            raise Failed("readback") from None
        if words in baseline:
            baseline.remove(words)
        elif words in EXPECTED and words not in observed:
            observed.append(words)
            tokens = line.strip().split()
            if len(tokens) != len(words):
                raise Failed("readback")
            mask = 0
            for index, (raw, word) in enumerate(zip(tokens, words, strict=True)):
                if raw == "'" + word + "'":
                    mask |= 1 << index
                elif raw != word:
                    raise Failed("readback")
            rendered[words] = mask
        else:
            raise Failed("unexpected")
    # A bare boot-time parent disappears when the address creates a child.
    # No populated interface or other baseline setting may disappear.
    if baseline and baseline != [("set", "interfaces", "ethernet", "eth0")]:
        raise Failed("baseline")
    if set(observed) != set(EXPECTED) or len(observed) != len(EXPECTED):
        raise Failed("missing")
    return ",".join(str(rendered[row]) for row in EXPECTED)


def configure_and_readback(initial: list[tuple[str, ...]]) -> str:
    commands = [
        "unset HISTFILE",
        "set +o history",
        "source /opt/vyatta/etc/functions/script-template",
        "configure || exit 20",
        *(line + " || exit 21" for line in CANDIDATE.splitlines() if line),
        "printf '\\nROSETTA_CONFIGURED\\n'",
        "commit || exit 22",
        "printf '\\nROSETTA_COMMITTED\\n'",
        "exit",
    ]
    launch = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]
    output = run(
        launch, "configure", stdin=("\n".join(commands) + "\n").encode("ascii"), timeout=120
    )
    if "ROSETTA_CONFIGURED" not in output:
        raise Failed("configure")
    if "ROSETTA_COMMITTED" not in output:
        raise Failed("commit")
    readback = run(
        launch,
        "readback",
        stdin=b"unset HISTFILE\nsource /opt/vyatta/etc/functions/script-template\nrun show configuration commands\n",
        timeout=40,
    )
    return encode_readback(readback, initial)


def main() -> int:
    print("\nROSETTA_STARTED", flush=True)
    try:
        initial = verify_preflight()
        masks = configure_and_readback(initial)
        print(f"ROSETTA_PREF64_READBACK {masks}")
        print(
            "ROSETTA_PREF64 status=PASS prefixes=6 lengths=32,40,48,56,64,96 explicit_lifetimes=3"
        )
        return 0
    except Failed as error:
        reason = (
            "readback" if error.reason in {"baseline", "missing", "unexpected"} else error.reason
        )
        print(f"ROSETTA_PREF64 status=FAIL reason={reason}")
        return 1
    except Exception:
        print("ROSETTA_PREF64 status=FAIL reason=internal")
        return 1


if __name__ == "__main__":
    sys.exit(main())
