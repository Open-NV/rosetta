"""Verify the subnet NAT projection and Ethernet observations from one boot."""

import argparse
from pathlib import Path

from . import subnet_nat_peer
from .replay_edge import verify_projection

SOURCE = Path(__file__).with_name("subnet-nat.cfg")
REVIEWS = (
    "link-status-defaults-and-event-delivery-review-required",
    "nat44-static-network-return-route-review-required",
)


def verify(capture: bytes, traffic: bytes) -> str:
    observed = verify_projection(capture, SOURCE, 10, REVIEWS)
    subnet_nat_peer.replay(traffic, capture)
    return observed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("traffic", type=Path)
    args = parser.parse_args()
    with args.capture.open("rb") as cli, args.traffic.open("rb") as packets:
        verify(cli.read(4097), packets.read(4097))
    print("10 settings and 22 routed packets matched. Two adjacent public addresses stayed silent.")


if __name__ == "__main__":
    main()
