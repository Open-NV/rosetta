"""Two-interface RIPv2 peer for split-horizon observations."""

from __future__ import annotations

import ipaddress
import select
import socket
import struct
import sys
import time

GROUP = "224.0.0.9"
PORT = 520
SPECS = {
    "eth1": ("192.0.2.2", "192.0.2.1", "203.0.113.0/24", 16),
    "eth3": ("192.0.2.6", "192.0.2.5", "198.51.100.0/24", 15),
}
DENIED = "198.18.0.0/24"


def packet(prefixes):
    body = bytearray(struct.pack("!BBH", 2, 2, 0))
    for prefix in prefixes:
        network = ipaddress.IPv4Network(prefix, strict=True)
        body.extend(
            struct.pack(
                "!HH4s4s4sI",
                2,
                0,
                network.network_address.packed,
                network.netmask.packed,
                bytes(4),
                1,
            )
        )
    return bytes(body)


def parse(data):
    if not isinstance(data, bytes) or len(data) < 4 or (len(data) - 4) % 20:
        raise ValueError("packet")
    command, version, reserved = struct.unpack("!BBH", data[:4])
    if command not in {1, 2} or version != 2 or reserved != 0:
        raise ValueError("header")
    if command == 1:
        full_request = bytes.fromhex("0000000000000000000000000000000000000010")
        if len(data) != 24 or data[4:] != full_request:
            raise ValueError("request")
        return command, []
    routes = []
    for offset in range(4, len(data), 20):
        family, tag, address, mask, _next_hop, metric = struct.unpack(
            "!HH4s4s4sI", data[offset : offset + 20]
        )
        if family != 2 or tag != 0 or not 1 <= metric <= 16:
            raise ValueError("route")
        net = ipaddress.IPv4Network(
            (ipaddress.IPv4Address(address), str(ipaddress.IPv4Address(mask))), strict=False
        )
        if ipaddress.IPv4Address(address) != net.network_address:
            raise ValueError("prefix")
        routes.append((str(net), metric))
    return command, routes


def verify_namespace():
    result = subprocess_run(["ip", "netns", "identify"])
    if result.strip() != "rosetta-horizon":
        raise ValueError("namespace")
    links = subprocess_run(["ip", "-o", "link", "show"]).splitlines()
    if {line.split(":", 2)[1].strip().split("@", 1)[0] for line in links} != {"lo", "eth1", "eth3"}:
        raise ValueError("links")
    addresses = subprocess_run(["ip", "-4", "-o", "addr", "show"]).splitlines()
    found = {}
    for line in addresses:
        parts = line.split()
        found[parts[1].split("@", 1)[0]] = parts[3]
    if found != {"eth1": "192.0.2.2/30", "eth3": "192.0.2.6/30"}:
        raise ValueError("addresses")


def subprocess_run(args):
    import subprocess

    result = subprocess.run(
        args,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        check=False,
        timeout=3,
        env={"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C"},
    )
    if result.returncode:
        raise ValueError("system")
    return result.stdout


def open_socket(interface, address):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, interface.encode() + b"\0")
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(address))
    sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 1)
    sock.setsockopt(
        socket.IPPROTO_IP,
        socket.IP_ADD_MEMBERSHIP,
        socket.inet_aton(GROUP) + socket.inet_aton(address),
    )
    sock.bind(("0.0.0.0", PORT))
    return sock


def send(sock, address, prefixes):
    sock.sendto(packet(prefixes), (GROUP, PORT))


def verify_advertisement(interface, routes):
    prefix, limit = SPECS[interface][2], SPECS[interface][3]
    if DENIED in {route[0] for route in routes}:
        raise ValueError("denied_route_leaked")
    matched = [route for route in routes if route[0] == prefix]
    if len(matched) > 1:
        raise ValueError("duplicate_route")
    if not matched:
        if routes:
            raise ValueError("unexpected_export")
        return False
    metric = matched[0][1]
    if interface == "eth1" and metric != 16:
        raise ValueError("poison_metric")
    if interface == "eth3" and metric >= limit:
        raise ValueError("disabled_metric")
    if len(routes) != 1:
        raise ValueError("unexpected_export")
    return True


def main():
    try:
        verify_namespace()
        sockets = {name: open_socket(name, spec[0]) for name, spec in SPECS.items()}
        observed = {name: False for name in SPECS}
        started = time.monotonic()
        next_send = started
        print("STARTED", flush=True)
        while time.monotonic() - started < 50:
            now = time.monotonic()
            if now >= next_send:
                send(sockets["eth1"], SPECS["eth1"][0], ["203.0.113.0/24", DENIED])
                send(sockets["eth3"], SPECS["eth3"][0], ["198.51.100.0/24"])
                next_send = now + 3
            ready, _, _ = select.select(list(sockets.values()), [], [], 0.5)
            for sock in ready:
                interface = next(name for name, item in sockets.items() if item is sock)
                data, source = sock.recvfrom(512)
                expected_source = SPECS[interface][1]
                if source != (expected_source, PORT):
                    continue
                command, routes = parse(data)
                if command == 1:
                    send(
                        sock,
                        SPECS[interface][0],
                        ["203.0.113.0/24", DENIED] if interface == "eth1" else ["198.51.100.0/24"],
                    )
                    continue
                observed[interface] = verify_advertisement(interface, routes) or observed[interface]
            if all(observed.values()):
                print("OBSERVED", flush=True)
                line = sys.stdin.readline(32)
                if line != "EXIT\n":
                    raise ValueError("control")
                print("DONE", flush=True)
                return 0
        raise ValueError("timeout")
    except Exception:
        return 1
    finally:
        for sock in locals().get("sockets", {}).values():
            sock.close()


if __name__ == "__main__":
    raise SystemExit(main())
