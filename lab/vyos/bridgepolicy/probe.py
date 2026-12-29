"""Bounded forwarding and bridge-firewall probe in one disposable VyOS guest."""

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

LAN_A = "rosetta-br-a"
LAN_B = "rosetta-br-b"
MAC_A = "02:00:00:70:02:02"
MAC_B = "02:00:00:70:03:03"
IP_A = "192.0.2.2"
IP_B = "192.0.2.3"

CANDIDATE = """set interfaces bridge br70 member interface eth0
set interfaces bridge br70 member interface eth1
set firewall bridge forward filter default-action accept
set firewall bridge forward filter rule 10 action accept
set firewall bridge forward filter rule 10 source mac-address 02:00:00:70:02:02
set firewall bridge forward filter rule 10 inbound-interface name eth0
set firewall bridge forward filter rule 10 protocol udp
set firewall bridge forward filter rule 10 source port 41000
set firewall bridge forward filter rule 10 destination port 42000
set firewall bridge forward filter rule 20 action drop
set firewall bridge forward filter rule 20 source mac-address 02:00:00:70:02:02
set firewall bridge forward filter rule 20 inbound-interface name eth0
set firewall bridge forward filter rule 20 protocol udp
set firewall bridge forward filter rule 20 source port 41001
set firewall bridge forward filter rule 20 destination port 42001
set firewall bridge forward filter rule 30 action accept
set firewall bridge forward filter rule 30 source mac-address 02:00:00:70:03:03
set firewall bridge forward filter rule 30 inbound-interface name eth1
set firewall bridge forward filter rule 30 protocol udp
set firewall bridge forward filter rule 30 source port 43000
set firewall bridge forward filter rule 30 destination port 44000
set firewall bridge forward filter rule 40 action drop
set firewall bridge forward filter rule 40 source mac-address 02:00:00:70:03:03
set firewall bridge forward filter rule 40 inbound-interface name eth1
set firewall bridge forward filter rule 40 protocol udp
set firewall bridge forward filter rule 40 source port 43001
set firewall bridge forward filter rule 40 destination port 44001
"""

CASES = ("control_before", "allow", "drop", "control_after")
DIRECTIONS = ("a", "b")
RULES = (10, 20, 30, 40)
FAILURES = {
    "preflight",
    "isolation",
    "configure",
    "commit",
    "show",
    "readback",
    "topology",
    "peer",
    "arp",
    "listen",
    "sender",
    "receiver",
    "counters",
    "cleanup",
    "internal",
}
Failed = fixed.Failed
run = fixed.run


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
    namespaces = run(["ip", "netns", "list"], "isolation")
    check_namespaces(namespaces)
    fixed.verify_topology(
        json.loads(run(["ip", "-j", "link", "show"], "isolation")),
        json.loads(run(["ip", "-4", "-j", "route", "show", "default"], "isolation"))
        + json.loads(run(["ip", "-6", "-j", "route", "show", "default"], "isolation")),
        namespaces,
    )


def check_namespaces(namespaces):
    if any(line.split()[:1] in ([LAN_A], [LAN_B]) for line in namespaces.splitlines()):
        raise Failed("isolation")


