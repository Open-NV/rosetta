"""Capture routed ICMPv6 and a first UDP exchange with a fresh on-link address."""

import json
import select
import struct
import subprocess
import sys
import time
from contextlib import ExitStack
from ipaddress import IPv6Address
from pathlib import Path

# Each request, reply and error is a separate transit packet.
CASES = (
    ("echo-request", 128, 0),
    ("echo-reply", 129, 0),
    ("packet-too-big", 2, 0),
    ("port-unreachable", 1, 4),
    ("address-unreachable", 1, 3),
    ("udp-permitted", 0, 5300),
    ("udp-denied", 0, 5299),
)
SOURCE = IPv6Address("2001:db8:1::53").packed
WARM = IPv6Address("2001:db8:2::10").packed
REPEATS = 3
PHASES = ("unbound", "restricted", "neighbors", "removed", "explicit-deny", "reapplied", "detached")


def packet(destination, kind, code, marker, limit, checksum):
    """Build the exact IPv6 packet expected on either side of the routed link."""
    if kind:
        proto = 58
        field = 1400 if kind == 2 else 0
        data = struct.pack("!BBHI", kind, code, 0, field)
        if kind < 128:
            # Quote an IPv6 datagram in the opposite direction.
            data += struct.pack(
                "!IHBB16s16s", 6 << 28, 8 + len(marker), 17, 64, destination, SOURCE
            )
            udp = struct.pack("!HHHH", 42000, 42001, 8 + len(marker), 0)
            pseudo = destination + SOURCE + struct.pack("!II", 8 + len(marker), 17)
            data += udp[:6] + struct.pack("!H", checksum(pseudo + udp + marker) or 65535)
        offset = 2
    else:
        proto = 17
        data = struct.pack("!HHHH", 41000, code, 8 + len(marker), 0)
        offset = 6
    data += marker
    pseudo = SOURCE + destination + struct.pack("!II", len(data), proto)
    value = struct.pack("!H", checksum(pseudo + data) or 65535)
    header = struct.pack("!IHBB16s16s", 6 << 28, len(data), proto, limit, SOURCE, destination)
    return b"\x86\xdd" + header + data[:offset] + value + data[offset + 2 :]


def run(stage):
    if stage not in range(len(PHASES)):
        raise ValueError("unknown phase")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import acl_frames
    import traffic

    fresh = IPv6Address(f"2001:db8:2::{20 + stage}")
    with ExitStack() as stack:
        links, macs = traffic.open_links(stack)
        gateway = acl_frames.resolve(links[2], macs[2], acl_frames.PORTS[1])
        outgoing = acl_frames.resolve(links[1], macs[1], acl_frames.PORTS[0])
        subprocess.run(
            ["ip", "-6", "addr", "add", f"{fresh}/64", "dev", "labdata0", "nodad"],
            check=True,
            timeout=5,
        )
        expected, seen = {}, set()
        counts = {name: 0 for name, _, _ in CASES}
        counts["new-neighbor"] = 0
        solicitations = duplicates = 0

        def collect(duration):
            nonlocal duplicates, solicitations
            end = time.monotonic() + duration
            while (left := end - time.monotonic()) > 0 and select.select([links[1]], [], [], left)[
                0
            ]:
                frame = links[1].recv(65536)
                if frame in expected:
                    if frame in seen:
                        duplicates += 1
                    else:
                        seen.add(frame)
                        counts[expected[frame]] += 1
                if (
                    frame[6:12] == outgoing
                    and frame[12:14] == b"\x86\xdd"
                    and frame[20:22] == b"\x3a\xff"
                    and frame[54:56] == b"\x87\x00"
                    and frame[62:78] == fresh.packed
                ):
                    solicitations += 1

        for repeat in range(REPEATS):
            for index, (name, kind, code) in enumerate((*CASES, ("new-neighbor", 0, 5300))):
                dst = fresh.packed if name == "new-neighbor" else WARM
                marker = b"OpenNV-Rosetta-ICMP6" + bytes([stage, repeat, index])
                args = (dst, kind, code, marker)
                returned = macs[1] + outgoing + packet(*args, 63, traffic.checksum)
                expected[returned] = name
                links[2].send(gateway + macs[2] + packet(*args, 64, traffic.checksum))
            collect(0.7)
        collect(1.2)
        drops = sum(struct.unpack("II", links[i].getsockopt(263, 6, 8))[1] for i in (1, 2))
        return dict(
            counts=counts,
            duplicates=duplicates,
            drops=drops,
            fresh=str(fresh),
            solicitations=solicitations,
        )


if __name__ == "__main__":
    print(json.dumps(run(int(sys.argv[1]))))
