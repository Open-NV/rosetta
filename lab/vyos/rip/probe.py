"""Guest-only RIP exchange. Emits ordered, bounded markers and no packets."""

from __future__ import annotations

import json
import os
import select
import shlex
import subprocess
import sys
import time
from pathlib import Path

NAMESPACE = "rosetta-peer"
LOCAL = "198.51.100.0/24"
EXCLUDED_LOCAL = "198.19.0.0/24"
ACCEPT = "203.0.113.0/24"
DENY = "198.18.0.0/24"
CANDIDATE = """set interfaces ethernet eth0 address '192.0.2.1/30'
set interfaces ethernet eth2 address '198.51.100.1/24'
set interfaces ethernet eth3 address '198.19.0.1/24'
set policy prefix-list PARTNER-IN rule 10 action 'permit'
set policy prefix-list PARTNER-IN rule 10 prefix '203.0.113.0/24'
set policy prefix-list PARTNER-IN rule 20 action 'deny'
set policy prefix-list PARTNER-IN rule 20 prefix '0.0.0.0/0'
set policy prefix-list PARTNER-IN rule 20 le '32'
set policy prefix-list PARTNER-OUT rule 10 action 'permit'
set policy prefix-list PARTNER-OUT rule 10 prefix '198.51.100.0/24'
set policy prefix-list PARTNER-OUT rule 20 action 'deny'
set policy prefix-list PARTNER-OUT rule 20 prefix '0.0.0.0/0'
set policy prefix-list PARTNER-OUT rule 20 le '32'
set protocols rip network '192.0.2.0/30'
set protocols rip network '198.51.100.0/24'
set protocols rip network '198.19.0.0/24'
set protocols rip passive-interface 'eth2'
set protocols rip passive-interface 'eth3'
set protocols rip interface eth0 send version '2'
set protocols rip interface eth0 receive version '2'
set protocols rip distribute-list interface eth0 prefix-list in 'PARTNER-IN'
set protocols rip distribute-list interface eth0 prefix-list out 'PARTNER-OUT'
set protocols rip timers update '10'
set protocols rip timers timeout '180'
set protocols rip timers garbage-collection '120'
"""
EXPECTED = [tuple(shlex.split(line)) for line in CANDIDATE.splitlines()]
EMPTY_PARENTS = {("set", "interfaces", "ethernet", port) for port in ("eth0", "eth2", "eth3")}
PEER_FAILURES = frozenset(
    (
        "ip_inspection_failed",
        "peer_namespace_mismatch",
        "interface_state_mismatch",
        "address_mismatch",
        "socket_setup_failed",
        "send_failed",
        "invalid_rip_packet",
        "unexpected_router_export",
        "control_timeout",
        "unexpected_control",
        "export_not_seen",
        "worker_failure",
    )
)
FAILURES = PEER_FAILURES | frozenset(
    (
        "preflight",
        "interfaces",
        "default_route",
        "namespace",
        "configure",
        "commit",
        "readback",
        "connected",
        "peer_setup",
        "peer_start",
        "peer_failed",
        "peer_timeout",
        "peer_output",
        "route_lookup",
        "wrong_next_hop",
        "denied_route",
        "import_timeout",
        "export_timeout",
        "withdrawal",
        "withdrawal_timeout",
        "peer_exit",
        "cleanup",
        "internal",
    )
)


class Failed(Exception):
    def __init__(self, reason):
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


def _json(args, reason: str):
    try:
        value = json.loads(run(args, reason))
    except (ValueError, TypeError):
        raise Failed(reason) from None
    return value


def _all_set_lines(source: str) -> list[tuple[str, ...]]:
    rows = []
    for line in source.splitlines():
        if not line.strip().startswith("set "):
            continue
        try:
            words = tuple(shlex.split(line.strip()))
        except ValueError:
            raise Failed("readback") from None
        if not words or words[0] != "set":
            raise Failed("readback")
        rows.append(words)
    return rows


def _initial_config() -> list[tuple[str, ...]]:
    launch = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]
    source = run(
        launch,
        "readback",
        stdin=b"unset HISTFILE\nsource /opt/vyatta/etc/functions/script-template\nrun show configuration commands\n",
        timeout=40,
    )
    return _all_set_lines(source)


def encode_readback(source: str, initial: list[tuple[str, ...]]) -> str:
    baseline = list(initial)
    if len(baseline) != len(set(baseline)):
        raise Failed("readback")
    if any(row in EXPECTED for row in baseline):
        raise Failed("preflight")
    observed = []
    for row in _all_set_lines(source):
        if row in baseline:
            baseline.remove(row)
        elif row in EXPECTED and row not in observed:
            observed.append(row)
        else:
            raise Failed("readback")
    # VyOS drops an empty Ethernet node once a child is present.
    baseline = [row for row in baseline if row not in EMPTY_PARENTS]
    if baseline or set(observed) != set(EXPECTED) or len(observed) != len(EXPECTED):
        raise Failed("readback")
    source_lines = [line.strip() for line in source.splitlines() if line.strip().startswith("set ")]
    rendered = {}
    for line in source_lines:
        try:
            words = tuple(shlex.split(line))
        except ValueError:
            raise Failed("readback") from None
        if words in EXPECTED:
            if words in rendered or len(line.split()) != len(words):
                raise Failed("readback")
            mask = 0
            for index, (raw, word) in enumerate(zip(line.split(), words, strict=True)):
                if raw == "'" + word + "'":
                    mask |= 1 << index
                elif raw != word:
                    raise Failed("readback")
            rendered[words] = mask
    if set(rendered) != set(EXPECTED):
        raise Failed("readback")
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


