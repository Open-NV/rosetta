"""Test a source exemption before a broader NAT rule in one isolated VyOS guest."""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

INSIDE = "192.0.2.2"
CONTROL = "192.0.2.3"
OUTSIDE = "198.51.100.2"
PUBLIC = "198.51.100.1"
LAN = "rosetta-inside"
WAN = "rosetta-outside"
CANDIDATE = """set interfaces ethernet eth0 address 192.0.2.1/24
set interfaces ethernet eth1 address 198.51.100.1/24
set nat source rule 10 outbound-interface name eth1
set nat source rule 10 source address 192.0.2.3
set nat source rule 10 exclude
set nat source rule 110 outbound-interface name eth1
set nat source rule 110 source address 192.0.2.0/24
set nat source rule 110 translation address masquerade
set nat destination rule 210 inbound-interface name eth1
set nat destination rule 210 destination address 198.51.100.1
set nat destination rule 210 protocol tcp
set nat destination rule 210 destination port 8443
set nat destination rule 210 translation address 192.0.2.2
set nat destination rule 210 translation port 2443
"""
# (label, client namespace, source, requested address, requested TCP port,
#  server namespace, actual destination, actual TCP port, expected source)
FLOWS = (
    ("snat", LAN, INSIDE, OUTSIDE, 33001, WAN, OUTSIDE, 33001, PUBLIC),
    ("control", LAN, CONTROL, OUTSIDE, 33002, WAN, OUTSIDE, 33002, CONTROL),
    ("dnat", WAN, OUTSIDE, PUBLIC, 8443, LAN, INSIDE, 2443, OUTSIDE),
)

FAILURES = {
    "preflight",
    "isolation",
    "configure",
    "commit",
    "show",
    "readback",
    "topology",
    "cleanup",
    "internal",
    *(
        name + "_" + step
        for name, *_ in FLOWS
        for step in ("listen", "client", "server", "address")
    ),
}


class Failed(Exception):
    pass


def run(args, reason, stdin=None, timeout=10):
    try:
        result = subprocess.run(
            args,
            input=stdin,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=timeout,
            env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C", "HISTFILE": "/dev/null"},
            check=False,
        )
        if result.returncode:
            raise Failed(reason)
        return result.stdout.decode("ascii")
    except (OSError, subprocess.TimeoutExpired, UnicodeError):
        raise Failed(reason) from None


def preflight():
    if (
        os.geteuid() != 0
        or Path(__file__).resolve() != Path("/run/rosetta.py")
        or not Path("/opt/vyatta/etc/functions/script-template").is_file()
    ):
        raise Failed("preflight")
    if not any(
        line.split()[1:3] == ["/run", "tmpfs"]
        for line in Path("/proc/mounts").read_text().splitlines()
    ):
        raise Failed("preflight")
    verify_topology(
        json.loads(run(["ip", "-j", "link", "show"], "isolation")),
        json.loads(run(["ip", "-j", "route", "show", "default"], "isolation")),
        run(["ip", "netns", "list"], "isolation"),
    )


def verify_topology(links, routes, namespaces):
    found = {r["ifname"]: r.get("address") for r in links if r["ifname"].startswith("eth")}
    if found != {f"eth{n}": f"52:54:00:12:34:{56 + n}" for n in range(4)}:
        raise Failed("isolation")
    if any(line.split()[:1] in ([LAN], [WAN]) for line in namespaces.splitlines()):
        raise Failed("isolation")
    for route in routes:
        if (
            route.get("type") not in {"unreachable", "prohibit", "blackhole"}
            or {"dev", "gateway", "nexthops"} & route.keys()
        ):
            raise Failed("isolation")


def encode_readback(lines):
    """Only exact candidate tokens and their quote locations can cross the console."""
    expected = {tuple(line.split()): i for i, line in enumerate(CANDIDATE.splitlines())}
    seen = {}
    for line in lines:
        try:
            words = tuple(shlex.split(line))
        except ValueError:
            continue
        if words not in expected:
            # Refuse unexpected statements in any of the three synthetic rules.
            if words[:5] in {
                ("set", "nat", "source", "rule", "10"),
                ("set", "nat", "source", "rule", "110"),
                ("set", "nat", "destination", "rule", "210"),
            }:
                raise Failed("readback")
            continue
        index = expected[words]
        if index in seen or len(words) != len(line.split()):
            raise Failed("readback")
        mask = 0
        for position, (raw, word) in enumerate(zip(line.split(), words, strict=True)):
            if raw == "'" + word + "'":
                mask |= 1 << position
            elif raw != word:
                raise Failed("readback")
        seen[index] = mask
    if len(seen) != len(expected):
        raise Failed("readback")
    return ",".join(str(seen[i]) for i in range(len(expected)))


