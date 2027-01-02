"""One EVPN peer and two isolated access ports in the private VXLAN namespace."""

import hashlib
import json
import select
import socket
import time
from contextlib import ExitStack

from . import evpn_wire as bgp
from . import peer

ASN = 64512
SPEAKER = peer.REMOTE[120]
PHASES = ("empty", "export-only", "learned", "withdraw-120", "move-120", "withdraw-all")


EXTENDED = PHASES + ("extra-targets", "remove-extra")


def announce(vlan, *, wrong=False, moved=False, withdraw=False, extra=False):
    target = peer.VNI[vlan] + (20000 if extra else 10000 if wrong else 0)
    return bgp.mac_update(
        f"{SPEAKER}:{vlan}",
        f"{ASN}:{target}",
        peer.SERVER,
        peer.VNI[vlan],
        peer.REMOTE[130 if moved else vlan],
        withdraw=withdraw,
    )


def updates(phase):
    if phase in ("extra-targets", "remove-extra"):
        return [announce(vlan, extra=True, withdraw=phase == "remove-extra") for vlan in peer.VNI]
    if phase == "empty":
        return []
    if phase == "export-only":
        return [announce(vlan, wrong=True) for vlan in peer.VNI]
    if phase == "learned":
        return [announce(vlan, withdraw=True) for vlan in peer.VNI] + [
            announce(vlan) for vlan in peer.VNI
        ]
    if phase == "withdraw-120":
        return [announce(120, withdraw=True)]
    if phase == "move-120":
        return [announce(120, moved=True)]
    if phase == "withdraw-all":
        return [announce(120, moved=True, withdraw=True), announce(130, withdraw=True)]
    raise ValueError("Unexpected EVPN phase")


def payload(phase, vlan, index):
    return (
        peer.SERVER
        + peer.CLIENT
        + b"\x88\xb5"
        + peer.MARK
        + phase.encode("ascii")
        + bytes([vlan, index])
    ).ljust(80, b"\0")


def connect():
    with socket.socket() as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind((SPEAKER, 179))
        listener.listen(1)
        listener.settimeout(8)
        try:
            sock, remote = listener.accept()
            if remote[0] != peer.UNDERLAY:
                sock.close()
                raise ValueError("Unexpected BGP endpoint")
        except socket.timeout:
            sock = socket.create_connection(
                (peer.UNDERLAY, 179), timeout=12, source_address=(SPEAKER, 0)
            )
    sock.settimeout(12)
    return sock


def establish(sock):
    sock.sendall(bgp.open_message(ASN, SPEAKER))
    kind, body = bgp.recv_message(sock)
    if kind != 1 or body[5:9] != socket.inet_aton(peer.VTEP):
        raise ValueError("Unexpected BGP OPEN or router ID")
    bgp.check_open(body, ASN)
    sock.sendall(bgp.keepalive())
    if bgp.recv_message(sock) != (4, b""):
        raise ValueError("Missing BGP KEEPALIVE")


def check_export(body, vlan, multiple=False):
    route = bgp.parse_mac_update(body)
    vni = peer.VNI[vlan]
    targets = [f"{ASN}:{vni + 10000}"]
    if multiple and vlan == 130:
        targets.append(f"{ASN}:{vni + 20000}")
    if not (
        route["mac"] == peer.CLIENT
        and route["targets"] == targets
        and route["vni"] == vni
        and route["rd"] == f"{peer.VTEP}:{vlan}"
        and route["next_hop"] == peer.VTEP
    ):
        raise ValueError("Unexpected exported client MAC or route target")


def receive_routes(sock, seconds, exports, multiple):
    deadline = time.monotonic() + seconds
    while (left := deadline - time.monotonic()) > 0 and select.select([sock], [], [], left)[0]:
        kind, body = bgp.recv_message(sock)
        if kind == 4 and not body:
            continue
        if kind != 2:
            raise ValueError("Unexpected BGP message during test")
        if peer.CLIENT not in body:
            continue  # Ignore other route types, including multicast membership.
        route = bgp.parse_mac_update(body)
        vlan = route["vni"] - 10000
        if vlan not in peer.VNI:
            raise ValueError("Unexpected VNI in exported route")
        check_export(body, vlan, multiple)
        exports[vlan] = body.hex()


def measure(links, phase):
    sent = {}
    for vlan, side in peer.ACCESS.items():
        for index in range(peer.COUNT):
            frame = payload(phase, vlan, index)
            sent[frame] = (vlan, index)
            if links[side].send(frame) != len(frame):
                raise ValueError("Short Ethernet write")
            time.sleep(0.03)
    observations = []
    stop = time.monotonic() + 2
    while (left := stop - time.monotonic()) > 0:
        for link in select.select(links, [], [], left)[0]:
            data, addr = link.recvfrom(4096)
            if addr[2] == socket.PACKET_OUTGOING or peer.MARK not in data:
                continue
            if data[12:14] == b"\x08\x00" and data[23:24] == b"\x01":
                continue  # A quoted frame inside an ICMP error is not delivery.
            side, dest, vni, inner = peer.classify(
                links.index(link), data, links[0].getsockname()[4]
            )
            if (
                side
                or inner not in sent
                or dest not in peer.REMOTE.values()
                or vni not in peer.VNI.values()
            ):
                raise ValueError("Unexpected access delivery, tunnel or probe")
            vlan, index = sent.pop(inner)
            observations.append([vlan, index, dest, vni, hashlib.sha256(inner).hexdigest()])
    return sorted(observations)


def main(multiple=False):
    with ExitStack() as stack:
        links = []
        for name in peer.PORTS:
            link = stack.enter_context(socket.socket(socket.AF_PACKET, socket.SOCK_RAW, 0))
            link.bind((name, 3))
            links.append(link)
        if len({peer.resolve(links[0], ip) for ip in peer.REMOTE.values()}) != 1:
            raise ValueError("Inconsistent gateway addresses")
        sock = stack.enter_context(connect())
        establish(sock)
        exports = {}
        for phase in EXTENDED if multiple else PHASES:
            messages = updates(phase)
            sock.sendall(bgp.keepalive() + b"".join(messages))
            receive_routes(sock, 3, exports, multiple)
            observed = measure(links, phase)
            print(
                json.dumps(
                    {
                        "phase": phase,
                        "updates": [hashlib.sha256(m).hexdigest() for m in messages],
                        "observed": observed,
                    }
                ),
                flush=True,
            )
        receive_routes(sock, 2, exports, multiple)
        for link in links:
            stats = link.getsockopt(263, 6, 8)
            if stats[4:] != bytes(4):
                raise ValueError("Dropped packets at the receiving peer")
        print(json.dumps({"exported": exports}), flush=True)