def encode_readback(lines):
    """Encode quote locations for every exact candidate command."""
    expected = {tuple(line.split()): i for i, line in enumerate(CANDIDATE.splitlines())}
    seen = {}
    for line in lines:
        try:
            words = tuple(shlex.split(line))
        except ValueError:
            raise Failed("readback") from None
        if words not in expected:
            if words[:3] in {
                ("set", "interfaces", "bridge"),
                ("set", "firewall", "bridge"),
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
    return ",".join(str(seen[index]) for index in range(len(expected)))


def configure():
    launch = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]
    init = ["unset HISTFILE", "set +o history", "source /opt/vyatta/etc/functions/script-template"]
    script = [
        *init,
        "configure || exit 20",
        *(line + " || exit 21" for line in CANDIDATE.splitlines()),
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
    output = run(
        launch,
        "show",
        ("\n".join(init + ["run show configuration commands"]) + "\n").encode("ascii"),
        40,
    )
    return encode_readback(output.splitlines())


def endpoint(ns, dev, ip, mac, created):
    run(["ip", "netns", "add", ns], "topology")
    created.append(ns)
    run(["ip", "link", "set", dev, "netns", ns], "topology")
    run(["ip", "-n", ns, "link", "set", dev, "down"], "topology")
    run(["ip", "-n", ns, "link", "set", dev, "address", mac], "topology")
    # Disable IPv6 before link-up so DAD and link-local packets cannot refresh
    # the test FDB or add unrelated bridge traffic.
    run(
        ["ip", "netns", "exec", ns, "sysctl", "-q", "-w", "net.ipv6.conf.all.disable_ipv6=1"],
        "topology",
    )
    run(
        ["ip", "netns", "exec", ns, "sysctl", "-q", "-w", "net.ipv6.conf.default.disable_ipv6=1"],
        "topology",
    )
    run(["ip", "-n", ns, "link", "set", "lo", "up"], "topology")
    run(["ip", "-n", ns, "link", "set", dev, "up"], "topology")
    run(["ip", "-n", ns, "-4", "address", "add", ip + "/24", "dev", dev], "topology")
    info = json.loads(run(["ip", "-n", ns, "-j", "link", "show", dev], "peer"))
    if (
        not isinstance(info, list)
        or len(info) != 1
        or info[0].get("ifname") != dev
        or str(info[0].get("address", "")).lower() != mac
    ):
        raise Failed("peer")


def verify_topology():
    links = json.loads(run(["ip", "-j", "link", "show"], "topology"))
    bridge = [row for row in links if isinstance(row, dict) and row.get("ifname") == "br70"]
    if len(bridge) != 1:
        raise Failed("topology")
    members = json.loads(run(["ip", "-j", "link", "show", "master", "br70"], "topology"))
    if not isinstance(members, list) or {
        row.get("ifname") for row in members if isinstance(row, dict)
    } != {
        "eth0",
        "eth1",
    }:
        raise Failed("topology")
    for ns, dev, mac in ((LAN_A, "eth2", MAC_A), (LAN_B, "eth3", MAC_B)):
        rows = json.loads(run(["ip", "-n", ns, "-j", "link", "show", dev], "topology"))
        if (
            not isinstance(rows, list)
            or len(rows) != 1
            or rows[0].get("ifname") != dev
            or str(rows[0].get("address", "")).lower() != mac
            or "UP" not in rows[0].get("flags", [])
        ):
            raise Failed("topology")


def arp_check(ns, address):
    output = run(
        ["ip", "netns", "exec", ns, "ping", "-n", "-c", "1", "-W", "2", address], "arp", timeout=5
    )
    if not re.search(r"(?m)^1 packets transmitted, 1 (?:packets )?received,", output):
        raise Failed("arp")


SERVER = r"""import select,socket,sys,time
target,expected_source=sys.argv[1:3]
specs=[('control_before',int(sys.argv[3]),int(sys.argv[4])),('allow',int(sys.argv[5]),int(sys.argv[6])),('drop',int(sys.argv[7]),int(sys.argv[8])),('control_after',int(sys.argv[9]),int(sys.argv[10]))]
expected={name:(sport,dport) for name,sport,dport in specs}
sockets={}
for port in sorted({dport for _,_,dport in specs}):
    sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    sock.bind((target,port))
    sockets[sock]=port
print('ready',flush=True)
if sys.stdin.readline()!='done\n': sys.exit(3)
seen=set()
deadline=time.monotonic()+1.25
while True:
    left=deadline-time.monotonic()
    if left<=0: break
    ready,_,_=select.select(list(sockets),[],[],left)
    if not ready: break
    for sock in ready:
        body,peer=sock.recvfrom(128)
        try: name=body.decode('ascii')
        except UnicodeError: sys.exit(4)
        if name not in expected or peer[0]!=expected_source or peer[1]!=expected[name][0] or sock.getsockname()[1]!=expected[name][1] or name in seen: sys.exit(5)
        seen.add(name)
print(''.join('1' if name in seen else '0' for name,_,_ in specs))
"""


CLIENT = r"""import socket,sys,time
local,remote,case=sys.argv[1:]
flows={'control_before':(41002,42002),'allow':(41000,42000),'drop':(41001,42001),'control_after':(41002,42002)} if case=='a' else {'control_before':(43002,44002),'allow':(43000,44000),'drop':(43001,44001),'control_after':(43002,44002)}
for name,(sport,dport) in flows.items():
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
        sock.bind((local,sport))
        body=name.encode('ascii')
        if sock.sendto(body,(remote,dport))!=len(body): sys.exit(2)
    time.sleep(0.12)
"""


def exchange(direction):
    local, remote, sender_ns, receiver_ns = (
        (IP_A, IP_B, LAN_A, LAN_B) if direction == "a" else (IP_B, IP_A, LAN_B, LAN_A)
    )
    (
        source_control,
        destination_control,
        source_allow,
        destination_allow,
        source_drop,
        destination_drop,
    ) = (
        (43002, 44002, 43000, 44000, 43001, 44001)
        if direction == "b"
        else (41002, 42002, 41000, 42000, 41001, 42001)
    )
    server_args = [
        remote,
        local,
        *map(
            str,
            (
                source_control,
                destination_control,
                source_allow,
                destination_allow,
                source_drop,
                destination_drop,
                source_control,
                destination_control,
            ),
        ),
    ]

    def ns_cmd(ns, program, args):
        return ["ip", "netns", "exec", ns, sys.executable, "-I", "-c", program, *args]

    process = subprocess.Popen(
        ns_cmd(receiver_ns, SERVER, server_args),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    try:
        if (
            not select.select([process.stdout], [], [], 10)[0]
            or process.stdout.readline() != b"ready\n"
        ):
            raise Failed("listen")
        run(ns_cmd(sender_ns, CLIENT, [local, remote, direction]), "sender", timeout=10)
        result, _ = process.communicate(b"done\n", timeout=5)
        if process.returncode or not re.fullmatch(rb"[01]{4}\n", result):
            raise Failed("receiver")
        return tuple(int(bit) for bit in result.decode("ascii").strip())
    finally:
        if process.poll() is None:
            process.kill()
        process.wait(timeout=5)
        process.stdout.close()
        process.stdin.close()


def counter_values(data):
    """Extract four bounded rule counters from the expected nft bridge chain."""
    if not isinstance(data, dict) or not isinstance(data.get("nftables"), list):
        raise Failed("counters")
    found = {}
    for item in data["nftables"]:
        if not isinstance(item, dict) or "rule" not in item:
            continue
        rule = item["rule"]
        if not isinstance(rule, dict) or (
            rule.get("family"),
            rule.get("table"),
            rule.get("chain"),
        ) != (
            "bridge",
            "vyos_filter",
            "VYOS_FORWARD_filter",
        ):
            raise Failed("counters")
        comment = rule.get("comment")
        if not isinstance(comment, str):
            raise Failed("counters")
        match = re.fullmatch(r"(?:bri-)?FWD-filter-(10|20|30|40)", comment)
        if match is None:
            if comment in {
                "FWD-filter default-action accept",
                "bri-FWD-filter default-action accept",
            }:
                continue
            raise Failed("counters")
        number = int(match[1])
        packets = [
            expr["counter"].get("packets")
            for expr in rule.get("expr", [])
            if isinstance(expr, dict) and "counter" in expr
        ]
        if (
            number in found
            or len(packets) != 1
            or type(packets[0]) is not int
            or not 0 <= packets[0] <= 100000
        ):
            raise Failed("counters")
        found[number] = packets[0]
    if set(found) != set(RULES):
        raise Failed("counters")
    return tuple(found[number] for number in RULES)


def counters():
    result = json.loads(
        run(
            ["nft", "-j", "list", "chain", "bridge", "vyos_filter", "VYOS_FORWARD_filter"],
            "counters",
        )
    )
    return counter_values(result)


def main():
    print("\nROSETTA_STARTED", flush=True)
    created = []
    failure = None
    try:
        preflight()
        print("\nROSETTA_BRIDGE preflight", flush=True)
        mask = configure()
        print("\nROSETTA_BRIDGE set_ok", flush=True)
        print("\nROSETTA_BRIDGE committed", flush=True)
        print("\nROSETTA_BRIDGE readback " + mask, flush=True)
        endpoint(LAN_A, "eth2", IP_A, MAC_A, created)
        endpoint(LAN_B, "eth3", IP_B, MAC_B, created)
        verify_topology()
        time.sleep(2)
        arp_check(LAN_A, IP_B)
        arp_check(LAN_B, IP_A)
        print("\nROSETTA_BRIDGE topology", flush=True)
        print("\nROSETTA_BRIDGE arp 1 1", flush=True)
        for direction in DIRECTIONS:
            observations = exchange(direction)
            for case, received in zip(CASES, observations, strict=True):
                print(f"\nROSETTA_BRIDGE flow {direction} {case} {received}", flush=True)
            try:
                value = counters()
                print(
                    "\nROSETTA_BRIDGE counters " + direction + " " + " ".join(map(str, value)),
                    flush=True,
                )
            except Exception:
                print("\nROSETTA_BRIDGE counters " + direction + " unavailable", flush=True)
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
    if failure:
        print("\nROSETTA_BRIDGE fail " + failure, flush=True)
        return 1
    print("\nROSETTA_BRIDGE cleanup", flush=True)
    print("\nROSETTA_BRIDGE complete", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
