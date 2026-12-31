"""Measure synthetic UDP delivery across five private veth pairs in a disposable cEOS lab."""

import json
import os
import select
import socket
import struct
import subprocess
import sys
import time
from contextlib import ExitStack
from ipaddress import ip_address
from pathlib import Path

# Both ingress links deliberately use the same addresses and transport ports.
HOST = {4: "192.0.2.106", 6: "2001:db8:4::2"}
GATEWAY = "192.0.2.105"
PEERS = {
    4: ("192.0.2.102", "198.51.100.2", "198.51.100.10"),
    6: ("2001:db8:1::2", "2001:db8:2::2", "2001:db8:3::2"),
}
INGRESS = {4: ("default", (1, 2)), 5: ("VrfRED", (3,))}
ETHER = {4: b"\x08\x00", 6: b"\x86\xdd"}
MARKER = b"OpenNV-Rosetta-VRF"
COUNT = 16
ARP = bytes.fromhex("0806000108000604")
PORTS = ("labdata0", "labaccess2", "labaccess3", "labaccess4", "labaccess5")


def checksum(data):
    if len(data) % 2:
        data += b"\0"
    total = sum(struct.unpack("!%dH" % (len(data) // 2), data))
    while total >> 16:
        total = (total & 65535) + (total >> 16)
    return total ^ 65535


def datagram(stage, ingress, version, control, index, ttl):
    """Use the same five-tuple for paired flows. Only the payload identifies the source link."""
    src = ip_address(HOST[version]).packed
    if control:
        dest = ip_address(PEERS[version][control - 1])
    else:
        dest = ip_address("203.0.113.32" if version == 4 else "2001:db8:99::20") + index
    dst = dest.packed
    payload = MARKER + bytes([stage, ingress, version, control, index])
    length = 8 + len(payload)
    udp = struct.pack("!HHHH", 41000 + index, 42000, length, 0) + payload
    pseudo = (
        src
        + dst
        + (struct.pack("!HH", 17, length) if version == 4 else struct.pack("!II", length, 17))
    )
    udp = udp[:6] + struct.pack("!H", checksum(pseudo + udp) or 65535) + payload
    if version == 4:
        header = struct.pack(
            "!BBHHHBBH4s4s", 69, 0, 20 + length, index, 0x4000, ttl, 17, 0, src, dst
        )
        header = header[:10] + struct.pack("!H", checksum(header)) + header[12:]
    else:
        header = struct.pack("!IHBB16s16s", 6 << 28, length, 17, ttl, src, dst)
    return ETHER[version] + header + udp


def arp_request(mac):
    return (
        b"\xff" * 6
        + mac
        + ARP
        + b"\0\1"
        + mac
        + socket.inet_aton(HOST[4])
        + bytes(6)
        + socket.inet_aton(GATEWAY)
    ).ljust(60, b"\0")


def gateway(frame, mac):
    if len(frame) < 42:
        return None
    source = frame[6:12]
    if source == bytes(6) or source[0] & 1:
        return None
    if frame[:42] == (
        mac
        + source
        + ARP
        + b"\0\2"
        + source
        + socket.inet_aton(GATEWAY)
        + mac
        + socket.inet_aton(HOST[4])
    ):
        return source
    return None


def buckets():
    # Each vector gives observed deliveries on Ethernet1 through Ethernet5, in order.
    return {"sent": 0, "received": [0] * 5, "controls": [0] * 5}


class Capture:
    def __init__(self, stage, macs):
        self.stage = stage
        self.macs = macs
        self.pending = {}
        self.seen = set()
        self.result = {
            "stage": stage,
            "streams": {name: {f"ipv{v}": buckets() for v in HOST} for name, _ in INGRESS.values()},
            "errors": {
                "unexpected": 0,
                "duplicates": 0,
                "wrong_mac": 0,
                "wrong_control": 0,
                "drops": 0,
            },
        }

    def prepare(self, ingress, version, control, index):
        data = (self.stage, ingress, version, control, index)
        expected = datagram(*data, 63)
        if expected in self.pending:
            raise ValueError("duplicate synthetic probe")
        bucket = self.result["streams"][INGRESS[ingress][0]][f"ipv{version}"]
        if not control:
            bucket["sent"] += 1
        self.pending[expected] = (bucket, control)
        return datagram(*data, 64)

    def receive(self, port, frame):
        # ICMP errors may quote an entire probe. Only the original UDP packet counts.
        if (
            MARKER not in frame
            or (frame[12:14] == ETHER[4] and frame[23:24] == b"\x01")
            or (frame[12:14] == ETHER[6] and frame[20:21] == b"\x3a")
        ):
            return
        packet = frame[12:]
        errors = self.result["errors"]
        if packet not in self.pending:
            errors["unexpected"] += 1
            return
        if packet in self.seen:
            errors["duplicates"] += 1
            return
        self.seen.add(packet)
        if frame[:6] != self.macs[port]:
            errors["wrong_mac"] += 1
        bucket, control = self.pending[packet]
        if control and port != control:
            errors["wrong_control"] += 1
        bucket["controls" if control else "received"][port - 1] += 1


def passed(result, stage, active):
    """Reject incomplete observations, unexpected forwards and missing control packets."""
    if result.get("stage") != stage or type(result.get("stage")) is not int:
        raise ValueError("unexpected stage")
    if (
        set(result) == {"stage", "gateways"}
        and type(result["gateways"]) is list
        and (len(result["gateways"]) == 2 and all(type(v) is bool for v in result["gateways"]))
    ):
        return False
    if set(result) != {"stage", "streams", "errors"} or set(result["streams"]) != {
        "default",
        "VrfRED",
    }:
        raise ValueError("unexpected measurement")
    errors = result["errors"]
    if set(errors) != {"unexpected", "duplicates", "wrong_mac", "wrong_control", "drops"}:
        raise ValueError("unexpected error counters")

    def count(n):
        if type(n) is not int or not 0 <= n <= 100000:
            raise ValueError("invalid packet count")
        return n

    ok = sum(count(n) for n in errors.values()) == 0
    for name, hops in INGRESS.values():
        families = result["streams"][name]
        if set(families) != {"ipv4", "ipv6"}:
            raise ValueError("missing address family")
        usable = set(active).intersection(hops)
        for row in families.values():
            if set(row) != {"sent", "received", "controls"}:
                raise ValueError("unexpected traffic counters")
            for key in ("received", "controls"):
                if type(row[key]) is not list or len(row[key]) != 5:
                    raise ValueError("missing endpoint")
                for n in row[key]:
                    count(n)
            ok &= count(row["sent"]) == COUNT
            ok &= row["controls"] == [2 if i in hops else 0 for i in range(1, 6)]
            ok &= sum(row["received"]) == (COUNT if usable else 0)
            ok &= all(i in usable or n == 0 for i, n in enumerate(row["received"], 1))
    return ok


def check_links(names, active):
    """Linux may supply dormant tunnel devices when creating a network namespace."""
    required = {"lo", *PORTS}
    dormant = {
        "tunl0",
        "gre0",
        "gretap0",
        "erspan0",
        "ip_vti0",
        "ip6_vti0",
        "sit0",
        "ip6tnl0",
        "ip6gre0",
    }
    if active != required or not required <= names or (names - required) - dormant:
        raise ValueError("unexpected link in the isolated peer namespace")


def open_links(stack):
    if not Path("/.dockerenv").is_file() or os.environ.get("ROSETTA_EOS_STATIC_TRAFFIC") != "1":
        raise ValueError("expected isolated static routing lab")
    links, macs = {}, {}
    # The host-side driver verifies both veth indices before separating the
    # peer ends. Query the live network namespace, independent of the sysfs mount.
    links_up = subprocess.check_output(["ip", "-o", "link", "show", "up"], text=True, timeout=3)
    active = {line.split(":", 2)[1].strip().partition("@")[0] for line in links_up.splitlines()}
    check_links({name for _, name in socket.if_nameindex()}, active)
    for i, name in enumerate(PORTS, 1):
        link = stack.enter_context(socket.socket(socket.AF_PACKET, socket.SOCK_RAW, 0))
        link.setsockopt(263, 23, 1)  # PACKET_IGNORE_OUTGOING
        link.bind((name, 3))  # ETH_P_ALL
        macs[i] = link.getsockname()[4]
        if len(macs[i]) != 6:
            raise ValueError("missing peer address")
        links[i] = link
    if len(set(macs.values())) != len(PORTS):
        raise ValueError("duplicate endpoint address")
    return links, macs


def measure(stack, stage):
    if stage not in range(7):
        raise ValueError("unexpected stage")
    links, macs = open_links(stack)
    ports = {link: i for i, link in links.items()}
    routers = {}
    capture = Capture(stage, macs)

    def send(i, frame):
        if links[i].send(frame) != len(frame):
            raise ValueError("partial local send")

    def listen(duration):
        end = time.monotonic() + duration
        while time.monotonic() < end:
            for link in select.select(list(ports), (), (), max(0, end - time.monotonic()))[0]:
                i, frame = ports[link], link.recv(2048)
                if i in INGRESS:
                    address = gateway(frame, macs[i])
                    if address:
                        if routers.setdefault(i, address) != address:
                            raise ValueError("gateway changed")
                        continue
                capture.receive(i, frame)

    for _ in range(10):
        for i in INGRESS:
            send(i, arp_request(macs[i]))
        listen(0.25)
        if routers.keys() == INGRESS.keys():
            break
    if routers.keys() != INGRESS.keys():
        return {"stage": stage, "gateways": [i in routers for i in INGRESS]}

    def emit(control, index):
        for i, (_, hops) in INGRESS.items():
            for version in HOST:
                for hop in hops if control else (0,):
                    send(i, routers[i] + macs[i] + capture.prepare(i, version, hop, index))

    # Bracket each group with direct next-hop probes, even when both tables are empty.
    emit(True, 0)
    listen(1.5)
    for index in range(COUNT):
        emit(False, index)
        listen(0.025)
    emit(True, 1)
    listen(1.2)
    for sock in ports:
        _, drops = struct.unpack("II", sock.getsockopt(263, 6, 8))  # PACKET_STATISTICS
        capture.result["errors"]["drops"] += drops
    return capture.result


if __name__ == "__main__":
    with ExitStack() as stack:
        print(json.dumps(measure(stack, int(sys.argv[1]))))
