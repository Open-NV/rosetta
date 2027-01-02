"""Measure route reflection only during complete unsolicited partner updates."""

import ipaddress
import json
import os
import select
import socket
import struct
import time

if __package__:
    from lab.sonic.rip.partner import peer as link
else:
    import link

require = link.require


def inspect(v6, data):
    """Return the learned route metric, or 0 when absent. Ignore partial updates."""
    require(24 <= len(data) <= 1504 and (len(data) - 4) % 20 == 0)
    command, version, reserved = struct.unpack("!BBH", data[:4])
    require(command in {1, 2} and version == (1 if v6 else 2) and reserved == 0)
    if command == 1:
        require(data[4:] == bytes(19) + bytes([16]))
        return None
    start = 2 if v6 else 0
    incoming = link.INBOUND[start]
    controls = link.OUTBOUND[start : start + 2]
    transit = "2001:db8:3::/64" if v6 else "203.0.113.0/30"
    entries = {}
    for pos in range(4, len(data), 20):
        block = data[pos : pos + 20]
        if v6:
            address, tag, bits, metric = struct.unpack("!16sHBB", block)
            if metric == 255:
                require(
                    not tag
                    and not bits
                    and (not any(address) or ipaddress.IPv6Address(address).is_link_local)
                )
                continue
            network = ipaddress.IPv6Network((address, bits))
        else:
            afi, tag, address, mask, hop, metric = struct.unpack("!HH4s4s4sI", block)
            network = ipaddress.IPv4Network((address, str(ipaddress.IPv4Address(mask))))
            # FRR can preserve the partner next hop when reflecting the learned route.
            require(
                afi == 2
                and (
                    hop in (bytes(4), socket.inet_aton("203.0.113.1"))
                    or (str(network) == incoming and hop == socket.inet_aton("203.0.113.2"))
                )
            )
        key = str(network)
        require(key in {incoming, *controls, transit} and key not in entries)
        require(not tag and 1 <= metric <= 16)
        entries[key] = metric
    if not all(0 < entries.get(prefix, 0) < 16 for prefix in controls):
        return None
    return entries.get(incoming, 0)


def measure(four, six, idx, action):
    metrics = {"ipv4": [], "ipv6": []}
    started = time.monotonic()
    deadline = started + (5 if action in {"learn", "withdraw"} else 16)
    send = 0
    while time.monotonic() < deadline:
        if time.monotonic() >= send:
            metric = 16 if action == "withdraw" else 1
            four.sendto(link.offer(False, metric), (link.V4, 520))
            six.sendto(link.offer(True, metric), (link.V6, 521, 0, idx))
            send = time.monotonic() + 1.2
        for sock in select.select([four, six], [], [], 0.2)[0]:
            packet, source = sock.recvfrom(1600)
            v6 = sock is six
            require(source[:2] == (("fe80::1", 521) if v6 else ("203.0.113.1", 520)))
            if action != "sample" or time.monotonic() - started < 1:
                continue
            value = inspect(v6, packet)
            if value is not None:
                metrics["ipv6" if v6 else "ipv4"].append(value)
        if all(len(values) >= 3 for values in metrics.values()):
            break
    return metrics


def main():
    require(os.geteuid() == 0 and os.readlink("/proc/self/ns/net") != os.readlink("/proc/1/ns/net"))
    require(input() == "initialize")
    require(not any("UP" in row["flags"] for row in json.loads(link.ip("-j", "link", "show"))))
    for af in ("-4", "-6"):
        require(not json.loads(link.ip(af, "-j", "route", "show", "default")))
    link.ip("link", "set", "peer0", "addrgenmode", "none")
    link.ip("link", "set", "peer0", "up")
    link.ip("addr", "add", "203.0.113.2/30", "dev", "peer0")
    link.ip("-6", "addr", "add", "fe80::2/64", "dev", "peer0", "nodad")
    idx = socket.if_nametoindex("peer0")
    with link.socket_for(False, idx) as four, link.socket_for(True, idx) as six:
        print("ready", flush=True)
        for action in ("learn", "sample", "sample", "sample", "sample", "withdraw"):
            require(input() == action)
            print(json.dumps(measure(four, six, idx, action)), flush=True)
        require(input() == "stop")


if __name__ == "__main__":
    main()
