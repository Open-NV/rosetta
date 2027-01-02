"""Verify the IOS XE configuration, selected default routes and both Ethernet exits."""

import argparse
from pathlib import Path

from . import dual_wan_peer as peer
from .replay_edge import verify_projection

SOURCE = Path(__file__).with_name("dual-wan.cfg")
REVIEWS = (
    "link-status-defaults-and-event-delivery-review-required",
    "nat44-route-map-selection-and-return-path-review-required",
)


def verify(capture: bytes, traffic: bytes) -> str:
    observed = verify_projection(capture, SOURCE, 24, REVIEWS)
    peer.replay(traffic, capture)
    return observed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("traffic", type=Path)
    args = parser.parse_args()
    with args.capture.open("rb") as cli, args.traffic.open("rb") as packets:
        capture, traffic = cli.read(4097), packets.read(peer.MAX_REPORT + 1)
    verify(capture, traffic)
    print("24 settings matched. New UDP traffic used primary, backup and restored primary.")
    for phase in peer.replay(traffic, capture)["phases"]:
        for row in phase["exchanges"]:
            if row["kind"] == "existing":
                print(
                    phase["name"],
                    f"client-port={45000 + row['session']}",
                    "exit="
                    + {peer.PRIMARY: "primary", peer.BACKUP: "backup", None: "none"}[
                        row.get("exit")
                    ],
                    f"source={row['address']}:{row['port']}" if "address" in row else "source=none",
                    row["result"],
                )


if __name__ == "__main__":
    main()
