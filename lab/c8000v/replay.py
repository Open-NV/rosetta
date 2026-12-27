"""Verify only the bounded, already sanitized full-mode artifact. Never read serial logs."""

from __future__ import annotations

import argparse
from pathlib import Path

from opennv_rosetta import ROOT, ConfigError, check_device, parse

TRIAL = Path(__file__).resolve().parents[2] / "fixtures/captures/iosxe/c8000v-trial-5"
INPUT = "Synthetic CLI input confirmed by IOS XE prompts:"
OUTPUT = "Allowlisted lines matched while streaming full show running-config output:"


def verify(capture: bytes) -> str:
    """Return the matched projection only when all commands and filtered rows agree."""
    if len(capture) > 2048 or not capture.isascii():
        raise ConfigError("Unexpected capture size or encoding")
    source = (TRIAL / "input.cfg").read_text(encoding="ascii")
    projected = (TRIAL / "running-readback.cfg").read_text(encoding="ascii")
    commands = ["configure terminal", *(s.strip() for s in source.splitlines()), "end"]
    expected = [INPUT, *commands, "terminal length 0", OUTPUT]
    header = ("\n".join(expected) + "\n").encode("ascii")
    if not capture.startswith(header) or len(commands) != 13:
        raise ConfigError("Unexpected command sequence")
    body = capture[len(header) :].decode("ascii")
    if body != projected or len(body.splitlines()) != 8:
        raise ConfigError("Different or incomplete target projection")
    intent = parse("iosxe", source)
    (port,) = intent[ROOT]["interfaces"]["interface"]
    if port["name"] != "Loopback101" or port["config"].pop("enabled") is not True:
        raise ConfigError("Unexpected candidate scope")
    if parse("iosxe", body) != intent:
        raise ConfigError("Observed projection differs from the target subset")
    report = check_device("iosxe", source, readback=body)
    if (
        not report.candidate.passed
        or not report.readback.passed
        or report.comparison != "different"
    ):
        raise ConfigError("Full comparison must retain the administrative state difference")
    return body


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path)
    args = parser.parse_args()
    try:
        with args.capture.open("rb") as stream:
            verify(stream.read(2049))
    except (OSError, ValueError, ConfigError):
        parser.exit(1, "Full-mode artifact unavailable or outside the verified scope.\n")
    print("13 inputs and 8 selected lines matched. Administrative state unverified.")


if __name__ == "__main__":
    main()
