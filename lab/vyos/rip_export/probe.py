"""Bounded, guest-only static redistribution and RIPv2 observation trial."""

from __future__ import annotations

import os
import select
import shlex
import subprocess
import sys
from pathlib import Path

if __package__:
    from lab.vyos.rip import probe as base
else:
    import base_probe as base

NAMESPACE = "rosetta-export-peer"
P24 = "203.0.113.0/24"
P25 = "198.51.100.128/25"
GW = "192.0.2.14"
STATIC24 = P24
STATIC25 = P25
FAILURES = frozenset(
    {
        "preflight",
        "interfaces",
        "default_route",
        "namespace",
        "configure",
        "commit",
        "readback",
        "route_lookup",
        "next_hop",
        "peer_setup",
        "peer_start",
        "peer_output",
        "peer_failed",
        "unexpected_router_export",
        "observation",
        "positive_control",
        "negative_control",
        "withdrawal",
        "cleanup",
        "internal",
    }
)


class Failed(base.Failed):
    def __init__(self, reason):
        self.reason = reason if reason in FAILURES else "internal"


CASE24 = """set interfaces ethernet eth0 address '192.0.2.1/30'
set interfaces ethernet eth2 address '192.0.2.13/30'
set policy prefix-list RIP-STATIC-24 rule 10 action permit
set policy prefix-list RIP-STATIC-24 rule 10 prefix 203.0.113.0/24
set policy route-map RIP-STATIC-24 rule 10 action permit
set policy route-map RIP-STATIC-24 rule 10 match ip address prefix-list RIP-STATIC-24
set policy prefix-list RIP-DENY rule 20 action permit
set policy prefix-list RIP-DENY rule 20 prefix 198.51.100.128/25
set policy route-map RIP-STATIC-24 rule 20 action deny
set policy route-map RIP-STATIC-24 rule 20 match ip address prefix-list RIP-DENY
set protocols rip network '192.0.2.0/30'
set protocols rip interface eth0 send version '2'
set protocols rip interface eth0 receive version '2'
set protocols rip redistribute static route-map 'RIP-STATIC-24'
set protocols rip timers update '5'
set protocols rip timers timeout '90'
set protocols rip timers garbage-collection '60'
set protocols static route 203.0.113.0/24 next-hop 192.0.2.14
set protocols static route 198.51.100.128/25 next-hop 192.0.2.14
"""
CASE25 = """set interfaces ethernet eth0 address '192.0.2.1/30'
set interfaces ethernet eth2 address '192.0.2.13/30'
set policy prefix-list RIP-STATIC-25 rule 20 action permit
set policy prefix-list RIP-STATIC-25 rule 20 prefix 198.51.100.128/25
set policy route-map RIP-STATIC-25 rule 20 action permit
set policy route-map RIP-STATIC-25 rule 20 match ip address prefix-list RIP-STATIC-25
set policy prefix-list RIP-DENY rule 10 action permit
set policy prefix-list RIP-DENY rule 10 prefix 203.0.113.0/24
set policy route-map RIP-STATIC-25 rule 30 action deny
set policy route-map RIP-STATIC-25 rule 30 match ip address prefix-list RIP-DENY
set protocols rip network '192.0.2.0/30'
set protocols rip interface eth0 send version '2'
set protocols rip interface eth0 receive version '2'
set protocols rip redistribute static route-map 'RIP-STATIC-25'
set protocols rip timers update '5'
set protocols rip timers timeout '90'
set protocols rip timers garbage-collection '60'
set protocols static route 198.51.100.128/25 next-hop 192.0.2.14
set protocols static route 203.0.113.0/24 next-hop 192.0.2.14
"""
CASES = (CASE24, CASE25)
EXPECTED = tuple([tuple(shlex.split(line)) for line in case.splitlines()] for case in CASES)
EMPTY_PARENTS = {("set", "interfaces", "ethernet", port) for port in ("eth0", "eth2")}


def require(ok, reason):
    if not ok:
        raise Failed(reason)


