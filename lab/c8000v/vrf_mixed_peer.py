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
FILTER_REPORT = Path("/captures/vrf-filter.json")
PHASES = (("before", True), ("removed", False), ("restored", True))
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


def frame(kind, vlan, port, *, routed, phase=""):
    """Construct the expected Ethernet frame independently on each side."""
    if kind in ("request", "answer"):
        return static.frame(vlan, kind == "request", routed=routed, phase=phase or "mixed")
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
    payload = peer.MARKER + f"mixed-{kind}-{vlan}{phase}".encode()
    udp = struct.pack("!HHHH", sport, dport, len(payload) + 8, 0) + payload
    pseudo = src + dst + struct.pack("!BBH", 0, 17, len(udp))
    checksum = struct.pack("!H", edge.checksum(pseudo + udp) or 65535)
    ip = edge.datagram(src, dst, 17, udp[:6] + checksum + payload, 63 if routed else 64, 27117)
    return link + b"\x08\x00" + ip


def target(kind, vlan, port, *, phase=""):
    link = peer.LAN if kind in INBOUND else peer.WAN
    return peer.digest(link, frame(kind, vlan, port, routed=True, phase=phase))


def initial(capture):
    return {
        "schema": "opennv-c8000v-vrf-mixed-v1",
        "readback_sha256": hashlib.sha256(capture).hexdigest(),
        "ports": [0, 0],
        "controls": [],
        "observed": [],
        "complete": False,
    }


def expected(ports, controls, capture, *, phase=""):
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
        result["observed"].append([kind, vlan, target(kind, vlan, ports[index], phase=phase)])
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


def exercise(links, report, *, phase=""):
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
        peer.send(links[side], frame(kind, vlan, ports[index], routed=False, phase=phase))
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
        if actual != target(kind, vlan, ports[index], phase=phase):
            raise ValueError(f"Wrong delivery for {kind} on VLAN {vlan}")
        report["observed"].append([kind, vlan, actual])
        if kind == "boundary":
            report["controls"].append("untranslated")
    if receive(3):
        raise ValueError("Duplicate or late traffic")
    report["complete"] = True


def filter_initial():
    return {"schema": "opennv-c8000v-vrf-filter-v1", "phases": [], "complete": False}


def expected_filter(ports, capture):
    """Both clients keep their PAT ports while only the WAN filter changes."""
    result = filter_initial()
    for phase, attached in PHASES:
        controls = ["silent" if attached else "untranslated"] * 2
        packets = expected(ports, controls, capture, phase=phase)
        result["phases"].append({"phase": phase, "outbound_acl": attached, "packets": packets})
    result["complete"] = True
    return result


def replay_filter(raw, capture):
    if not capture or len(capture) > 4096 or len(raw) > 16384:
        raise ValueError("Invalid WAN filter capture size")
    result = json.loads(raw)
    try:
        ports = result["phases"][0]["packets"]["ports"]
    except (TypeError, KeyError, IndexError):
        raise ValueError("Missing WAN filter exchange") from None
    if raw != edge.encode(expected_filter(ports, capture)):
        raise ValueError("Incomplete or inconsistent WAN filter evidence")
    return result


def filter_exercise(links, report, capture):
    for phase, attached in PHASES:
        # Expect positively verifies both filter directions on the live WAN.
        print(phase, flush=True)
        if input() != f"{phase} {int(attached)}":
            raise ValueError("Unexpected interface state")
        packets = initial(capture)
        report["phases"].append({"phase": phase, "outbound_acl": attached, "packets": packets})
        exercise(links, packets, phase=phase)
    report["complete"] = True
    replay_filter(edge.encode(report), capture)


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "--verify":
        source = Path(sys.argv[2])
        verifier = replay_filter if source.name == FILTER_REPORT.name else replay
        verifier(source.read_bytes(), Path(sys.argv[3]).read_bytes())
        return
    filtered = sys.argv[1:] == ["--filter"]
    path = FILTER_REPORT if filtered else REPORT
    if (len(sys.argv) != 1 and not filtered) or path.exists():
        raise ValueError("Use a fresh isolated lab")
    capture = edge.READBACK.read_bytes()
    report = filter_initial() if filtered else initial(capture)
    with ExitStack() as stack:
        links = []
        for side in (peer.LAN, peer.WAN):
            sock = stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
            sock.bind((edge.LOCAL, 21701 + side))
            sock.connect((edge.LOCAL, 21711 + side))
            links.append(sock)
        try:
            if filtered:
                filter_exercise(links, report, capture)
            else:
                exercise(links, report)
                replay(edge.encode(report), capture)
        finally:
            with path.open("xb") as output:
                output.write(edge.encode(report))
        if filtered:
            print("finished", flush=True)


if __name__ == "__main__":
    main()
