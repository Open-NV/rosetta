"""Check the mixed static NAT and interface overload capture."""

import argparse
from pathlib import Path

from . import vrf_mixed_peer
from .replay_edge import verify_projection

SOURCE = Path(__file__).with_name("vrf-mixed.cfg")


def verify(capture: bytes, traffic: bytes) -> str:
    observed = verify_projection(capture, SOURCE, 31, ())
    vrf_mixed_peer.replay(traffic, capture)
    return observed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("traffic", type=Path)
    args = parser.parse_args()
    with args.capture.open("rb") as cli, args.traffic.open("rb") as packets:
        verify(cli.read(4097), packets.read(4097))
    print("31 settings matched. Per-VRF static NAT and interface overload passed.")


if __name__ == "__main__":
    main()
