"""Verify the strict independent C8000V IKEv2 policy capture or rejection."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from opennv_rosetta import ConfigError, parse, translate

EXPECTED = [
    "crypto ikev2 proposal LAB-IKE-VERIFY",
    " encryption aes-cbc-256",
    " integrity sha256",
    " group 14",
    "crypto ikev2 policy LAB-IKE-POLICY-VERIFY",
    " proposal LAB-IKE-VERIFY",
]
INPUT = "Synthetic CLI input confirmed by IOS XE prompts:"
OUTPUT = "Allowlisted lines matched while streaming full show running-config output:"
COMMANDS = [
    "configure terminal",
    "hostname ROSETTA-C8000V",
    *[line.strip() for line in EXPECTED[:4]],
    "exit",
    *[line.strip() for line in EXPECTED[4:]],
    "exit",
    "end",
    "terminal length 0",
]
STATUS = re.compile(
    rb"(?:complete|rejected [1-9] (?:invalid-input|incomplete-command|ambiguous-command|command-error)|"
    rb"readback-mismatch (?:control-sequence|data-after-end|cli-error-or-pagination|incomplete-target-block|"
    rb"missing-target-block|unexpected-target-child|duplicate-target-block|missing-end-marker|unterminated-banner))\n"
)


def verify_status(raw):
    if not STATUS.fullmatch(raw):
        raise ConfigError("Unrecognized IKEv2 result metadata")


def verify(raw):
    header = ("\n".join([INPUT, *COMMANDS, OUTPUT]) + "\n").encode("ascii")
    if not raw.startswith(header) or not raw.endswith(b"\n") or not raw.isascii():
        raise ConfigError("Unrecognized independent IKEv2 projection")
    body = raw[len(header) :].decode("ascii")
    if sorted(body[:-1].split("\n")) != sorted(EXPECTED):
        raise ConfigError("Unexpected IKEv2 readback fields")
    candidate = parse("iosxe", "\n".join(EXPECTED) + "\n")
    if (
        parse("iosxe", body) != candidate
        or parse("iosxe", translate("iosxe", candidate)) != candidate
    ):
        raise ConfigError("Independent IKEv2 model mismatch")
    return body


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--status", action="store_true")
    cli.add_argument("path", type=Path)
    args = cli.parse_args()
    try:
        with args.path.open("rb") as stream:
            raw = stream.read(4097)
        if args.status:
            verify_status(raw)
        else:
            verify(raw)
    except (OSError, ConfigError, ValueError):
        cli.exit(1, "Absent or invalid independent IKEv2 artifact.\n")
    print("Independent IKEv2 sanitized artifact verified.")


if __name__ == "__main__":
    main()
