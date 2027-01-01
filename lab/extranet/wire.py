"""Private veth endpoints for one fixed two-router experiment.

Run only inside the two guests. Only RIPv2 updates, transit ARP and the
test echo pair can cross the pipe. No management packets or host interface.
"""

import os
import select
import socket
import struct
import sys
import time

EOS = "192.0.2.101"
FRR = "192.0.2.102"
LOCAL = "198.51.100.1"
REMOTE = "203.0.113.1"


def classify(frame, side):
    """Accept only the fixed source, destination, family and protocol per direction."""
    if side not in {"eos", "sonic"} or not 42 <= len(frame) <= 1514:
        return None
    src, dst = (EOS, FRR) if side == "eos" else (FRR, EOS)
    if frame[12:14] == b"\x08\x06":
        if (
            frame[14:20] == b"\x00\x01\x08\x00\x06\x04"
            and frame[20:22] in (b"\x00\x01", b"\x00\x02")
            and socket.inet_ntoa(frame[28:32]) == src
            and socket.inet_ntoa(frame[38:42]) == dst
        ):
            return "arp"
        return None
    if frame[12:15] != b"\x08\x00\x45" or int.from_bytes(frame[20:22], "big") & 0x3FFF:
        return None
    size = int.from_bytes(frame[16:18], "big")
    if not 28 <= size <= len(frame) - 14:
        return None
    pair = socket.inet_ntoa(frame[26:30]), socket.inet_ntoa(frame[30:34])
    if frame[23] == 1:
        request = side == "sonic"
        if pair == ((REMOTE, LOCAL) if request else (LOCAL, REMOTE)) and frame[34:36] == bytes(
            (8 if request else 0, 0)
        ):
            return "echo-request" if request else "echo-reply"
    if frame[23] == 17 and pair in ((src, "224.0.0.9"), (src, dst)):
        if (
            struct.unpack("!HHH", frame[34:40]) == (520, 520, size - 20)
            and frame[42:46] in (b"\1\2\0\0", b"\2\2\0\0")
            and 32 <= size <= 532
            and (size - 32) % 20 == 0
        ):
            return "rip"
    return None


def main(side):
    interface, other = {"eos": ("labdata0", "sonic"), "sonic": ("peer0", "eos")}[side]
    if not os.path.exists("/.dockerenv"):
        raise RuntimeError("Guest required")
    with socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(3)) as port:
        port.bind((interface, 0))
        port.setsockopt(263, 8, 1)  # SOL_PACKET, PACKET_AUXDATA
        print("ready", flush=True)
        deadline = time.monotonic() + 300
        pending = b""
        while time.monotonic() < deadline:
            readers, _, _ = select.select([0, port], [], [], 2)
            if port in readers:
                frame, aux, flags, meta = port.recvmsg(2048, 256)
                if meta[2] != socket.PACKET_OUTGOING and classify(frame, side):
                    status = [
                        struct.unpack_from("=I", v)[0]
                        for level, key, v in aux
                        if (level, key) == (263, 8)
                    ]
                    if flags & socket.MSG_CTRUNC or len(status) != 1:
                        raise ValueError("Missing checksum status")
                    # Carry TP_STATUS_CSUMNOTREADY across the pipe.
                    print(("1" if status[0] & 8 else "0") + frame.hex(), flush=True)
            if 0 in readers:
                data = os.read(0, 4096)
                if not data:
                    return
                pending += data
                while b"\n" in pending:
                    line, pending = pending.split(b"\n", 1)
                    frame = bytes.fromhex(line.decode("ascii"))
                    if not classify(frame, other) or port.send(frame) != len(frame):
                        raise ValueError("Unexpected frame")
                if len(pending) > 3028:
                    raise ValueError("Unterminated frame")
        raise TimeoutError("Link expired")


if __name__ == "__main__":
    main(sys.argv[1])
