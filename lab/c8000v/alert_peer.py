"""Receive IOS XE link notifications on a second, continuously connected lab port."""

import hashlib
import json
import re
import select
import socket
import struct
import sys
import time
from pathlib import Path

if __package__:
    from lab.eos.link.alert_packets import trap

    from .rip_peer import checksum
else:
    # The image runner copies the shared decoder alongside the lab scripts.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from alert_packets import trap
    from rip_peer import checksum

PROOF = Path("/captures/link-alerts.json")
EDGE = Path("/captures/c8000v-readback-verified.txt")
SECONDS = 45
# Keep the initial notification in the baseline until the receiver has had
# time to start. All later transitions keep the original fixed window.
FIRST_DOWN_SECONDS = 120
QUIET = 4
# GigabitEthernet1 is the subject. GigabitEthernet2 stays up for all deliveries.
ETHERNET = bytes.fromhex("0200000000805254001234570800")
ADDRESSES = socket.inet_aton("198.51.100.1") + socket.inet_aton("198.51.100.10")
PHASES = {
    "before": (True, True),
    "snmp-off": (False, True),
    "logging-off": (True, False),
    "both-off": (False, False),
    "restored": (True, True),
}
CATEGORIES = ("echo", "snmp", "link", "lineproto")
EVENT = re.compile(
    rb"%(LINK|LINEPROTO)-[0-7]-(?:UPDOWN|CHANGED):\s*"
    rb"(?:Line protocol on )?Interface GigabitEthernet1, changed state to (up|down)\s*$"
)


def decode(frame, key, ifindex):
    """Accept only the known collector's checksummed IPv4 datagrams."""
    if len(frame) < 34 or frame[12:14] != b"\x08\x00" or frame[30:34] != ADDRESSES[4:]:
        return None
    ip = frame[14:]
    length = int.from_bytes(ip[2:4], "big")
    if (
        frame[:14] != ETHERNET
        or ip[12:20] != ADDRESSES
        or ip[0] != 69
        or length > len(ip)
        or length < 28
        or checksum(ip[:20])
        or int.from_bytes(ip[6:8], "big") & 0x3FFF
    ):
        raise ValueError("invalid lab packet")
    payload = ip[20:length]
    if ip[9] == 1:
        if payload[:2] != b"\x08\x00" or checksum(payload):
            raise ValueError("invalid collector probe")
        return "echo", None
    if ip[9] != 17:
        return None
    _, dst, size, check = struct.unpack("!HHHH", payload[:8])
    if size != len(payload) or (
        check and checksum(ADDRESSES + b"\x00\x11" + payload[4:6] + payload)
    ):
        raise ValueError("invalid UDP packet")
    data = payload[8:]
    if dst == 162:
        alert = trap(data, key)
        if alert is None:
            return None
        if alert[0] != ifindex:
            raise ValueError("unexpected interface index")
        return "snmp", alert[1]
    if dst == 514:
        match = EVENT.search(data)
        if match:
            return match[1].lower().decode(), match[2].decode()
        if b"GigabitEthernet1" in data and (b"%LINK-" in data or b"%LINEPROTO-" in data):
            raise ValueError("unrecognized port message")
    return None


def carrier(direction):
    """Only the isolated router's first backend can change, through a private Unix socket."""
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(4)
        sock.connect("/tmp/rosetta-link.sock")
        with sock.makefile("rb") as handle:
            if "QMP" not in json.loads(handle.readline()):
                raise RuntimeError("missing QEMU greeting")
            for request in (
                {"execute": "qmp_capabilities"},
                {
                    "execute": "set_link",
                    "arguments": {"name": "isolated0", "up": direction == "up"},
                },
            ):
                sock.sendall(json.dumps(request).encode() + b"\r\n")
                while True:
                    reply = json.loads(handle.readline())
                    if "event" not in reply:
                        break
                if reply.get("return") != {}:
                    raise RuntimeError("carrier control failed")


def observe(sock, key, index, direction, seconds, unexpected, window, trap_times=None):
    counts = dict.fromkeys(CATEGORIES, 0)
    start = time.monotonic()
    deadline = start + seconds
    while time.monotonic() < deadline:
        if not select.select([sock], [], [], max(0, deadline - time.monotonic()))[0]:
            break
        event = decode(sock.recv(65535), key, index)
        if event is None:
            continue
        kind, state = event
        if direction is None or (state is not None and state != direction):
            # Never credit a notification outside its window. Finish the other
            # phases to distinguish slow delivery from an unrelated port problem.
            unexpected.append({"window": window, "channel": kind, "state": state})
            continue
        if kind == "snmp" and trap_times is not None:
            trap_times.append(int((time.monotonic() - start) * 1000))
        counts[kind] += 1
    return counts


