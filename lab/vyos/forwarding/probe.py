"""One live VyOS guest, two isolated LANs and dual-stack firewall and marking checks."""

from __future__ import annotations

import json
import os
import select
import shlex
import subprocess
import sys
import time
from pathlib import Path

LAN = "rosetta-inside"
WAN = "rosetta-outside"
CANDIDATE = """set interfaces ethernet eth0 address 192.0.2.1/24
set interfaces ethernet eth0 address 2001:db8:1::1/64
set interfaces ethernet eth1 address 198.51.100.1/24
set interfaces ethernet eth1 address 2001:db8:2::1/64
set firewall ipv4 forward filter default-action drop
set firewall ipv4 forward filter rule 10 action accept
set firewall ipv4 forward filter rule 10 state established
set firewall ipv4 forward filter rule 20 action accept
set firewall ipv4 forward filter rule 20 source address 192.0.2.2/32
set firewall ipv4 forward filter rule 20 destination address 198.51.100.2/32
set firewall ipv4 forward filter rule 20 protocol udp
set firewall ipv4 forward filter rule 20 destination port 33001
set firewall ipv4 forward filter rule 20 set dscp 46
set firewall ipv6 forward filter default-action drop
set firewall ipv6 forward filter rule 10 action accept
set firewall ipv6 forward filter rule 10 state established
set firewall ipv6 forward filter rule 20 action accept
set firewall ipv6 forward filter rule 20 source address 2001:db8:1::2/128
set firewall ipv6 forward filter rule 20 destination address 2001:db8:2::2/128
set firewall ipv6 forward filter rule 20 protocol udp
set firewall ipv6 forward filter rule 20 destination port 33001
set firewall ipv6 forward filter rule 20 set dscp 34
"""
# Test a second source on the same LAN and an adjacent destination port
# between two positive controls. Use independent 5-tuples for every packet.
FLOWS = tuple(
    (
        f"v{af}_{case}",
        control if case == "source" else local,
        remote,
        33002 if case == "port" else 33001,
        34000 + 10 * i,
        mark if case in {"before", "after"} else 0,
    )
    for af, local, control, remote, mark in (
        (4, "192.0.2.2", "192.0.2.3", "198.51.100.2", 46),
        (6, "2001:db8:1::2", "2001:db8:1::3", "2001:db8:2::2", 34),
    )
    for i, case in enumerate(("before", "source", "port", "after"))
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
    "counters",
    "internal",
    *(
        name + "_" + step
        for name, *_ in FLOWS
        for step in ("listen", "client", "server", "mark", "delta")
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
        json.loads(run(["ip", "-4", "-j", "route", "show", "default"], "isolation"))
        + json.loads(run(["ip", "-6", "-j", "route", "show", "default"], "isolation")),
        run(["ip", "netns", "list"], "isolation"),
    )


def verify_topology(links, routes, namespaces):
    found = {
        r["ifname"]: r.get("address")
        for r in links
        if r["ifname"].startswith("eth") or r.get("link_type") == "ether"
    }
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
            if line.startswith(("set firewall ", "set interfaces ethernet ")):
                raise Failed("readback") from None
            continue
        if words not in expected:
            if words[:2] == ("set", "firewall") or words[:5] in {
                ("set", "interfaces", "ethernet", eth, "address") for eth in ("eth0", "eth1")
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


def endpoint(ns, dev, addresses, gateway, gateway6, created):
    run(["ip", "netns", "add", ns], "topology")
    created.append(ns)
    run(["ip", "link", "set", dev, "netns", ns], "topology")

    def invoke(*args):
        run(["ip", "-n", ns, *args], "topology")

    invoke("link", "set", "lo", "up")
    invoke("link", "set", dev, "up")
    for addr in addresses:
        if ":" in addr:
            invoke("-6", "address", "add", addr + "/64", "dev", dev, "nodad")
        else:
            invoke("address", "add", addr + "/24", "dev", dev)
    invoke("route", "add", "default", "via", gateway, "dev", dev)
    invoke("-6", "route", "add", "default", "via", gateway6, "dev", dev)


def counter_values(data, family, chain):
    """Pin rule order, verdicts and counter cardinality before using a delta."""
    values = []
    for entry in data["nftables"]:
        if "rule" not in entry:
            continue
        rule = entry["rule"]
        if (rule.get("family"), rule.get("table"), rule.get("chain")) != (
            family,
            "vyos_filter",
            chain,
        ):
            raise Failed("counters")
        counts = [expr["counter"].get("packets") for expr in rule["expr"] if "counter" in expr]
        verdicts = [
            key
            for expr in rule["expr"]
            for key in expr
            if key in {"accept", "drop", "reject", "jump", "return", "goto"}
        ]
        if (
            len(counts) != 1
            or type(counts[0]) is not int
            or counts[0] < 0
            or verdicts != ["accept" if len(values) < 2 else "drop"]
        ):
            raise Failed("counters")
        values.append(counts[0])
    if len(values) != 3:
        raise Failed("counters")
    return tuple(values)


def counters(af):
    family, chain = (
        ("ip", "VYOS_FORWARD_filter") if af == "4" else ("ip6", "VYOS_IPV6_FORWARD_filter")
    )
    data = json.loads(run(["nft", "-j", "list", "chain", family, "vyos_filter", chain], "counters"))
    return counter_values(data, family, chain)


COMMON = """import select, socket, sys
local, remote, port, base, mark = sys.argv[1:]
port, base, mark = map(int, (port, base, mark))
v6 = ':' in local
family = socket.AF_INET6 if v6 else socket.AF_INET
level = socket.IPPROTO_IPV6 if v6 else socket.IPPROTO_IP
traffic = socket.IPV6_TCLASS if v6 else socket.IP_TOS
def payload(port):
    return ('ROSETTA-UDP-%d' % port).encode('ascii')
"""

SERVER = (
    COMMON
    + """
with socket.socket(family,socket.SOCK_DGRAM) as s:
    s.setsockopt(level,socket.IPV6_RECVTCLASS if v6 else socket.IP_RECVTOS,1)
    s.bind((remote,port))
    print('ready',flush=True)
    if not mark:
        # Keep the socket bound until all probes and the no-reply window finish.
        if sys.stdin.readline()!='done\\n' or select.select([s],[],[],0.4)[0]:
            sys.exit(3)
        sys.exit(0)
    s.settimeout(10)
    missing=set(range(base,base+3))
    while missing:
        body, control, flags, peer = s.recvmsg(96,256)
        if flags or peer[0]!=local or peer[1] not in missing or body!=payload(peer[1]):
            sys.exit(4)
        if [int.from_bytes(raw,sys.byteorder) for kind, opt, raw in control
                if (kind,opt)==(level,traffic)]!=[mark<<2]:
            sys.exit(5)
        missing.remove(peer[1])
        s.sendto(b'OK-'+body,peer)
"""
)

CLIENT = (
    COMMON
    + """
sockets={}
for n in range(base,base+3):
    s=socket.socket(family,socket.SOCK_DGRAM)
    sockets[s]=n
    s.setsockopt(level,traffic,8<<2)
    s.bind((local,n))
    if s.getsockopt(level,traffic)!=8<<2 or s.sendto(payload(n),(remote,port))!=len(payload(n)):
        sys.exit(4)
if not mark:
    sys.exit(int(bool(select.select(list(sockets),[],[],1.25)[0])))
for s,n in sockets.items():
    s.settimeout(5)
    body,peer=s.recvfrom(96)
    if body!=b'OK-'+payload(n) or peer[:2]!=(remote,port):
        sys.exit(3)
"""
)


def exchange(flow):
    label, local, remote, port, base, mark = flow

    def argv(ns, program):
        return [
            "ip",
            "netns",
            "exec",
            ns,
            sys.executable,
            "-I",
            "-c",
            program,
            local,
            remote,
            str(port),
            str(base),
            str(mark),
        ]

    before = counters(label[1])
    listener = subprocess.Popen(
        argv(WAN, SERVER), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
    )
    try:
        if (
            not select.select([listener.stdout], [], [], 10)[0]
            or listener.stdout.readline() != b"ready\n"
        ):
            raise Failed(label + "_listen")
        try:
            run(argv(LAN, CLIENT), label + "_client", timeout=20)
        except Failed:
            if listener.poll() == 5:
                raise Failed(label + "_mark") from None
            raise
        if not mark:
            listener.stdin.write(b"done\n")
            listener.stdin.flush()
        if listener.wait(timeout=12) != 0:
            raise Failed(label + "_server")
    finally:
        if listener.poll() is None:
            listener.kill()
        listener.wait(timeout=3)
        listener.stdin.close()
        listener.stdout.close()
    after = counters(label[1])
    delta = tuple(b - a for a, b in zip(before, after, strict=True))
    if delta != ((3, 3, 0) if mark else (0, 0, 3)):
        raise Failed(label + "_delta")
    return delta


def main():
    print("\nROSETTA_STARTED", flush=True)
    created = []
    failed = None
    try:
        preflight()
        encoded = configure()
        print("\nROSETTA_FW_READBACK " + encoded, flush=True)
        endpoint(
            LAN,
            "eth2",
            ["192.0.2.2", "192.0.2.3", "2001:db8:1::2", "2001:db8:1::3"],
            "192.0.2.1",
            "2001:db8:1::1",
            created,
        )
        endpoint(
            WAN, "eth3", ["198.51.100.2", "2001:db8:2::2"], "198.51.100.1", "2001:db8:2::1", created
        )
        time.sleep(3)
        for flow in FLOWS:
            delta = exchange(flow)
            print("\nROSETTA_FW_FLOW", flow[0], *delta, flush=True)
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
    print("\nROSETTA_FW_RESULT " + ("fail " + failed if failed else "pass"), flush=True)
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(main())
