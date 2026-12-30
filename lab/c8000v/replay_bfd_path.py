"""Verify the fixed static BFD configuration projection and forwarding series."""

import argparse
import hashlib
import sys
from pathlib import Path

from opennv_rosetta import ROOT, parse, translate

from . import bfd_path

SOURCE = Path(__file__).with_name("bfd-static.cfg")
DIGEST = "59973ad4c603a05d31b65566459b52346cbe8b47ba440013b68b92160060a75d"
MARKER = "ROSETTA-C8000V BFD path v1"


def selected_frames(raw):
    """Return rows indexed by original command (including two shutdown controls)."""
    if hashlib.sha256(SOURCE.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("changed-input")
    commands = [s for s in SOURCE.read_text(encoding="ascii").splitlines() if s != "!"]
    commands.extend([" shutdown", " shutdown"])
    if not raw.isascii() or len(raw) > 512 or not raw.endswith(b"\n"):
        raise ValueError("invalid-framing")
    marker, *lines = raw.decode("ascii").removesuffix("\n").split("\n")
    if marker != MARKER or len(lines) != len(commands):
        raise ValueError("invalid-projection")
    samples = [[], [], []]
    for i, (line, command) in enumerate(zip(lines, commands, strict=True), 1):
        key, *flags = line.split("|")
        if (
            key != str(i)
            or len(flags) != 3
            or not set(flags)
            <= ({"0", "1", "2"} if command.startswith("ip route ") else {"0", "1"})
        ):
            raise ValueError("invalid-code")
        if command.startswith("interface ") and flags != ["1"] * 3:
            raise ValueError("missing-anchor")
        for sample, flag in zip(samples, flags, strict=True):
            sample.append(
                None
                if flag == "0"
                else command.replace("GigabitEthernet1", "GigabitEthernet 1")
                if flag == "2"
                else command
            )
    for sample in samples:
        if (sample[5] and sample[14]) or (sample[9] and sample[15]):
            raise ValueError("conflicting-port-state")
    return samples


def verify(raw):
    base, one, two = selected_frames(raw)
    if any(line and not line.startswith("interface ") and line != " shutdown" for line in base):
        raise ValueError("unexpected-initial-setting")
    intended = parse("iosxe", SOURCE.read_text(encoding="ascii"))
    for port in intended[ROOT]["interfaces"]["interface"]:
        if port["config"].pop("enabled") is not True:
            raise ValueError("expected-explicit-activation")
    readings = []
    for sample in (one, two):
        if (
            sample[14]
            or sample[15]
            or any(value is None for i, value in enumerate(sample[:14]) if i not in {5, 9})
        ):
            raise ValueError("missing-selected-configuration")
        text = "\n".join(value for i, value in enumerate(sample[:14]) if i not in {5, 9}) + "\n"
        actual = parse("iosxe", text)
        if actual != intended or parse("iosxe", translate("iosxe", actual)) != actual:
            raise ValueError("different-readback")
        readings.append(text)
    return tuple(readings)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    args = cli.parse_args()
    try:
        verify((args.folder / "bfd-path.txt").read_bytes())
        bfd_path.verify(bfd_path.load_report(args.folder / "bfd-path.json"))
    except (ValueError, OSError):
        print(
            "Static BFD projections or peer observations incomplete or mismatched.", file=sys.stderr
        )
        return 1
    print("Validated static BFD projections and peer observations.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