def udp_errors():
    rows = [
        line.split()
        for line in Path("/proc/net/snmp").read_text().splitlines()
        if line.startswith("Udp:")
    ]
    return rows[1][rows[0].index("InErrors")]


def require_input(expected):
    if input() != expected:
        raise RuntimeError("unexpected console handshake")


def run():
    key = input().encode("ascii")
    index = int(input())
    if not re.fullmatch(b"[0-9a-f]{20}", key) or index <= 0:
        raise ValueError("unexpected receiver parameters")
    samples = {}
    unexpected = []
    first_down_traps = []
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("127.0.0.1", 21702))
        sock.connect(("127.0.0.1", 21712))
        errors = udp_errors()
        print("ready", flush=True)
        for phase, (snmp, logging) in PHASES.items():
            require_input(f"{phase} {int(snmp)} {int(logging)}")
            sample = {"snmp_enabled": snmp, "logging_enabled": logging}
            for direction in ("down", "up"):
                window = f"{phase}/{direction}"
                observe(sock, key, index, None, QUIET, unexpected, "before " + window)
                carrier(direction)
                print("probe", flush=True)
                initial = window == "before/down"
                counts = observe(
                    sock,
                    key,
                    index,
                    direction,
                    FIRST_DOWN_SECONDS if initial else SECONDS,
                    unexpected,
                    window,
                    first_down_traps if initial else None,
                )
                print("check", flush=True)
                require_input(f"confirmed {direction}")
                sample[direction] = {"confirmed": direction, **counts}
                print(
                    f"Receiver {window} {counts} outside={len(unexpected)}",
                    file=sys.stderr,
                    flush=True,
                )
                print("recorded", flush=True)
            samples[phase] = sample
        observe(sock, key, index, None, QUIET, unexpected, "after restored/up")
        if errors != udp_errors():
            raise RuntimeError("UDP receive errors")
    report = {
        "edge_sha256": hashlib.sha256(EDGE.read_bytes()).hexdigest(),
        "first_down_seconds": FIRST_DOWN_SECONDS,
        "first_down_traps_ms": first_down_traps,
        "seconds_per_transition": SECONDS,
        "ifindex": index,
        "quiet_seconds": QUIET,
        "unexpected": unexpected,
        "phases": samples,
    }
    with PROOF.open("x") as output:
        json.dump(report, output, indent=2)
        output.write("\n")
    print("finished", flush=True)


def verify(report, edge):
    index = report.get("ifindex")
    if type(index) is not int or not 1 <= index <= 2147483647:
        raise ValueError("invalid IOS XE interface index")
    if report.get("unexpected"):
        raise ValueError("unexpected IOS XE link observations outside the requested window")
    times = report.get("first_down_traps_ms")
    if not (
        isinstance(times, list)
        and len(times) == 1
        and type(times[0]) is int
        and 0 <= times[0] < 1000 * FIRST_DOWN_SECONDS
    ):
        raise ValueError("missing, duplicate or late initial linkDown trap")
    expected = {
        "first_down_seconds": FIRST_DOWN_SECONDS,
        "first_down_traps_ms": times,
        "edge_sha256": hashlib.sha256(edge).hexdigest(),
        "seconds_per_transition": SECONDS,
        "ifindex": index,
        "quiet_seconds": QUIET,
        "unexpected": [],
        "phases": {},
    }
    for phase, (snmp, logging) in PHASES.items():
        expected["phases"][phase] = {
            "snmp_enabled": snmp,
            "logging_enabled": logging,
            **{
                direction: {
                    "confirmed": direction,
                    "echo": 1,
                    "snmp": int(snmp),
                    "link": int(logging),
                    "lineproto": int(logging),
                }
                for direction in ("down", "up")
            },
        }
    if json.dumps(report, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise ValueError("unexpected IOS XE link observations or missing controls")


if __name__ == "__main__":
    if sys.argv[1:] == ["--observe"]:
        run()
    elif len(sys.argv) == 4 and sys.argv[1] == "--verify":
        verify(json.loads(Path(sys.argv[2]).read_bytes()), Path(sys.argv[3]).read_bytes())
    else:
        raise SystemExit("expected --observe or --verify REPORT READBACK")
