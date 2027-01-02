"""Fixed TCP and UDP port checks on two isolated VyOS Ethernet segments."""

import json
import os
import select
import shlex
import subprocess
import sys
from pathlib import Path

if __package__:
    from lab.vyos.nat44 import probe as base
else:
    import base_probe as base

CANDIDATE = """set interfaces ethernet eth0 address 192.0.2.1/24
set interfaces ethernet eth1 address 198.51.100.1/24
set protocols static route 203.0.113.0/24 next-hop 198.51.100.2
set nat source rule 110 outbound-interface name eth1
set nat source rule 110 source address 192.0.2.0/24
set nat source rule 110 translation address masquerade
set nat source rule 10 outbound-interface name eth1
set nat source rule 10 source address 192.0.2.0/25
set nat source rule 10 destination address 203.0.113.0/24
set nat source rule 10 protocol tcp_udp
set nat source rule 10 source port 40000-40002,40500
set nat source rule 10 destination port 443,8443
set nat source rule 10 exclude
set nat destination rule 90 inbound-interface name eth1
set nat destination rule 90 disable
set nat destination rule 90 destination address 198.51.100.1
set nat destination rule 90 protocol tcp
set nat destination rule 90 destination port 8443
set nat destination rule 90 translation address 192.0.2.4
set nat destination rule 90 translation port 443
set nat destination rule 210 inbound-interface name eth1
set nat destination rule 210 destination address 198.51.100.1
set nat destination rule 210 protocol tcp
set nat destination rule 210 destination port 8443
set nat destination rule 210 translation address 192.0.2.2
set nat destination rule 210 translation port 2443
"""
LAN, WAN, PUBLIC = base.LAN, base.WAN, base.PUBLIC
REMOTE, CLIENT, PEER = "203.0.113.9", base.CONTROL, base.OUTSIDE
# Original source and port, requested address and port, protocol, source seen by server.
CHECKS = (
    (CLIENT, 39999, REMOTE, 443, "tcp", PUBLIC),
    (CLIENT, 40000, REMOTE, 443, "tcp", CLIENT),
    (CLIENT, 40001, REMOTE, 8443, "udp", CLIENT),
    (CLIENT, 40002, REMOTE, 443, "udp", CLIENT),
    (CLIENT, 40003, REMOTE, 443, "udp", PUBLIC),
    (CLIENT, 40500, REMOTE, 8443, "tcp", CLIENT),
    (CLIENT, 40500, REMOTE, 8444, "tcp", PUBLIC),
    ("192.0.2.128", 40000, REMOTE, 443, "tcp", PUBLIC),
    (CLIENT, 40000, PEER, 443, "tcp", PUBLIC),
    (PEER, 41000, PUBLIC, 8443, "tcp", PEER),
)
FLOWS = []
TRANSPORT = {}
for i, (src, sport, dest, dport, proto, observed) in enumerate(CHECKS, 1):
    name = f"p{i:02}"
    inbound = src == PEER
    FLOWS.append(
        (
            name,
            WAN if inbound else LAN,
            src,
            dest,
            dport,
            LAN if inbound else WAN,
            base.INSIDE if inbound else dest,
            2443 if inbound else dport,
            observed,
        )
    )
    TRANSPORT[name] = (proto, sport)
FAILURES = base.FAILURES | {name + "_exchange" for name in TRANSPORT}


def preflight():
    if (
        os.geteuid() != 0
        or Path(sys.argv[0]).resolve() != Path("/run/rosetta.py")
        or not Path("/opt/vyatta/etc/functions/script-template").is_file()
        or not any(
            row.split()[1:3] == ["/run", "tmpfs"]
            for row in Path("/proc/mounts").read_text().splitlines()
        )
    ):
        raise base.Failed("preflight")
    base.verify_topology(
        json.loads(base.run(["ip", "-j", "link", "show"], "isolation")),
        json.loads(base.run(["ip", "-j", "route", "show", "default"], "isolation")),
        base.run(["ip", "netns", "list"], "isolation"),
    )


def encode_readback(lines):
    expected = {tuple(s.split()): i for i, s in enumerate(CANDIDATE.splitlines())}
    positions = {}
    for line in lines:
        if not line.startswith(("set nat ", "set interfaces ethernet ", "set protocols static ")):
            continue
        words = tuple(shlex.split(line))
        if words not in expected:
            if words[:2] == ("set", "nat") or words[:3] == ("set", "protocols", "static"):
                raise base.Failed("readback")
            continue
        index = expected[words]
        if index in positions:
            raise base.Failed("readback")
        mask = 0
        for pos, (token, word) in enumerate(zip(line.split(), words, strict=True)):
            if token == "'" + word + "'":
                mask |= 1 << pos
            elif token != word:
                raise base.Failed("readback")
        positions[index] = mask
    if len(positions) != len(expected):
        raise base.Failed("readback")
    return ",".join(str(positions[i]) for i in range(len(expected)))