def configure():
    script = [
        "unset HISTFILE",
        "set +o history",
        "source /opt/vyatta/etc/functions/script-template",
        "configure || exit 20",
        *(line + " || exit 21" for line in CANDIDATE.splitlines()),
        "printf '\\nROSETTA_SET_OK\\n'",
        "commit || exit 22",
        "printf '\\nROSETTA_COMMITTED\\n'",
        "exit",
    ]
    launch = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]
    response = run(launch, "configure", ("\n".join(script) + "\n").encode("ascii"), 120)
    if "ROSETTA_SET_OK" not in response:
        raise Failed("configure")
    if "ROSETTA_COMMITTED" not in response:
        raise Failed("commit")
    show = b"unset HISTFILE\nsource /opt/vyatta/etc/functions/script-template\nrun show configuration commands\n"
    output = run(launch, "show", show, 40)
    return encode_readback(output.splitlines())


def endpoint(ns, dev, addresses, gateway, created):
    run(["ip", "netns", "add", ns], "topology")
    created.append(ns)
    run(["ip", "link", "set", dev, "netns", ns], "topology")

    def invoke(*args):
        run(["ip", "-n", ns, *args], "topology")

    invoke("link", "set", "lo", "up")
    invoke("link", "set", dev, "up")
    for addr in addresses:
        invoke("address", "add", addr + "/24", "dev", dev)
    invoke("route", "add", "default", "via", gateway, "dev", dev)


SERVER = """import socket, sys
ip,port,expected=sys.argv[1:]
with socket.socket() as s:
    s.settimeout(12)
    s.bind((ip,int(port)))
    s.listen(1)
    print('ready',flush=True)
    connection,peer=s.accept()
    with connection:
        connection.settimeout(5)
        if connection.getsockname()!=(ip,int(port)) or peer[0]!=expected:
            connection.sendall(b'bad')
            sys.exit(3)
        if connection.makefile('rb').readline(64)!=b'rosetta-request\\n':
            sys.exit(4)
        connection.sendall(b'rosetta-response\\n')
"""
CLIENT = """import socket, sys
local,ip,port=sys.argv[1:]
with socket.socket() as s:
    s.settimeout(7)
    s.bind((local,0))
    s.connect((ip,int(port)))
    if s.getpeername()!=(ip,int(port)):
        sys.exit(2)
    s.sendall(b'rosetta-request\\n')
    if s.makefile('rb').readline(64)!=b'rosetta-response\\n':
        sys.exit(3)
"""


def exchange(flow):
    import select

    label, client, local, requested, port, server, actual, translated, expected = flow

    def argv(ns, program, *args):
        return ["ip", "netns", "exec", ns, sys.executable, "-I", "-c", program, *args]

    listener = subprocess.Popen(
        argv(server, SERVER, actual, str(translated), expected),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    try:
        if (
            not select.select([listener.stdout], [], [], 10)[0]
            or listener.stdout.readline() != b"ready\n"
        ):
            raise Failed(label + "_listen")
        try:
            run(argv(client, CLIENT, local, requested, str(port)), label + "_client", timeout=12)
        except Failed:
            if listener.poll() == 3:
                raise Failed(label + "_address") from None
            raise
        if listener.wait(timeout=6) != 0:
            raise Failed(label + "_server")
    finally:
        if listener.poll() is None:
            listener.kill()
        listener.wait(timeout=3)


def main():
    print("\nROSETTA_STARTED", flush=True)
    created = []
    failed = None
    try:
        preflight()
        encoded = configure()
        print("\nROSETTA_NAT_READBACK " + encoded, flush=True)
        endpoint(LAN, "eth2", [INSIDE, CONTROL], "192.0.2.1", created)
        endpoint(WAN, "eth3", [OUTSIDE], PUBLIC, created)
        for flow in FLOWS:
            exchange(flow)
            print("\nROSETTA_NAT_FLOW " + flow[0], flush=True)
    except Failed as exc:
        failed = str(exc) if str(exc) in FAILURES else "internal"
    except Exception:
        failed = "internal"
    finally:
        for ns in reversed(created):
            try:
                run(["ip", "netns", "del", ns], "cleanup")
            except Failed:
                failed = "cleanup"
    print("\nROSETTA_NAT_RESULT " + ("fail " + failed if failed else "pass"), flush=True)
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(main())
