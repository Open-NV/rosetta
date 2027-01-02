"""Test static WAN addresses for servers with identical private addresses and ports."""

import hashlib
import socket
import sys
from contextlib import ExitStack
from pathlib import Path

if __package__:
    from . import vrf_pat_peer as peer
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import vrf_pat_peer as peer

edge = peer.edge
PUBLIC = {10: "198.51.100.21", 20: "198.51.100.22"}
UNMAPPED = "198.51.100.23"
REPORT = Path("/captures/vrf-static.json")
# The outside client initiates both requests before either server replies.
# Repeat in reverse order after a negative control to detect stale selection.
ORDER = ((10, True), (20, True), (20, False), (10, False))


def frame(vlan, inbound, *, routed, phase="first"):
    public = UNMAPPED if phase == "control" else PUBLIC[vlan]
    name = f"vrf-static-{phase}-{vlan}-" + ("request" if inbound else "reply")
    if inbound:
        flow = edge.Flow(name, edge.REMOTE, peer.CLIENT, 9500, 45000)
    else:
        flow = edge.Flow(name, peer.CLIENT, edge.REMOTE, 45000, 9500)
    data = flow.frame(routed, public=public)
    if inbound != routed:
        return data
    router = edge.ROUTER_MAC[peer.LAN]
    server = peer.MAC[vlan]
    link = server + router if inbound else router + server
    return link + peer.tag(vlan) + data[12:]


def probes():
    for phase in ("first", "repeat"):
        for vlan, inbound in ORDER:
            yield phase, vlan if phase == "first" else 30 - vlan, inbound
        if phase == "first":
            yield "control", 10, True


def receipt(phase, vlan, inbound, side, packet):
    return {
        "phase": phase,
        "vlan": vlan,
        "direction": "to-server" if inbound else "to-client",
        "address": PUBLIC[vlan],
        "sha256": peer.digest(side, packet),
    }


def expected(capture):
    return {
        "schema": "opennv-c8000v-vrf-static-v1",
        "readback_sha256": hashlib.sha256(capture).hexdigest(),
        "arp_confirmed": [0, 10, 20],
        "observed": [
            receipt(
                phase,
                vlan,
                inbound,
                peer.LAN if inbound else peer.WAN,
                frame(vlan, inbound, routed=True, phase=phase),
            )
            for phase, vlan, inbound in probes()
            if phase != "control"
        ],
        "unmapped": UNMAPPED,
        "silent_seconds": 3,
        "complete": True,
    }


def replay(raw, capture):
    if not capture or len(capture) > 4096 or raw != edge.encode(expected(capture)):
        raise ValueError("Missing or inconsistent static NAT evidence")
    return expected(capture)


def exercise(links, report):
    confirmed = set()
    for _ in range(90):
        for vlan in {0, *PUBLIC} - confirmed:
            peer.send(links[peer.LAN if vlan else peer.WAN], peer.arp(vlan))
        if next(peer.receive(links, 1, confirmed), None):
            raise ValueError("Unexpected frame during ARP")
        report["arp_confirmed"] = sorted(confirmed)
        if confirmed == {0, 10, 20}:
            break
    else:
        raise ValueError("Missing LAN or WAN ARP response")
    for phase, vlan, inbound in probes():
        link = links[peer.WAN if inbound else peer.LAN]
        peer.send(link, frame(vlan, inbound, routed=False, phase=phase))
        if phase == "control":
            if next(peer.receive(links, 3, confirmed, all_udp=True), None):
                raise ValueError("Unexpected delivery for unmapped public address")
            report.update(unmapped=UNMAPPED, silent_seconds=3)
            continue
        delivery = next(peer.receive(links, 12, confirmed, all_udp=True), None)
        if delivery is None:
            raise ValueError(f"Missing delivery for VLAN {vlan} during {phase}")
        side, packet = delivery
        target = frame(vlan, inbound, routed=True, phase=phase)
        if peer.digest(side, packet) != peer.digest(peer.LAN if inbound else peer.WAN, target):
            raise ValueError("Incorrect VLAN, MAC, address, port or payload")
        report["observed"].append(receipt(phase, vlan, inbound, side, packet))
    if next(peer.receive(links, 3, confirmed, all_udp=True), None):
        raise ValueError("Late or duplicate delivery")
    report["complete"] = True


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "--verify":
        replay(Path(sys.argv[2]).read_bytes(), Path(sys.argv[3]).read_bytes())
        return
    if len(sys.argv) != 1 or REPORT.exists():
        raise ValueError("Use a fresh isolated lab")
    capture = edge.READBACK.read_bytes()
    report = {
        "schema": "opennv-c8000v-vrf-static-v1",
        "readback_sha256": hashlib.sha256(capture).hexdigest(),
        "observed": [],
        "complete": False,
    }
    with ExitStack() as stack:
        links = []
        for side in (peer.LAN, peer.WAN):
            sock = stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
            sock.bind((edge.LOCAL, 21701 + side))
            sock.connect((edge.LOCAL, 21711 + side))
            links.append(sock)
        try:
            exercise(links, report)
            replay(edge.encode(report), capture)
        finally:
            with REPORT.open("xb") as output:
                output.write(edge.encode(report))


if __name__ == "__main__":
    main()
