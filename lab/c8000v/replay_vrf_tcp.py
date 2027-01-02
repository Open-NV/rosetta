"""Check the CLI and the four overlapping TCP sessions from the same isolated boot."""

import argparse
from pathlib import Path

from . import vrf_tcp_peer
from .replay import OUTPUT
from .replay_edge import verify_projection

SOURCE = Path(__file__).with_name("vrf-tcp.cfg")


def verify(capture: bytes, traffic: bytes) -> str:
    # Only the two known pool masks in show running-config may change spelling.
    # Keep the command stream, saved output and packet binding byte-exact.
    sent, marker, observed = capture.partition((OUTPUT + "\n").encode("ascii"))
    comparable = observed
    for line in SOURCE.read_bytes().splitlines():
        if line.startswith(b"ip nat pool "):
            alias = line.replace(b"netmask 255.255.255.0", b"prefix-length 24")
            comparable = comparable.replace(alias + b"\n", line + b"\n")
    verify_projection(sent + marker + comparable, SOURCE, 53, ())
    vrf_tcp_peer.replay(traffic, capture)
    return observed.decode("ascii")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("traffic", type=Path)
    args = parser.parse_args()
    with args.capture.open("rb") as cli, args.traffic.open("rb") as packets:
        verify(cli.read(4097), packets.read(vrf_tcp_peer.MAX_REPORT + 1))
    print("53 settings and 36 TCP segments matched across four isolated customer VLANs.")


if __name__ == "__main__":
    main()
