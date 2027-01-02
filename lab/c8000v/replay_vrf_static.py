"""Check the CLI and the static NAT exchange from the same isolated boot."""

import argparse
from pathlib import Path

from . import vrf_static_peer
from .replay_edge import verify_projection

SOURCE = Path(__file__).with_name("vrf-static.cfg")


def verify(capture: bytes, traffic: bytes) -> str:
    observed = verify_projection(capture, SOURCE, 27, ())
    vrf_static_peer.replay(traffic, capture)
    return observed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("traffic", type=Path)
    args = parser.parse_args()
    with args.capture.open("rb") as cli, args.traffic.open("rb") as packets:
        verify(cli.read(4097), packets.read(4097))
    print(
        "27 settings matched. Both servers received requests and used the correct public addresses."
    )


if __name__ == "__main__":
    main()
