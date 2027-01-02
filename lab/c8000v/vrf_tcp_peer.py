"""Four simultaneous IOS XE TCP translations using identical private endpoints."""

from __future__ import annotations

import hashlib
import json
import socket
import sys
from contextlib import ExitStack
from pathlib import Path

if __package__:
    from . import edge_peer as edge
    from . import vrf_pat_peer as trunk
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import edge_peer as edge
    import vrf_pat_peer as trunk

REPORT = Path("/captures/vrf-tcp.json")
SCHEMA = "opennv-c8000v-vrf-tcp-v1"
PUBLIC = {10: edge.PUBLIC, 20: edge.PUBLIC, 30: "198.51.100.31", 40: "198.51.100.41"}
VLANS = tuple(PUBLIC)
STEPS = ("syn", "syn-ack", "ack", "request", "response", "final-ack", "fin", "fin-ack", "close-ack")
REPLIES = {"syn-ack", "response", "fin-ack"}
# Finish each phase across all four customers. Reply in reverse order.
ORDER = tuple(
    (vlan, step) for step in STEPS for vlan in (VLANS[::-1] if step in REPLIES else VLANS)
)
LAN, WAN = trunk.LAN, trunk.WAN
MAX_REPORT = 12288


def frame(vlan, step, public_port, *, routed):
    """Represent the TCP handshake, a tagged request and response, then an orderly close."""
    if vlan not in VLANS or step not in STEPS:
        raise ValueError("unknown VRF or TCP step")
    client = (trunk.CLIENT, edge.REMOTE, public_port, 443)
    server = (edge.REMOTE, trunk.CLIENT, 443, public_port)
    # Distinct sequence spaces catch replies swapped between otherwise identical flows.
    x, y = edge.X + 1000 * vlan, edge.Y + 1000 * vlan
    request = edge.Flow(f"tcp-{vlan}-request", *client, edge.DATA, x + 1, y + 1)
    a = x + 1 + len(request.payload)
    response = edge.Flow(f"tcp-{vlan}-response", *server, edge.DATA, y + 1, a)
    b = y + 1 + len(response.payload)
    flow = {
        "syn": edge.Flow(step, *client, edge.SYN, x),
        "syn-ack": edge.Flow(step, *server, edge.SYN_ACK, y, x + 1),
        "ack": edge.Flow(step, *client, edge.ACK, x + 1, y + 1),
        "request": request,
        "response": response,
        "final-ack": edge.Flow(step, *client, edge.ACK, a, b),
        "fin": edge.Flow(step, *client, edge.ACK | 1, a, b),
        "fin-ack": edge.Flow(step, *server, edge.ACK | 1, b, a + 1),
        "close-ack": edge.Flow(step, *client, edge.ACK, a + 1, b + 1),
    }[step]
    data = flow.frame(routed, public=PUBLIC[vlan])
    reply = step in REPLIES
    if reply != routed:
        return data
    mac, router = trunk.MAC[vlan], edge.ROUTER_MAC[LAN]
    return (mac + router if reply else router + mac) + trunk.tag(vlan) + data[12:]


def digest(link, data):
    """Bind VLAN and both Ethernet endpoints to a checksummed routed TCP segment."""
    if link == LAN and data[12:16] in {trunk.tag(vlan) for vlan in VLANS}:
        tag = data[12:16]
        data = data[:12] + data[16:]
    elif link == WAN and data[12:14] == b"\x08\x00":
        tag = b""
    else:
        raise ValueError("unexpected link or VLAN")
    if len(data) < 54 or data[23] != 6:
        raise ValueError("expected TCP")
    return hashlib.sha256(tag + bytes.fromhex(edge.digest(link, data))).hexdigest()


def target(vlan, step, port):
    return digest(LAN if step in REPLIES else WAN, frame(vlan, step, port, routed=True))


def bindings(ports):
    if (
        not isinstance(ports, list)
        or len(ports) != len(VLANS)
        or not all(type(port) is int and 1 <= port <= 65535 for port in ports)
    ):
        raise ValueError("invalid learned public ports")
    pairs = [(PUBLIC[v], port) for v, port in zip(VLANS, ports)]
    if len(set(pairs)) != len(VLANS):
        raise ValueError("two TCP sessions share the same public endpoint")
    return [[vlan, address, port] for vlan, (address, port) in zip(VLANS, pairs)]


def initial(capture):
    return {
        "schema": SCHEMA,
        "readback_sha256": hashlib.sha256(capture).hexdigest(),
        "arp_confirmed": [],
        "bindings": [],
        "observed": [],
        "complete": False,
    }


def replay(raw, capture):
    if not capture or len(capture) > 4096 or len(raw) > MAX_REPORT:
        raise ValueError("invalid VRF TCP evidence length")
    report = json.loads(raw)
    if (
        not isinstance(report, dict)
        or not isinstance(report.get("bindings"), list)
        or any(not isinstance(row, list) or len(row) != 3 for row in report["bindings"])
    ):
        raise ValueError("invalid TCP binding list")
    ports = [row[2] for row in report["bindings"]]
    wanted = initial(capture)
    wanted.update(arp_confirmed=[0, *VLANS], bindings=bindings(ports), complete=True)
    for vlan, step in ORDER:
        wanted["observed"].append([vlan, step, target(vlan, step, ports[VLANS.index(vlan)])])
    if raw != edge.encode(wanted):
        raise ValueError("incomplete or inconsistent VRF TCP proof")
    return report


def exercise(links, report):
    confirmed = set()

    def received(seconds):
        return next(trunk.receive(links, seconds, confirmed, vlans=VLANS, tcp=True), None)

    for _ in range(90):
        for vlan in {0, *VLANS} - confirmed:
            trunk.send(links[LAN if vlan else WAN], trunk.arp(vlan))
        if received(1) is not None:
            raise ValueError("TCP received before the handshake")
        report["arp_confirmed"] = sorted(confirmed)
        if len(confirmed) == 5:
            break
    else:
        raise ValueError("missing tagged LAN or WAN ARP response")

    ports = {}
    for vlan, step in ORDER:
        print(f"C8000V stage: VRF TCP VLAN {vlan} {step}", flush=True)
        origin = WAN if step in REPLIES else LAN
        trunk.send(links[origin], frame(vlan, step, ports.get(vlan, 0), routed=False))
        got = received(12)
        if got is None:
            raise ValueError("missing translated TCP segment")
        side, data = got
        actual = digest(side, data)
        if step == "syn":
            if side != WAN or data[26:30] != socket.inet_aton(PUBLIC[vlan]):
                raise ValueError("wrong public address on translated SYN")
            ports[vlan] = int.from_bytes(data[34:36], "big")
            if not ports[vlan]:
                raise ValueError("zero translated TCP port")
        if actual != target(vlan, step, ports[vlan]):
            raise ValueError("wrong TCP session, direction, tag or segment")
        if step == "syn":
            report["bindings"].append([vlan, PUBLIC[vlan], ports[vlan]])
            if len(ports) == len(VLANS):
                bindings([ports[v] for v in VLANS])
        report["observed"].append([vlan, step, actual])
    if received(3) is not None:
        raise ValueError("late or duplicate TCP segment")
    report["complete"] = True


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "--verify":
        replay(Path(sys.argv[2]).read_bytes(), Path(sys.argv[3]).read_bytes())
        return
    if len(sys.argv) != 1 or REPORT.exists():
        raise ValueError("use a fresh isolated lab")
    capture = edge.READBACK.read_bytes()
    report = initial(capture)
    with ExitStack() as stack:
        links = []
        for side in (LAN, WAN):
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