def routes(prefix):
    rows = _json(["ip", "-4", "-j", "route", "show", "exact", prefix], "route_lookup")
    if not isinstance(rows, list) or any(
        not isinstance(row, dict) or row.get("dst") != prefix for row in rows
    ):
        raise Failed("route_lookup")
    return rows


def learned():
    if routes(DENY):
        raise Failed("denied_route")
    selected = routes(ACCEPT)
    if not selected:
        return False
    if (
        len(selected) != 1
        or selected[0].get("gateway") != "192.0.2.2"
        or selected[0].get("dev") != "eth0"
    ):
        raise Failed("wrong_next_hop")
    return True


def verify_ports(links):
    if not isinstance(links, list):
        raise Failed("interfaces")
    observed = {
        row["ifname"]: row.get("address", "").lower()
        for row in links
        if isinstance(row, dict) and str(row.get("ifname", "")).startswith("eth")
    }
    expected = {f"eth{i}": f"52:54:00:12:34:{56 + i}" for i in range(4)}
    if observed != expected:
        raise Failed("interfaces")


def preflight():
    if (
        os.geteuid() != 0
        or sys.argv[0] != "/run/rosetta.py"
        or not Path("/opt/vyatta/etc/functions/script-template").is_file()
    ):
        raise Failed("preflight")
    verify_ports(_json(["ip", "-j", "link", "show"], "interfaces"))
    if _json(["ip", "-j", "route", "show", "default"], "default_route") != []:
        raise Failed("default_route")
    if run(["ip", "netns", "list"], "namespace").strip():
        raise Failed("namespace")
    if any(routes(prefix) for prefix in (ACCEPT, DENY, LOCAL, EXCLUDED_LOCAL)):
        raise Failed("preflight")
    initial = _initial_config()
    for row in initial:
        if row[:2] in {("set", "protocols"), ("set", "policy")}:
            raise Failed("preflight")
        if row[:3] == ("set", "interfaces", "ethernet") and len(row) > 4 and row[4] != "hw-id":
            raise Failed("preflight")
    return initial


def connected():
    for prefix, port in (("192.0.2.0/30", "eth0"), (LOCAL, "eth2"), (EXCLUDED_LOCAL, "eth3")):
        rows = routes(prefix)
        if len(rows) != 1 or rows[0].get("dev") != port or "gateway" in rows[0]:
            raise Failed("connected")


def child_event(child, timeout):
    # Unbuffered stdout prevents consuming two events into the Python buffer.
    if not select.select([child.stdout], [], [], timeout)[0]:
        return None
    line = child.stdout.readline(80)
    if line.startswith(b"FAIL "):
        for reason in PEER_FAILURES:
            if line == f"FAIL {reason}\n".encode("ascii"):
                raise Failed(reason)
        raise Failed("peer_failed")
    if line not in {b"STARTED\n", b"EXPORT_VERIFIED\n", b"WITHDRAWN\n", b"DONE\n"}:
        raise Failed("peer_output")
    return line.strip()


def exchange(child):
    if child_event(child, 12) != b"STARTED":
        raise Failed("peer_start")
    exported = False
    accepted = False
    deadline = time.monotonic() + 43
    samples = 0
    while time.monotonic() < deadline:
        event = child_event(child, 0.6)
        if event:
            if event != b"EXPORT_VERIFIED" or exported:
                raise Failed("peer_output")
            exported = True
        present = learned()
        if accepted and not present:
            raise Failed("wrong_next_hop")
        if present:
            accepted = True
            samples += 1
        if exported and samples >= 3:
            break
    else:
        raise Failed("export_timeout" if accepted else "import_timeout")
    child.stdin.write(b"WITHDRAW\n")
    if child_event(child, 6) != b"WITHDRAWN":
        raise Failed("withdrawal")
    deadline = time.monotonic() + 16
    absent = 0
    while time.monotonic() < deadline:
        absent = 0 if learned() else absent + 1
        if absent >= 3:
            break
        time.sleep(0.5)
    else:
        raise Failed("withdrawal_timeout")
    child.stdin.write(b"EXIT\n")
    if child_event(child, 5) != b"DONE" or child.wait(timeout=3) != 0 or child.stdout.read(1):
        raise Failed("peer_exit")
    if learned():
        raise Failed("withdrawal")


def run_peer():
    run(["ip", "link", "set", "dev", "eth1", "netns", NAMESPACE], "namespace")
    base = ["ip", "-n", NAMESPACE]
    run([*base, "address", "add", "192.0.2.2/30", "dev", "eth1"], "peer_setup")
    run([*base, "link", "set", "dev", "eth1", "up"], "peer_setup")
    cmd = ["ip", "netns", "exec", NAMESPACE, sys.executable, "-I", "/run/rosetta.py", "peer"]
    with subprocess.Popen(
        cmd,
        env=_env(),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        bufsize=0,
    ) as child:
        try:
            exchange(child)
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=4)


def probe():
    created = False
    try:
        baseline = preflight()
        masks = configure_and_readback(baseline)
        print("ROSETTA_RIP_READBACK " + masks, flush=True)
        connected()
        if learned():
            raise Failed("preflight")
        run(["ip", "netns", "add", NAMESPACE], "namespace")
        created = True
        run_peer()
        connected()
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
        print("ROSETTA_RIP PASS", flush=True)
        return 0
    except Failed as exc:
        reason = exc.reason
    except Exception:
        reason = "internal"
    print("ROSETTA_RIP FAIL " + reason, flush=True)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
