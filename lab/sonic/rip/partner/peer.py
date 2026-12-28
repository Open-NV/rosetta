"""One RIPv2 and RIPng peer on an unconnected, in-container veth pair."""

import ipaddress
import json
import os
import select
import socket
import struct
import subprocess
import sys
import time

INBOUND = ("192.0.2.0/24", "198.18.0.0/24", "2001:db8:1::/64", "2001:db8:11::/64")
OUTBOUND = ("198.51.100.0/24", "198.19.0.0/24", "2001:db8:2::/64", "2001:db8:22::/64")
V4 = "224.0.0.9"
V6 = "ff02::9"


def require(value):
    if not value:
        raise ValueError("invalid fixed peer input")


def ip(*args):
    return subprocess.run(
        ["ip", *args], check=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=3
    ).stdout


def offer(v6, metric):
    require(type(metric) is int and metric in (1, 16))
    data = struct.pack("!BBH", 2, 1 if v6 else 2, 0)
    for prefix in INBOUND[2:] if v6 else INBOUND[:2]:
        net = ipaddress.ip_network(prefix)
        if v6:
            data += struct.pack("!16sHBB", net.network_address.packed, 0, net.prefixlen, metric)
        else:
            data += struct.pack(
                "!HH4s4s4sI", 2, 0, net.network_address.packed, net.netmask.packed, bytes(4), metric
            )
    return data


def inspect_update(v6, data):
    require(24 <= len(data) <= 1504 and (len(data) - 4) % 20 == 0)
    command, version, unused = struct.unpack("!BBH", data[:4])
    require(command in (1, 2) and version == (1 if v6 else 2) and unused == 0)
    if command == 1:
        require(data[4:] == bytes(19) + bytes([16]))
        return 0
    mask = 0
    for i in range(4, len(data), 20):
        if v6:
            addr, tag, prefixlen, metric = struct.unpack("!16sHBB", data[i : i + 20])
            if metric == 255:
                require(
                    tag == prefixlen == 0
                    and (ipaddress.ip_address(addr).is_link_local or addr == bytes(16))
                )
                continue
            net = ipaddress.IPv6Network((addr, prefixlen))
        else:
            family, tag, addr, bits, hop, metric = struct.unpack("!HH4s4s4sI", data[i : i + 20])
            require(family == 2 and hop in (bytes(4), socket.inet_aton("203.0.113.1")))
            net = ipaddress.IPv4Network((addr, str(ipaddress.IPv4Address(bits))))
        require(1 <= metric <= 16)
        if metric != 16:
            require(str(net) in OUTBOUND and tag == 0)
            mask |= 1 << OUTBOUND.index(str(net))
    return mask


def socket_for(v6, index):
    s = socket.socket(socket.AF_INET6 if v6 else socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, b"peer0\x00")
    if v6:
        s.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
        s.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_MULTICAST_IF, index)
        s.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_MULTICAST_HOPS, 255)
        s.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_MULTICAST_LOOP, 0)
        s.setsockopt(
            socket.IPPROTO_IPV6,
            socket.IPV6_JOIN_GROUP,
            socket.inet_pton(socket.AF_INET6, V6) + struct.pack("=I", index),
        )
        s.bind(("::", 521))
    else:
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton("203.0.113.2"))
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_LOOP, 0)
        s.setsockopt(
            socket.IPPROTO_IP,
            socket.IP_ADD_MEMBERSHIP,
            socket.inet_aton(V4) + socket.inet_aton("203.0.113.2"),
        )
        s.bind(("", 520))
    return s


def main():
    require(os.geteuid() == 0 and os.readlink("/proc/self/ns/net") != os.readlink("/proc/1/ns/net"))
    require(input() == "initialize")
    require(
        {i["ifname"] for i in json.loads(ip("-j", "link", "show")) if "UP" in i["flags"]} == set()
    )
    for af in ("-4", "-6"):
        require(not json.loads(ip(af, "-j", "route", "show", "default")))
    ip("link", "set", "peer0", "addrgenmode", "none")
    ip("link", "set", "peer0", "up")
    ip("addr", "add", "203.0.113.2/30", "dev", "peer0")
    ip("-6", "addr", "add", "fe80::2/64", "dev", "peer0", "nodad")
    idx = socket.if_nametoindex("peer0")
    with socket_for(False, idx) as four, socket_for(True, idx) as six:
        print("ready", flush=True)
        for action, metric, seconds in [("announce", 1, 11), ("withdraw", 16, 4)]:
            require(input() == action)
            deadline = time.monotonic() + seconds
            send = 0
            exports = 0
            while time.monotonic() < deadline:
                if time.monotonic() >= send:
                    four.sendto(offer(False, metric), (V4, 520))
                    six.sendto(offer(True, metric), (V6, 521, 0, idx))
                    send = time.monotonic() + 1.5
                for s in select.select([four, six], [], [], 0.3)[0]:
                    data, source = s.recvfrom(1600)
                    require(source[:2] == (("fe80::1", 521) if s is six else ("203.0.113.1", 520)))
                    exports |= inspect_update(s is six, data)
            print(action, exports, flush=True)
        require(input() == "stop")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        sys.exit(1)