def preflight():
    require(
        os.geteuid() == 0
        and sys.argv[0] == "/run/rosetta.py"
        and Path("/opt/vyatta/etc/functions/script-template").is_file(),
        "preflight",
    )
    base.verify_ports(base._json(["ip", "-j", "link", "show"], "interfaces"))
    require(
        base._json(["ip", "-j", "route", "show", "default"], "default_route") == [], "default_route"
    )
    require(not base.run(["ip", "netns", "list"], "namespace").strip(), "namespace")
    initial = base._initial_config()
    require(
        not any(row[:2] in {("set", "protocols"), ("set", "policy")} for row in initial),
        "preflight",
    )
    require(
        not any(
            row[:3] == ("set", "interfaces", "ethernet") and len(row) > 4 and row[4] != "hw-id"
            for row in initial
        ),
        "preflight",
    )
    require(not base.routes(P24) and not base.routes(P25), "preflight")
    return initial


def _apply(candidate, expected, initial, deletes=()):
    saved = base.CANDIDATE, base.EXPECTED, base.EMPTY_PARENTS
    try:
        base.CANDIDATE, base.EXPECTED, base.EMPTY_PARENTS = candidate, expected, EMPTY_PARENTS
        if not deletes:
            return base.configure_and_readback(initial)
        commands = [
            "unset HISTFILE",
            "set +o history",
            "source /opt/vyatta/etc/functions/script-template",
            "configure || exit 20",
        ]
        commands.extend(command + " || exit 21" for command in deletes)
        commands.extend(line + " || exit 21" for line in candidate.splitlines() if line)
        commands += [
            "printf '\\nROSETTA_CONFIGURED\\n'",
            "commit || exit 22",
            "printf '\\nROSETTA_COMMITTED\\n'",
            "exit",
        ]
        launch = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]
        output = base.run(
            launch, "configure", stdin=("\n".join(commands) + "\n").encode("ascii"), timeout=100
        )
        require("ROSETTA_CONFIGURED" in output, "configure")
        require("ROSETTA_COMMITTED" in output, "commit")
        output = base.run(
            launch,
            "readback",
            stdin=b"unset HISTFILE\nsource /opt/vyatta/etc/functions/script-template\nrun show configuration commands\n",
            timeout=40,
        )
        return base.encode_readback(output, initial)
    finally:
        base.CANDIDATE, base.EXPECTED, base.EMPTY_PARENTS = saved


def _route(prefix):
    rows = base._json(["ip", "-4", "-j", "route", "show", "exact", prefix], "route_lookup")
    require(
        isinstance(rows, list)
        and len(rows) == 1
        and rows[0].get("dst") == prefix
        and rows[0].get("gateway") == GW
        and rows[0].get("dev") == "eth2",
        "next_hop",
    )


def _route_absent(prefix):
    rows = base._json(["ip", "-4", "-j", "route", "show", "exact", prefix], "route_lookup")
    require(rows == [], "withdrawal")


def _event(child, timeout):
    if not select.select([child.stdout], [], [], max(0.0, timeout))[0]:
        return None
    line = child.stdout.readline(100)
    if line.startswith(b"FAIL "):
        reason = line[5:].decode("ascii", "ignore").strip()
        raise Failed(reason if reason in FAILURES else "peer_failed")
    if line.startswith(b"OBS "):
        return line.decode("ascii", "strict").strip()
    if line not in {b"STARTED\n", b"DONE\n"}:
        raise base.Failed("peer_output")
    return line.decode("ascii").strip()


def _observe(child, stage, duration=18):
    child.stdin.write((f"OBSERVE {stage} {duration}\n").encode("ascii"))
    event = _event(child, duration + 3)
    require(event is not None and event.startswith(f"OBS {stage} "), "observation")
    fields = event.split()
    require(len(fields) == 6, "peer_output")
    seen, absent, updates, poison = map(int, fields[2:])
    require(
        1 <= updates <= 99 and absent == updates and seen <= updates and poison <= updates,
        "observation",
    )
    if stage == "withdraw":
        require(seen == 0 and absent >= 3 and poison >= 1, "withdrawal")
    else:
        require(seen >= 1, "positive_control")
        require(absent >= 3, "negative_control")
        require(poison == 0, "observation")
    return seen, absent, updates, poison


