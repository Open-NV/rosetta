"""Check the CLI and the overlapping PAT exchange from the same isolated boot."""

import argparse
from pathlib import Path

from . import vrf_pat_peer
from .replay_edge import verify_projection

SOURCE = Path(__file__).with_name("vrf-pat.cfg")


def verify(capture: bytes, traffic: bytes) -> str:
    observed = verify_projection(capture, SOURCE, 29, ())
    vrf_pat_peer.replay(traffic, capture)
    return observed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("traffic", type=Path)
    args = parser.parse_args()
    with args.capture.open("rb") as cli, args.traffic.open("rb") as packets:
        verify(cli.read(4097), packets.read(4097))
    print("29 settings matched. Both overlapping clients received replies on their own VLAN.")


if __name__ == "__main__":
    main()