def configure():
    vbash = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]
    init = "unset HISTFILE\nset +o history\nsource /opt/vyatta/etc/functions/script-template\n"
    script = (
        init
        + "configure || exit 20\n"
        + "".join(row + " || exit 21\n" for row in CANDIDATE.splitlines())
    )
    script += "commit || exit 22\nprintf '\\nROSETTA_COMMITTED\\n'\nexit\n"
    if "ROSETTA_COMMITTED" not in base.run(vbash, "commit", script.encode("ascii"), 120):
        raise base.Failed("commit")
    output = base.run(
        vbash, "show", (init + "run show configuration commands\n").encode("ascii"), 50
    )
    return encode_readback(output.splitlines())


SERVER = """import socket,sys
proto,ip,port,expected=sys.argv[1:]
tcp=proto=='tcp'
with socket.socket(type=socket.SOCK_STREAM if tcp else socket.SOCK_DGRAM) as sock:
    sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
    sock.settimeout(15)
    sock.bind((ip,int(port)))
    if tcp: sock.listen(1)
    print('ready',flush=True)
    if tcp:
        conn,peer=sock.accept()
        conn.settimeout(8)
        data=conn.makefile('rb').readline(32)
    else:
        data,peer=sock.recvfrom(32)
        conn=sock
    if peer[0]!=expected or conn.getsockname()!=(ip,int(port)) or data!=b'rosetta-test\\n':
        sys.exit(1)
    if tcp:
        conn.sendall(b'ok\\n')
        conn.close()
    else: conn.sendto(b'ok\\n',peer)
"""

REQUEST = """import socket,sys
proto,src,sport,dest,dport=sys.argv[1:]
tcp=proto=='tcp'
with socket.socket(type=socket.SOCK_STREAM if tcp else socket.SOCK_DGRAM) as sock:
    sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
    sock.settimeout(8)
    sock.bind((src,int(sport)))
    sock.connect((dest,int(dport)))
    sock.sendall(b'rosetta-test\\n')
    reply=sock.makefile('rb').readline(32) if tcp else sock.recv(32)
    if reply!=b'ok\\n' or sock.getpeername()!=(dest,int(dport)): sys.exit(1)
"""


def exchange(flow):
    name, client, src, dest, dport, server, ip, port, expected = flow
    proto, sport = TRANSPORT[name]
    failure = name + "_exchange"

    def command(ns, program, *args):
        return ["ip", "netns", "exec", ns, sys.executable, "-I", "-c", program, proto, *args]

    listener = subprocess.Popen(
        command(server, SERVER, ip, str(port), expected),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    try:
        if (
            not select.select([listener.stdout], [], [], 12)[0]
            or listener.stdout.readline(32) != b"ready\n"
        ):
            raise base.Failed(failure)
        base.run(command(client, REQUEST, src, str(sport), dest, str(dport)), failure, timeout=14)
        if listener.wait(timeout=8) != 0:
            raise base.Failed(failure)
    finally:
        if listener.poll() is None:
            listener.kill()
        listener.wait(timeout=3)


def main():
    print("\nROSETTA_STARTED", flush=True)
    created = []
    failure = None
    try:
        preflight()
        print("\nROSETTA_NAT_READBACK " + configure(), flush=True)
        base.endpoint(LAN, "eth2", [base.INSIDE, CLIENT, "192.0.2.128"], "192.0.2.1", created)
        base.endpoint(WAN, "eth3", [PEER], PUBLIC, created)
        base.run(["ip", "-n", WAN, "address", "add", REMOTE + "/32", "dev", "eth3"], "topology")
        for flow in FLOWS:
            exchange(flow)
            print("\nROSETTA_NAT_FLOW " + flow[0], flush=True)
    except base.Failed as exc:
        failure = str(exc) if str(exc) in FAILURES else "internal"
    except Exception:
        failure = "internal"
    finally:
        for ns in reversed(created):
            try:
                base.run(["ip", "netns", "del", ns], "cleanup")
            except base.Failed:
                failure = "cleanup"
    print("\nROSETTA_NAT_RESULT " + ("fail " + failure if failure else "pass"), flush=True)
    return int(bool(failure))


if __name__ == "__main__":
    sys.exit(main())
