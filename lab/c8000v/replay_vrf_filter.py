"""Replay the original IOS XE readback and all three WAN filter states."""

import argparse
from pathlib import Path

from . import vrf_mixed_peer
from .replay_edge import verify_projection

SOURCE = Path(__file__).with_name("vrf-filter.cfg")


def verify(capture: bytes, traffic: bytes) -> str:
    observed = verify_projection(capture, SOURCE, 35, ())
    vrf_mixed_peer.replay_filter(traffic, capture)
    return observed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("traffic", type=Path)
    args = parser.parse_args()
    with args.capture.open("rb") as cli, args.traffic.open("rb") as packets:
        verify(cli.read(4097), packets.read(16385))
    print("35 settings matched. Both excluded hosts reached the WAN only with its filter removed.")


if __name__ == "__main__":
    main()
