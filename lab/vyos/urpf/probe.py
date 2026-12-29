"""One isolated VyOS guest, two Ethernet links and two ordinary UDP endpoints."""

from __future__ import annotations

import json
import os
import re
import select
import shlex
import subprocess
import sys
import time
from pathlib import Path

if __package__:
    from ..forwarding import probe as fixed
else:
    import fixed

BASE = """set interfaces ethernet eth0 address 192.0.2.1/24
set interfaces ethernet eth0 address 2001:db8:1::1/64
set interfaces ethernet eth1 address 198.51.100.1/24
set interfaces ethernet eth1 address 2001:db8:2::1/64
set protocols static route 203.0.113.10/32 next-hop 198.51.100.2
set protocols static route6 2001:db8:3::10/128 next-hop 2001:db8:2::2
set interfaces ethernet eth0 ip source-validation strict
set interfaces ethernet eth0 ipv6 source-validation strict
"""
MODES = ("strict", "loose", "disable", "strict")
LABELS = ("connected", "asymmetric", "unrouted", "connected_after")
SOURCES = {
    4: ("192.0.2.2", "203.0.113.10", "203.0.113.11", "192.0.2.2"),
    6: ("2001:db8:1::2", "2001:db8:3::10", "2001:db8:3::11", "2001:db8:1::2"),
}
SINK = {4: "198.51.100.2", 6: "2001:db8:2::2"}
RESULTS = {"strict": "3003", "loose": "3303", "disable": "3333"}
FAILURES = {
    "preflight",
    "isolation",
    "configure",
    "commit",
    "show",
    "readback",
    "topology",
    "routes",
    "listen",
    "sender",
    "receiver",
    "cleanup",
    "internal",
}
Failed = fixed.Failed
run = fixed.run


def candidate(mode):
    if mode not in MODES:
        raise ValueError("Unsupported trial")
    return BASE.replace("validation strict", "validation " + mode)


def preflight():
    if (
        os.geteuid() != 0
        or Path(sys.argv[0]).resolve() != Path("/run/rosetta.py")
        or not Path("/opt/vyatta/etc/functions/script-template").is_file()
        or not any(
            line.split()[1:3] == ["/run", "tmpfs"]
            for line in Path("/proc/mounts").read_text().splitlines()
        )
    ):
        raise Failed("preflight")
    fixed.verify_topology(
        json.loads(run(["ip", "-j", "link", "show"], "isolation")),
        json.loads(run(["ip", "-4", "-j", "route", "show", "default"], "isolation"))
        + json.loads(run(["ip", "-6", "-j", "route", "show", "default"], "isolation")),
        run(["ip", "netns", "list"], "isolation"),
    )


def expected(mode, family):
    return RESULTS[mode]


def encode_readback(lines, mode, *, inputs=candidate):
    """Require exact membership. Export only the positions of single quotes."""
    expected = {tuple(line.split()): i for i, line in enumerate(inputs(mode).splitlines())}
    seen = {}
    for line in lines:
        if not line.startswith(
            ("set protocols static ", "set interfaces ethernet ", "set firewall ")
        ):
            continue
        try:
            words = tuple(shlex.split(line))
        except ValueError:
            raise Failed("readback") from None
        if words not in expected:
            if (
                words[:2] == ("set", "firewall")
                or words[:3] == ("set", "protocols", "static")
                or "source-validation" in words
                or "address" in words
            ):
                raise Failed("readback")
            continue
        index = expected[words]
        if index in seen or len(words) != len(line.split()):
            raise Failed("readback")
        mask = 0
        for pos, (raw, word) in enumerate(zip(line.split(), words, strict=True)):
            if raw == "'" + word + "'":
                mask |= 1 << pos
            elif raw != word:
                raise Failed("readback")
        seen[index] = mask
    if len(seen) != len(expected):
        raise Failed("readback")
    return ",".join(str(seen[n]) for n in range(len(expected)))


def configure(i, *, modes=MODES, inputs=candidate):
    mode = modes[i]
    commands = inputs(mode).splitlines()
    previous = set(inputs(modes[i - 1]).splitlines()) if i else set()
    # These plans change values on the same paths. No path is removed.
    if previous and {line.rsplit(" ", 1)[0] for line in previous} != {
        line.rsplit(" ", 1)[0] for line in commands
    }:
        raise Failed("configure")
    launch = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]
    init = ["unset HISTFILE", "set +o history", "source /opt/vyatta/etc/functions/script-template"]
    script = [
        *init,
        "configure || exit 20",
        *(line + " || exit 21" for line in commands if line not in previous),
        "printf '\\nROSETTA_SET_OK\\n'",
        "commit || exit 22",
        "printf '\\nROSETTA_COMMITTED\\n'",
        "exit",
    ]
    response = run(launch, "configure", ("\n".join(script) + "\n").encode("ascii"), 120)
    if "ROSETTA_SET_OK" not in response:
        raise Failed("configure")
    if "ROSETTA_COMMITTED" not in response:
        raise Failed("commit")
    raw = run(
        launch,
        "show",
        ("\n".join(init + ["run show configuration commands"]) + "\n").encode("ascii"),
        40,
    )
    return encode_readback(raw.splitlines(), mode, inputs=inputs)


