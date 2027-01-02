"""Measure the same UDP service with the input and output lists changed separately."""

import hashlib
import socket
import sys
from contextlib import ExitStack
from pathlib import Path

if __package__:
    from . import edge_peer as edge
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import edge_peer as edge

REPORT = Path("/captures/edge-filter.json")
PHASES = ("before", "input_open", "output_open", "restored")
PORTS = (46011, 46012, 46013, 46014)


def probe(phase, port):
    return edge.Flow(f"{phase}-{port}", edge.REMOTE, edge.UDP_HOST, port, 8443)


def initial(capture):
    if not capture or len(capture) > 4096:
        raise ValueError("Invalid router capture")
    return {
        "schema": "opennv-c8000v-edge-filter-v1",
        "readback_sha256": hashlib.sha256(capture).hexdigest(),
        "phases": [],
        "complete": False,
    }


def state(phase):
    return {
        "phase": phase,
        "wan_in": phase != "input_open",
        "server_out": phase != "output_open",
        "observations": [],
    }


def expected(capture):
    report = initial(capture)
    for phase in PHASES:
        row = state(phase)
        for port in PORTS:
            blocked = (port == 46012 and row["wan_in"]) or (port == 46013 and row["server_out"])
            value = None if blocked else edge.digest(edge.INSIDE, probe(phase, port).frame(True))
            row["observations"].append([port, value])
        report["phases"].append(row)
    report["complete"] = True
    return report


def replay(raw, capture):
    reference = expected(capture)
    if raw != edge.encode(reference):
        raise ValueError("Unexpected input or output filter evidence")
    return reference


def exercise(links, report, capture):
    for phase in PHASES:
        # The console acknowledges only after checking both live ACL directions
        # on both interfaces. Every phase has different payloads on the wire.
        print(phase, flush=True)
        if input() != phase:
            raise ValueError("Unverified access list change")
        if phase == "before":
            edge.warm(links)
        row = state(phase)
        report["phases"].append(row)
        for port in PORTS:
            edge.send(links, probe(phase, port))
            received = next(edge.receive(links, 5), None)
            value = edge.digest(*received) if received else None
            row["observations"].append([port, value])
        if any(edge.receive(links, 3)):
            raise ValueError("Unexpected late or duplicate traffic")
    report["complete"] = True
    replay(edge.encode(report), capture)


def main():
    if len(sys.argv) == 4 and sys.argv[1] == "--verify":
        with Path(sys.argv[2]).open("rb") as traffic, Path(sys.argv[3]).open("rb") as capture:
            replay(traffic.read(8193), capture.read(4097))
        return
    if len(sys.argv) != 1 or REPORT.exists():
        raise ValueError("Use a fresh isolated lab")
    capture = edge.READBACK.read_bytes()
    report = initial(capture)
    with ExitStack() as stack:
        links = []
        for port in (edge.INSIDE, edge.OUTSIDE):
            sock = stack.enter_context(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
            sock.bind((edge.LOCAL, 21701 + port))
            sock.connect((edge.LOCAL, 21711 + port))
            links.append(sock)
        try:
            exercise(links, report, capture)
        finally:
            with REPORT.open("xb") as output:
                output.write(edge.encode(report))
    print("finished", flush=True)


if __name__ == "__main__":
    main()
