"""Verify one isolated IOS XE configuration and its active, idle and resumed UDP flows."""

import argparse
from pathlib import Path

from . import vrf_idle_peer as peer
from .replay_edge import verify_projection

SOURCE = Path(__file__).with_name("vrf-idle.cfg")


def verify(capture: bytes, traffic: bytes) -> str:
    observed = verify_projection(capture, SOURCE, 36, ())
    peer.replay(traffic, capture)
    return observed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("traffic", type=Path)
    args = parser.parse_args()
    with args.capture.open("rb") as cli, args.traffic.open("rb") as packets:
        verify(cli.read(4097), packets.read(peer.MAX_REPORT + 1))
    print(
        "36 settings matched. Only the active flow received replies after idle. Both clients resumed."
    )


if __name__ == "__main__":
    main()
