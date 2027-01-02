"""Three private Ethernet endpoints for the cEOS VXLAN experiment."""

import json
import select
import socket
import sys
import time
from contextlib import ExitStack

if __package__:
    from lab.eos.vxlan.wire import unwrap, wrap

PORTS = ("labdata0", "labaccess2", "labaccess3")
# Both tenants deliberately use identical client and server MAC addresses.
CLIENT = bytes.fromhex("020000001201")
SERVER = bytes.fromhex("020000001202")
BROADCAST = b"\xff" * 6
MARK = b"OpenNV-VXLAN-tenant-v1-"
VTEP = "192.0.2.20"
REMOTE = {120: "192.0.2.102", 130: "192.0.2.100"}
VNI = {120: 10120, 130: 10130}
ACCESS = {120: 1, 130: 2}
UNDERLAY = "192.0.2.101"
ARP = bytes.fromhex("0806000108000604")
SECOND = "192.0.2.99"
COUNT = 3


def inner(vlan, kind, index):
    if kind == "flood":
        macs = BROADCAST + CLIENT
    elif kind == "return":
        macs = SERVER + CLIENT
    else:
        macs = CLIENT + SERVER
    return (macs + b"\x88\xb5" + MARK + kind.encode() + bytes([vlan, index])).ljust(80, b"\0")


def resolve(uplink, source):
    """Resolve the underlay router on each simulated remote VTEP address."""
    mac = uplink.getsockname()[4]
    peer = socket.inet_aton(source)
    local = socket.inet_aton(UNDERLAY)
    query = BROADCAST + mac + ARP + b"\0\1" + mac + peer + bytes(6) + local
    for _ in range(15):
        uplink.send(query.ljust(60, b"\0"))
        until = time.monotonic() + 1
        while (left := until - time.monotonic()) > 0:
            if not select.select([uplink], [], [], left)[0]:
                break
            frame = uplink.recv(2048)
            gateway = frame[6:12]
            if (
                len(frame) >= 42
                and not gateway[0] & 1
                and gateway != bytes(6)
                and frame[:42] == mac + gateway + ARP + b"\0\2" + gateway + local + mac + peer
            ):
                return gateway
    raise RuntimeError("missing underlay neighbor")


def classify(side, data, mac):
    """Accept only intact frames addressed to the expected access port or VTEP."""
    if side == 0:
        src, dst, vni, payload = unwrap(data)
        if data[:6] != mac or src != VTEP:
            raise ValueError("unexpected outer source or destination MAC")
        return (side, dst, vni, payload)
    return (side, None, None, data)


def plan(kind, mac, gateway):
    for vlan, port in ACCESS.items():
        for i in range(COUNT):
            payload = inner(vlan, kind, i)
            if kind in ("flood", "return"):
                yield port, payload, (0, REMOTE[vlan], VNI[vlan], payload)
            else:
                vni = VNI[vlan] if kind == "inbound" else 10140
                packet = wrap(payload, mac, gateway, REMOTE[vlan], VTEP, vni)
                target = (port, None, None, payload) if kind == "inbound" else None
                yield 0, packet, target


def exchange(links, kind, mac, gateway, translated):
    waiting = {}
    for side, data, target in plan(kind, mac, gateway):
        if target is not None:
            waiting[target] = data
            if translated and kind == "flood":
                waiting[(0, SECOND, target[2], data)] = data
        if links[side].send(data) != len(data):
            raise RuntimeError("short Ethernet write")
        time.sleep(0.03)
    requested = len(waiting)
    arrival = []
    until = time.monotonic() + 2
    while (left := until - time.monotonic()) > 0:
        for sock in select.select(links, [], [], left)[0]:
            data, addr = sock.recvfrom(4096)
            if addr[2] == socket.PACKET_OUTGOING or MARK not in data:
                continue
            if data[12:14] == b"\x08\x00" and data[23:24] == b"\x01":
                continue  # Quoted data in ICMP errors is not a delivered tenant frame.
            side = links.index(sock)
            key = classify(side, data, mac)
            if key not in waiting:
                raise ValueError("wrong link, tunnel, tenant, duplicate or late packet")
            del waiting[key]
            arrival.append(key)
    if waiting:
        raise ValueError(f"{kind} missing {len(waiting)} of {requested} packets")
    return len(arrival)


def run(translated):
    with ExitStack() as stack:
        links = []
        for name in PORTS:
            s = stack.enter_context(socket.socket(socket.AF_PACKET, socket.SOCK_RAW, 0))
            s.bind((name, 3))
            links.append(s)
        addresses = list(REMOTE.values()) + ([SECOND] if translated else [])
        gateways = {resolve(links[0], addr) for addr in addresses}
        if len(gateways) != 1:
            raise ValueError("underlay gateway changed")
        mac = links[0].getsockname()[4]
        results = {}
        for phase in ("flood", "inbound", "unmapped", "return"):
            results[phase] = exchange(links, phase, mac, next(iter(gateways)), translated)
            print(json.dumps({phase: results[phase]}), flush=True)


if __name__ == "__main__":
    run(sys.argv[1] == "vxlan-translated")
