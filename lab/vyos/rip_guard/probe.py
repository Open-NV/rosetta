"""A fixed VyOS RIPv2 passive port control and guard trial on three private hubs."""

from __future__ import annotations

import shlex
import socket
import sys
import time
from contextlib import ExitStack, contextmanager

if __package__:
    from lab.vyos.rip import probe as base
    from lab.vyos.rip import rip_peer
else:
    import base_probe as base
    import rip_peer

FAILURES = base.FAILURES
GUARDS = """set policy prefix-list RIP-LOCAL-BLOCK rule 5 action 'deny'
set policy prefix-list RIP-LOCAL-BLOCK rule 5 prefix '0.0.0.0/0'
set policy prefix-list RIP-LOCAL-BLOCK rule 5 le '32'
set protocols rip distribute-list interface eth2 prefix-list in 'RIP-LOCAL-BLOCK'
set protocols rip distribute-list interface eth3 prefix-list in 'RIP-LOCAL-BLOCK'
"""
CANDIDATE = base.CANDIDATE + GUARDS
EXPECTED = [tuple(shlex.split(line)) for line in CANDIDATE.splitlines()]
# Fixed namespaces live on the opposite ends of eth2 and eth3 respectively.
LANS = {
    "eth4": ("eth2", "198.51.100.2", "198.18.10.0/24"),
    "eth5": ("eth3", "198.19.0.2", "198.18.11.0/24"),
}


def require(condition, reason="peer_setup"):
    if not condition:
        raise base.Failed(reason)


def verify_ports(links):
    require(isinstance(links, list), "interfaces")
    observed = [
        (row["ifname"], str(row.get("address")).lower())
        for row in links
        if isinstance(row, dict) and str(row.get("ifname", "")).startswith("eth")
    ]
    expected = [(f"eth{i}", f"52:54:00:12:34:{56 + i}") for i in range(6)]
    require(sorted(observed) == expected, "interfaces")


def send(port, metric):
    require(port in LANS and metric in ("1", "16"))
    _, address, prefix = LANS[port]
    require(base.run(["ip", "netns", "identify"], "namespace").strip() == "rosetta-" + port)
    links = base._json(["ip", "-j", "link", "show"], "interfaces")
    require({row["ifname"] for row in links} == {"lo", port}, "interfaces")
    addresses = base._json(["ip", "-j", "-4", "address", "show"], "interfaces")
    require(
        [
            (row["ifname"], record["local"], record["prefixlen"])
            for row in addresses
            for record in row["addr_info"]
        ]
        == [(port, address, 24)],
        "address_mismatch",
    )
    require(base._json(["ip", "-j", "route", "show", "default"], "default_route") == [])
    payload = rip_peer.rip_packet(2, [(prefix, int(metric))])
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, port.encode("ascii") + b"\0")
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(address))
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
        sock.bind((address, rip_peer.RIP_PORT))
        count = sock.sendto(payload, (rip_peer.RIP_GROUP, rip_peer.RIP_PORT))
        require(count == len(payload), "send_failed")


@contextmanager
def local_peer(port):
    _, address, _ = LANS[port]
    ns = "rosetta-" + port
    base.run(["ip", "netns", "add", ns], "namespace")
    try:
        base.run(["ip", "link", "set", "dev", port, "netns", ns], "namespace")
        base.run(["ip", "-n", ns, "address", "add", address + "/24", "dev", port], "peer_setup")
        base.run(["ip", "-n", ns, "link", "set", "dev", port, "up"], "peer_setup")
        yield
    finally:
        base.run(["ip", "netns", "del", ns], "cleanup")


def announce(metric):
    for port in LANS:
        base.run(
            [
                "ip",
                "netns",
                "exec",
                "rosetta-" + port,
                sys.executable,
                "-I",
                "/run/rosetta.py",
                "send",
                port,
                str(metric),
            ],
            "send_failed",
        )


def selected():
    present = set()
    for port, (link, sender, prefix) in LANS.items():
        rows = base.routes(prefix)
        if rows:
            require(
                len(rows) == 1 and rows[0].get("dev") == link and rows[0].get("gateway") == sender,
                "wrong_next_hop",
            )
            present.add(port)
    return present


def positive_control():
    require(not selected(), "preflight")
    for metric, desired, reason in (
        (1, set(LANS), "import_timeout"),
        (16, set(), "withdrawal_timeout"),
    ):
        for _ in range(6):
            announce(metric)
            time.sleep(1)
            if selected() == desired:
                break
        else:
            raise base.Failed(reason)
    require(not selected(), "withdrawal")


def check_guards():
    for _ in range(4):
        announce(1)
        for _ in range(3):
            time.sleep(0.5)
            require(not selected(), "denied_route")
    announce(16)
    require(not selected(), "denied_route")


def probe():
    base.verify_ports = verify_ports
    initial = base.preflight()
    # First prove that these senders can install and withdraw both test routes.
    base.configure_and_readback(initial)
    base.connected()
    with ExitStack() as stack:
        for port in LANS:
            stack.enter_context(local_peer(port))
        positive_control()
        # Commit just the delta. Check the entire resulting configuration
        # against the original boot baseline before testing the same senders.
        base.CANDIDATE, base.EXPECTED = GUARDS, EXPECTED
        masks = base.configure_and_readback(initial)
        print("ROSETTA_RIP_READBACK " + masks, flush=True)
        base.connected()
        check_guards()
    require(not base.run(["ip", "netns", "list"], "cleanup").strip(), "cleanup")
    require(not base.learned(), "preflight")
    base.run(["ip", "netns", "add", base.NAMESPACE], "namespace")
    try:
        base.run_peer()
        base.connected()
        require(not selected(), "denied_route")
    finally:
        base.run(["ip", "netns", "del", base.NAMESPACE], "cleanup")
        require(not base.run(["ip", "netns", "list"], "cleanup").strip(), "cleanup")


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "send":
        try:
            send(sys.argv[2], sys.argv[3])
            return 0
        except (base.Failed, OSError, ValueError, TypeError, KeyError):
            return 1
    if sys.argv[1:] not in ([], ["peer"]):
        return 2
    base.probe = probe
    return base.main()


if __name__ == "__main__":
    raise SystemExit(main())
