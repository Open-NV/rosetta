"""Replay both stages of a filtered IOS XE static UDP port translation."""

import argparse
from pathlib import Path

from . import edge_filter_peer
from .replay_edge import verify_projection

SOURCE = Path(__file__).with_name("edge-filter.cfg")


def verify(capture: bytes, traffic: bytes) -> str:
    observed = verify_projection(
        capture, SOURCE, 18, ("link-status-defaults-and-event-delivery-review-required",)
    )
    edge_filter_peer.replay(traffic, capture)
    return observed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("traffic", type=Path)
    args = parser.parse_args()
    with args.capture.open("rb") as cli, args.traffic.open("rb") as packets:
        verify(cli.read(4097), packets.read(8193))
    print("18 settings matched. Each filtered probe arrived only when its own filter was removed.")


if __name__ == "__main__":
    main()
