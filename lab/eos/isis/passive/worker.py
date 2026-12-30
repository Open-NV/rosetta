"""Synthetic Level 2 IS-IS peer that can restart across passive transitions."""

import ipaddress
import select
import socket
import struct
import subprocess
import sys
import time

DEVICE = "labdata0"
LOCAL = bytes.fromhex("000000000102")
EOS = bytes.fromhex("000000000101")
CIRCUIT = 102
HOLD = 9
ALL_IS = bytes.fromhex("09002b000005")
LLC = bytes.fromhex("fefe03")
HEADER = bytes.fromhex("8314010011010000")
ADDRESS = socket.inet_aton("192.0.2.102")
EOS_ADDRESS = socket.inet_aton("192.0.2.101")


def inspect_link():
    def ip(*args):
        return subprocess.check_output(["ip", *args], text=True, timeout=3)

    if ip("netns", "identify").strip() != "rosetta-peer":
        raise ValueError("namespace")
    active = set()
    for line in ip("-o", "link", "show").splitlines():
        _, name, flags = line.split(":", 2)
        flags = flags.strip().lstrip("<").split(">")[0].split(",")
        if "UP" in flags:
            active.add(name.strip().split("@")[0])
        if name.strip().split("@")[0] == DEVICE and "LOWER_UP" not in flags:
            raise ValueError("carrier")
    if active != {"lo", DEVICE}:
        raise ValueError("interfaces")
    addresses = {}
    for line in ip("-4", "-o", "addr", "show").splitlines():
        _, name, kind, address, *_ = line.split()
        if kind != "inet" or name in addresses:
            raise ValueError("address")
        addresses[name] = ipaddress.ip_interface(address)
    if {k: str(v) for k, v in addresses.items()} != {"lo": "127.0.0.1/8", DEVICE: "192.0.2.102/30"}:
        raise ValueError("endpoint")


def tlv(kind, value):
    return bytes([kind, len(value)]) + value


def hello(mac, circuit, up):
    # RFC 5303 extended three-way handshake on the synthetic point-to-point link.
    fields = tlv(1, b"\x03\x49\x00\x01") + tlv(129, b"\xcc") + tlv(132, ADDRESS)
    fields += tlv(240, struct.pack("!BI6sI", 0 if up else 1, CIRCUIT, EOS, circuit))
    while len(fields) < 1477:
        fields += tlv(8, bytes(min(255, 1475 - len(fields))))
    pdu = HEADER + struct.pack("!B6sHHB", 2, LOCAL, HOLD, 1497, CIRCUIT) + fields
    return ALL_IS + mac + struct.pack("!H", 1500) + LLC + pdu


def receive(frame):
    """Only use peer identity and three-way state from our pinned EOS adjacency."""
    if len(frame) < 37 or frame[:6] != ALL_IS or frame[14:17] != LLC:
        return None
    pdu = frame[17:]
    if pdu[:3] != HEADER[:3] or pdu[4:6] != HEADER[4:6] or pdu[9:15] != EOS:
        return None
    size = int.from_bytes(pdu[17:19], "big")
    if (
        size != len(pdu)
        or size + 3 != int.from_bytes(frame[12:14], "big")
        or not 20 <= size <= 1497
        or pdu[8] != 2
    ):
        raise ValueError("header")
    if pdu[15:17] == b"\x00\x00":
        raise ValueError("zero-hold")
    fields = {}
    pos = 20
    while pos < size:
        if pos + 2 > size:
            raise ValueError("length")
        kind, length = pdu[pos : pos + 2]
        pos += 2
        if pos + length > size or (kind in (132, 240) and kind in fields):
            raise ValueError("field")
        fields[kind] = pdu[pos : pos + length]
        pos += length
    if fields.get(132) != EOS_ADDRESS or b"\xcc" not in fields.get(129, b""):
        raise ValueError("address")
    opt = fields.get(240, b"")
    if len(opt) not in (5, 15) or opt[0] not in range(3):
        raise ValueError("handshake")
    if opt[0] != 2 and opt[5:] != LOCAL + struct.pack("!I", CIRCUIT):
        raise ValueError("neighbor")
    return opt[0], int.from_bytes(opt[1:5], "big")


def event(code):
    print("EVENT " + code, flush=True)


def run():
    inspect_link()
    with socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(3)) as sock:
        sock.bind((DEVICE, 0))
        mac = sock.getsockname()[4]
        if len(mac) != 6:
            raise ValueError("ethernet")
        event("ready")
        deadline = time.monotonic() + 240
        due = 0
        circuit = None
        established = False
        armed = False
        measuring = False
        sent = 0
        while time.monotonic() < deadline:
            ready = select.select([sys.stdin, sock], [], [], 0.2)[0]
            if sys.stdin in ready:
                command = sys.stdin.readline().strip()
                if command == "ARM" and established and not armed and not measuring:
                    # Scope a final Down IIH to the passive configuration change.
                    # Any Down before this acknowledgement still fails the trial.
                    armed = True
                    event("armed")
                elif command == "MEASURE" and armed and circuit is not None:
                    inspect_link()
                    armed = False
                    measuring = True
                    sent = 0
                    event("measuring")
                elif command == "RESET" and measuring and sent >= 14:
                    inspect_link()
                    measuring = False
                    circuit = None
                    established = False
                    due = 0
                    event("suppressed")
                elif command == "EXIT":
                    inspect_link()
                    event("stopped")
                    return
                else:
                    raise ValueError("sequence")
            if sock in ready:
                record = receive(sock.recv(2048))
                if record is not None:
                    if measuring:
                        raise ValueError("unexpected-hello")
                    state, remote = record
                    if circuit is None:
                        if state != 2:
                            raise ValueError("initial")
                        circuit = remote
                        event("down")
                    elif remote != circuit:
                        raise ValueError("change")
                    elif established and state != 0:
                        established = False
                        due = 0
                        if not armed:
                            event("down")
                    elif state == 0 and not established:
                        if armed:
                            raise ValueError("sequence")
                        established = True
                        due = 0
                        event("up")
            if circuit is not None and time.monotonic() >= due:
                frame = hello(mac, circuit, established)
                if sock.send(frame) != len(frame):
                    raise ValueError("send")
                if measuring:
                    sent += 1
                due = time.monotonic() + 1
        raise ValueError("deadline")


if __name__ == "__main__":
    try:
        run()
    except ValueError as exc:
        code = str(exc)
        if code in {
            "namespace",
            "carrier",
            "interfaces",
            "address",
            "endpoint",
            "header",
            "length",
            "field",
            "handshake",
            "neighbor",
            "ethernet",
            "sequence",
            "initial",
            "change",
            "send",
            "deadline",
            "zero-hold",
            "unexpected-hello",
        }:
            print("ERROR " + code, flush=True)
        sys.exit(1)
    except (OSError, subprocess.SubprocessError):
        sys.exit(1)
