"""Verify a filtered Catalyst 8000V edge capture without reading a serial log."""

from __future__ import annotations

import argparse
from pathlib import Path

from opennv_rosetta import ConfigError, check_device

from .replay import INPUT, OUTPUT

SOURCE = Path(__file__).with_name("edge.cfg")


def verify(capture: bytes) -> str:
    return verify_projection(
        capture, SOURCE, 24, ("link-status-defaults-and-event-delivery-review-required",)
    )


def verify_projection(capture: bytes, source: Path, count: int, reviews: tuple[str, ...]) -> str:
    if len(capture) > 4096 or not capture.isascii() or b"\r" in capture:
        raise ConfigError("Unexpected filtered capture encoding or length")
    lines = source.read_text(encoding="ascii").splitlines()
    commands = ["exit" if line == "!" else line.strip() for line in lines]
    header = "\n".join(
        [
            INPUT,
            "configure terminal",
            commands[0],  # hostname is set by the common boot sequence
            "no logging console",
            *commands[1:],
            "end",
            "terminal length 0",
            OUTPUT,
            "",
        ]
    ).encode("ascii")
    if not capture.startswith(header):
        raise ConfigError("Unexpected command order or missing readback heading")
    observed = capture[len(header) :].decode("ascii")
    # The two enable commands can be absent from show running-config.
    # Compare only the settings that the collector explicitly selects.
    expected = [line for line in lines if line not in {"!", " no shutdown"}]
    if len(expected) != count or sorted(observed.split("\n")) != sorted([*expected, ""]):
        raise ConfigError("Missing, unexpected or repeated edge setting")
    result = check_device("iosxe", "\n".join(expected) + "\n", readback=observed)
    if result.comparison not in {"identical", "equivalent-model"}:
        raise ConfigError("A setting moved to another interface, peer or policy")
    for side in (result.candidate, result.readback):
        if not side or not side.round_trip or side.unresolved or side.issues != reviews:
            raise ConfigError("Unexpected review findings in the edge projection")
    return observed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    parser.add_argument("--traffic", type=Path, help="Check packet observations from the same boot")
    args = parser.parse_args()
    try:
        with args.capture.open("rb") as source:
            capture = source.read(4097)
        verify(capture)
    except (OSError, ConfigError, ValueError):
        parser.exit(1, "Missing or invalid edge readback.\n")
    if args.traffic is None:
        print("24 selected settings matched. Port state, events and traffic need separate tests.")
        return
    from . import edge_peer

    try:
        with args.traffic.open("rb") as source:
            report = edge_peer.replay(source.read(4097), capture)
    except (OSError, ValueError, RecursionError):
        parser.exit(1, "Missing, invalid or mismatched traffic observations.\n")
    a, b = report["ports"]
    print(
        f"24 settings and 13 routed datagrams matched. The clients used public ports {a} and {b}."
    )
    print("TCP and UDP replies matched. No marked UDP traffic reached the LAN on port 8444.")


if __name__ == "__main__":
    main()