def setup(created):
    fixed.endpoint(
        fixed.LAN, "eth2", [SOURCES[4][0], SOURCES[6][0]], "192.0.2.1", "2001:db8:1::1", created
    )
    fixed.endpoint(fixed.WAN, "eth3", [SINK[4], SINK[6]], "198.51.100.1", "2001:db8:2::1", created)
    # Both extra addresses belong to the sending namespace on its own loopback.
    for af in (4, 6):
        for addr in SOURCES[af][1:3]:
            run(
                [
                    "ip",
                    "-n",
                    fixed.LAN,
                    "address",
                    "add",
                    addr + ("/32" if af == 4 else "/128"),
                    "dev",
                    "lo",
                ],
                "topology",
            )
    time.sleep(3)


def verify_routes():
    for af in (4, 6):
        cmd = ["ip", f"-{af}", "-j", "route"]
        connected, alternate, unknown, _ = SOURCES[af]
        for address, dev in ((connected, "eth0"), (alternate, "eth1"), (SINK[af], "eth1")):
            routes = json.loads(run(cmd + ["get", address], "routes"))
            if len(routes) != 1 or routes[0].get("dev") != dev:
                raise Failed("routes")
            if address == alternate and routes[0].get("gateway") != SINK[af]:
                raise Failed("routes")
        routes = json.loads(run(cmd + ["show", "table", "all", "match", unknown], "routes"))
        if any(r.get("type") != "unreachable" or "gateway" in r or "nexthops" in r for r in routes):
            raise Failed("routes")


SHARED = """import sys, socket, select, time
target, port, *senders=sys.argv[1:]
family=socket.AF_INET6 if ":" in target else socket.AF_INET
port=int(port)
expected={(s,port+10+i*3+j):i for i,s in enumerate(senders) for j in range(3)}
def payload(n): return ("ROSETTA-URPF-%d" % n).encode("ascii")
"""
CLIENT = (
    SHARED
    + """
for addr,n in expected:
    with socket.socket(family,socket.SOCK_DGRAM) as sock:
        sock.bind((addr,n))
        body=payload(n)
        if sock.sendto(body,(target,port))!=len(body):
            sys.exit(2)
    time.sleep(0.04)
"""
)
SERVER = (
    SHARED
    + """
with socket.socket(family,socket.SOCK_DGRAM) as sock:
    sock.bind((target,port))
    print("ready",flush=True)
    if sys.stdin.readline()!="done\\n": sys.exit(3)
    counts=[0]*4
    deadline=time.monotonic()+1.5
    while True:
        left=deadline-time.monotonic()
        if left<=0 or not select.select([sock],[],[],left)[0]: break
        body,peer=sock.recvfrom(96)
        key=peer[:2]
        if key not in expected or body!=payload(peer[1]): sys.exit(4)
        counts[expected.pop(key)]+=1
    print("".join(map(str,counts)))
"""
)


def exchange(i, af):
    args = [SINK[af], str(35000 + i * 100 + af * 30), *SOURCES[af]]

    def cmd(ns, program):
        return ["ip", "netns", "exec", ns, sys.executable, "-I", "-c", program, *args]

    p = subprocess.Popen(
        cmd(fixed.WAN, SERVER),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    try:
        if not select.select([p.stdout], [], [], 10)[0] or p.stdout.readline() != b"ready\n":
            raise Failed("listen")
        run(cmd(fixed.LAN, CLIENT), "sender", timeout=15)
        result, _ = p.communicate(b"done\n", timeout=10)
        if p.returncode or not re.fullmatch(rb"[0-3]{4}\n", result):
            raise Failed("receiver")
        return result.decode("ascii").strip()
    finally:
        if p.poll() is None:
            p.kill()
        p.wait(timeout=5)
        p.stdout.close()
        p.stdin.close()


def main(*, modes=MODES, inputs=candidate):
    print("\nROSETTA_STARTED", flush=True)
    created = []
    failure = None
    try:
        preflight()
        for i in range(len(modes)):
            mask = configure(i, modes=modes, inputs=inputs)
            print(f"\nROSETTA_RPF readback {i} {mask}", flush=True)
            if not i:
                setup(created)
            time.sleep(2)
            verify_routes()
            for af in (4, 6):
                counts = exchange(i, af)
                print(f"\nROSETTA_RPF udp {i} {af} {counts}", flush=True)
    except Failed as exc:
        failure = str(exc) if str(exc) in FAILURES else "internal"
    except Exception:
        failure = "internal"
    finally:
        for ns in reversed(created):
            try:
                run(["ip", "netns", "del", ns], "cleanup")
            except Failed:
                failure = "cleanup"
    print("\nROSETTA_RPF " + ("fail " + failure if failure else "complete"), flush=True)
    return int(bool(failure))


if __name__ == "__main__":
    sys.exit(main())
