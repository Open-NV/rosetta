"""Check a bounded, filtered RIP artifact without opening serial logs."""

from __future__ import annotations

import argparse
from pathlib import Path

from opennv_rosetta import ROOT, ConfigError, check_device, parse
from opennv_rosetta.render import normalized

from .replay import INPUT, OUTPUT

SOURCE = Path(__file__).with_name("rip.cfg")


def input_commands() -> list[str]:
    return [
        "configure terminal",
        *("exit" if row == "!" else row.strip() for row in SOURCE.read_text().splitlines()),
        "end",
    ]


def verify(capture: bytes) -> str:
    if not capture.isascii() or len(capture) > 4096:
        raise ConfigError("Unexpected capture size or encoding")
    commands = input_commands()
    header = "\n".join([INPUT, *commands, "terminal length 0", OUTPUT]) + "\n"
    if len(commands) != 25 or not capture.startswith(header.encode("ascii")):
        raise ConfigError("Wrong CLI input sequence")
    body = capture[len(header) :].decode("ascii")
    source = SOURCE.read_text(encoding="ascii")
    expected = [row for row in source.splitlines() if row.strip() not in {"!", "no shutdown"}]
    if (
        len(expected) != 19
        or sorted(body.splitlines()) != sorted(expected)
        or not body.endswith("\n")
        or "\r" in body
    ):
        raise ConfigError("Unrecognized running configuration projection")
    # Validate ancestry and scope after allowing native reordering. The two
    # explicit enable commands are not covered by this selection of lines.
    original = parse("iosxe", source)
    for interface in original[ROOT]["interfaces"]["interface"]:
        if interface["config"].pop("enabled") is not True:
            raise ConfigError("Unexpected administrative state")
    if normalized(original) != normalized(parse("iosxe", body)):
        raise ConfigError("Mismatched configuration scope")
    report = check_device("iosxe", source, readback=body)
    if (
        not report.candidate.passed
        or not report.readback.passed
        or report.comparison != "different"
    ):
        raise ConfigError("Unexpected full comparison")
    return body


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("capture", type=Path)
    args = cli.parse_args()
    try:
        with args.capture.open("rb") as stream:
            verify(stream.read(4097))
    except (OSError, ConfigError, ValueError):
        cli.exit(1, "Absent or invalid filtered RIP artifact.\n")
    print("25 inputs and 19 selected lines matched. Administrative state and exchange remain open.")


if __name__ == "__main__":
    main()
