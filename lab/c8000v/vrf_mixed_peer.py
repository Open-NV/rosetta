"""Static servers and simultaneous interface PAT sessions on two private VLANs."""

import hashlib
import json
import socket
import struct
import sys
from contextlib import ExitStack
from pathlib import Path

if __package__:
    from . import vrf_static_peer as static
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import vrf_static_peer as static

peer, edge = static.peer, static.edge
CLIENT, EXCLUDED = "192.0.2.128", "192.0.2.127"
REPORT = Path("/captures/vrf-mixed.json")
HOSTS = {(0, edge.REMOTE): peer.MAC[0]}
for tag in peer.VLAN:
    HOSTS[tag, peer.CLIENT] = peer.MAC[tag]
    HOSTS[tag, CLIENT] = bytes([2, 0, 0, 0, tag, 128])
    HOSTS[tag, EXCLUDED] = bytes([2, 0, 0, 0, tag, 127])

# All sessions use the same private port and the same remote endpoint. Keep both
# PAT sessions open while the two outside-initiated static exchanges are active.
ORDER = (
    ("open", 10),
    ("request", 20),
    ("open", 20),
    ("request", 10),
    ("answer", 20),
    ("return", 10),
    ("answer", 10),
    ("return", 20),
    ("boundary", 10),
    ("boundary", 20),
    ("reuse", 20),
    ("reuse", 10),
    ("again", 20),
    ("again", 10),
)
INBOUND = {"request", "return", "again"}


def frame(kind, vlan, port, *, routed):
    """Construct the expected Ethernet frame independently on each side."""
    if kind in ("request", "answer"):
        return static.frame(vlan, kind == "request", routed=routed, phase="mixed")
    inbound = kind in INBOUND
    inside = inbound == routed
    host = EXCLUDED if kind == "boundary" else CLIENT
    if inside:
        router, mac = edge.ROUTER_MAC[peer.LAN], HOSTS[vlan, host]
        link = (mac + router if inbound else router + mac) + peer.tag(vlan)
    else:
        router, mac = edge.ROUTER_MAC[peer.WAN], HOSTS[0, edge.REMOTE]
        link = router + mac if inbound else mac + router
    address, client_port = (host, 45000) if inside or host == EXCLUDED else (edge.PUBLIC, port)
    src, dst, sport, dport = address, edge.REMOTE, client_port, 9500
    if inbound:
        src, dst, sport, dport = dst, src, dport, sport
    src, dst = socket.inet_aton(src), socket.inet_aton(dst)
    payload = peer.MARKER + f"mixed-{kind}-{vlan}".encode()
    udp = struct.pack("!HHHH", sport, dport, len(payload) + 8, 0) + payload
    pseudo = src + dst + struct.pack("!BBH", 0, 17, len(udp))
    checksum = struct.pack("!H", edge.checksum(pseudo + udp) or 65535)
    ip = edge.datagram(src, dst, 17, udp[:6] + checksum + payload, 63 if routed else 64, 27117)
    return link + b"\x08\x00" + ip


def target(kind, vlan, port):
    link = peer.LAN if kind in INBOUND else peer.WAN
    return peer.digest(link, frame(kind, vlan, port, routed=True))


def initial(capture):
    return {
        "schema": "opennv-c8000v-vrf-mixed-v1",
        "readback_sha256": hashlib.sha256(capture).hexdigest(),
        "ports": [0, 0],
        "controls": [],
        "observed": [],
        "complete": False,
    }


def expected(ports, controls, capture):
    if (
        not isinstance(ports, list)
        or len(ports) != 2
        or not all(type(port) is int and 1 <= port <= 65535 for port in ports)
        or ports[0] == ports[1]
        or not isinstance(controls, list)
        or len(controls) != 2
        or any(value not in ("silent", "untranslated") for value in controls)
    ):
        raise ValueError("Expected two unique public ports and two ACL boundary observations")
    result = initial(capture)
    result.update(ports=ports, controls=controls, arp_confirmed=len(HOSTS), complete=True)
    for kind, vlan in ORDER:
        index = peer.VLAN.index(vlan)
        if kind == "boundary" and controls[index] == "silent":
            continue
        result["observed"].append([kind, vlan, target(kind, vlan, ports[index])])
    return result


def replay(raw, capture):
    if not capture or len(capture) > 4096 or len(raw) > 4096:
        raise ValueError("Invalid mixed NAT capture size")
    result = json.loads(raw)
    if not isinstance(result, dict) or raw != edge.encode(
        expected(result.get("ports"), result.get("controls"), capture)
    ):
        raise ValueError("Incomplete or inconsistent mixed NAT evidence")
    return result


def exercise(links, report):
    confirmed = set()

    def receive(seconds):
        return next(peer.receive(links, seconds, confirmed, hosts=HOSTS, all_udp=True), None)

    for _ in range(90):
        for vlan, ip in sorted(HOSTS.keys() - confirmed):
            arp = peer.arp(vlan, client=ip, mac=HOSTS[vlan, ip])
            peer.send(links[peer.LAN if vlan else peer.WAN], arp)
        if receive(1):
            raise ValueError("Unexpected packet during ARP")
        if confirmed == HOSTS.keys():
            break
    else:
        raise ValueError("Missing LAN or WAN ARP response")
    report["arp_confirmed"] = len(confirmed)
    ports = report["ports"]
    for kind, vlan in ORDER:
        index = peer.VLAN.index(vlan)
        side = peer.WAN if kind in INBOUND else peer.LAN
        peer.send(links[side], frame(kind, vlan, ports[index], routed=False))
        packet = receive(3 if kind == "boundary" else 12)
        if packet is None:
            if kind == "boundary":
                report["controls"].append("silent")
                continue
            raise ValueError(f"Missing {kind} for VLAN {vlan}")
        link, data = packet
        actual = peer.digest(link, data)
        if kind == "open":
            ports[index] = int.from_bytes(data[34:36], "big")
            if not ports[index] or ports[0] == ports[1]:
                raise ValueError("Expected separate public PAT ports")
        if actual != target(kind, vlan, ports[index]):
            raise ValueError(f"Wrong delivery for {kind} on VLAN {vlan}")
        report["observed"].append([kind, vlan, actual])
        if kind == "boundary":
            report["controls"].append("untranslated")
    if receive(3):
        raise ValueError("Duplicate or late traffic")
    report["complete"] = True


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "--verify":
        replay(Path(sys.argv[2]).read_bytes(), Path(sys.argv[3]).read_bytes())
        return
    if len(sys.argv) != 1 or REPORT.exists():
        raise ValueError("Use a fresh isolated lab")
    capture = edge.READBACK.read_bytes()
    report = initial(capture)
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