def run_trial():
    initial = preflight()
    masks24 = _apply(CASE24, EXPECTED[0], initial)
    print("ROSETTA_RIP_EXPORT_READBACK_24 " + masks24, flush=True)
    _route(P24)
    _route(P25)
    base.run(["ip", "netns", "add", NAMESPACE], "namespace")
    base.run(["ip", "link", "set", "dev", "eth1", "netns", NAMESPACE], "peer_setup")
    base.run(["ip", "link", "set", "dev", "eth3", "netns", NAMESPACE], "peer_setup")
    ip = ["ip", "-n", NAMESPACE]
    base.run([*ip, "address", "add", "192.0.2.2/30", "dev", "eth1"], "peer_setup")
    base.run([*ip, "address", "add", "192.0.2.14/30", "dev", "eth3"], "peer_setup")
    base.run([*ip, "link", "set", "dev", "eth1", "up"], "peer_setup")
    base.run([*ip, "link", "set", "dev", "eth3", "up"], "peer_setup")
    cmd = ["ip", "netns", "exec", NAMESPACE, sys.executable, "-I", "/run/rosetta.py", "peer"]
    with subprocess.Popen(
        cmd,
        env=base._env(),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        bufsize=0,
    ) as child:
        try:
            require(_event(child, 8) == "STARTED", "peer_start")
            # Worker has already initialized sockets. First observe the /24 and its /25 negative control.
            obs24 = _observe(child, "24")
            print(
                f"ROSETTA_RIP_EXPORT_OBSERVED_24 {obs24[0]} {obs24[1]} {obs24[2]} {obs24[3]}",
                flush=True,
            )
            delete24 = [
                "delete protocols rip redistribute static",
                "delete policy route-map RIP-STATIC-24",
                "delete policy prefix-list RIP-STATIC-24",
                "delete policy prefix-list RIP-DENY",
            ]
            masks25 = _apply(CASE25, EXPECTED[1], initial, delete24)
            print("ROSETTA_RIP_EXPORT_READBACK_25 " + masks25, flush=True)
            _route(P25)
            _route(P24)
            obs25 = _observe(child, "25")
            print(
                f"ROSETTA_RIP_EXPORT_OBSERVED_25 {obs25[0]} {obs25[1]} {obs25[2]} {obs25[3]}",
                flush=True,
            )
            delete25 = ["delete protocols static route 198.51.100.128/25"]
            withdrawn_expected = [
                row
                for row in EXPECTED[1]
                if row
                != tuple(
                    shlex.split("set protocols static route 198.51.100.128/25 next-hop 192.0.2.14")
                )
            ]
            masks_withdrawn = _apply(
                "\n".join(" ".join(row) for row in withdrawn_expected) + "\n",
                withdrawn_expected,
                initial,
                delete25,
            )
            print("ROSETTA_RIP_EXPORT_READBACK_WITHDRAW " + masks_withdrawn, flush=True)
            _route(P24)
            _route_absent(P25)
            obs_withdraw = _observe(child, "withdraw")
            print(
                f"ROSETTA_RIP_EXPORT_OBSERVED_WITHDRAWAL {obs_withdraw[0]} {obs_withdraw[1]} {obs_withdraw[2]} {obs_withdraw[3]}",
                flush=True,
            )
            child.stdin.write(b"EXIT\n")
            require(
                _event(child, 5) == "DONE"
                and child.wait(timeout=4) == 0
                and child.stdout.read(1) == b"",
                "peer_output",
            )
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=4)
    base.run(["ip", "netns", "del", NAMESPACE], "cleanup")
    require(not base.run(["ip", "netns", "list"], "cleanup").strip(), "cleanup")


def main():
    if sys.argv[1:] == ["peer"]:
        import export_peer

        return export_peer.main()
    print("\nROSETTA_STARTED", flush=True)
    try:
        run_trial()
        print("ROSETTA_RIP_EXPORT PASS", flush=True)
        return 0
    except base.Failed as exc:
        reason = exc.reason if exc.reason in FAILURES else "internal"
    except Exception:
        reason = "internal"
    try:
        if NAMESPACE in base.run(["ip", "netns", "list"], "cleanup"):
            base.run(["ip", "netns", "del", NAMESPACE], "cleanup")
    except Exception:
        pass
    print("ROSETTA_RIP_EXPORT FAIL " + reason, flush=True)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
