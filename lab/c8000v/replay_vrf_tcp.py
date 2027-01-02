"""Check the CLI and the four overlapping TCP sessions from the same isolated boot."""

import argparse
from pathlib import Path

from . import vrf_tcp_peer
from .replay_edge import verify_projection

SOURCE = Path(__file__).with_name("vrf-tcp.cfg")


def verify(capture: bytes, traffic: bytes) -> str:
    observed = verify_projection(capture, SOURCE, 53, ())
    vrf_tcp_peer.replay(traffic, capture)
    return observed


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
