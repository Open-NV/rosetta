"""Strict verifier for sanitized IOS XE BGP tuning, FlexVPN pool and app-hosting observations."""

from __future__ import annotations

import re
from pathlib import Path

from opennv_rosetta import ConfigError

SOURCE = Path(__file__).with_name("bgp-tuning.cfg")
HEADER = "Synthetic IOS XE BGP tuning candidate:"
COMMAND_RESULTS = "Individual command acceptance results:"
READBACK_RESULTS = "Individual canonical readback results:"
EXPECTED = [
    "router bgp 64512",
    " bgp router-id 192.0.2.201",
    " timers bgp 30 90 45",
    " bgp graceful-restart",
    " bgp graceful-restart restart-time 130",
    " bgp graceful-restart stalepath-time 350",
    " neighbor 192.0.2.11 remote-as 64513",
    " neighbor 192.0.2.11 timers 15 45",
]
LIMITS_HEADER = "Synthetic IOS XE BGP prefix limits candidate:"
LIMITS_EXPECTED = [
    "router bgp 64512",
    " bgp router-id 192.0.2.201",
    " neighbor 192.0.2.11 remote-as 64513",
    " neighbor 192.0.2.11 maximum-prefix 100",
    " neighbor 192.0.2.12 remote-as 64513",
    " neighbor 192.0.2.12 maximum-prefix 110 70",
    " neighbor 192.0.2.13 remote-as 64513",
    " neighbor 192.0.2.13 maximum-prefix 120 warning-only",
    " neighbor 192.0.2.14 remote-as 64513",
    " neighbor 192.0.2.14 maximum-prefix 130 85 warning-only",
    " neighbor 192.0.2.15 remote-as 64513",
    " neighbor 192.0.2.15 maximum-prefix 140 restart 8",
    " neighbor 192.0.2.16 remote-as 64513",
    " neighbor 192.0.2.16 maximum-prefix 150 65 restart 9",
    " neighbor 192.0.2.17 remote-as 64513",
    " neighbor 192.0.2.17 maximum-prefix 160 discard-extra",
    " neighbor 192.0.2.18 remote-as 64513",
    " neighbor 192.0.2.18 maximum-prefix 170 80 discard-extra",
    " neighbor 192.0.2.19 remote-as 64513",
    " neighbor 192.0.2.19 maximum-prefix 180 75",
]
LIMITDEFAULTS_HEADER = "Synthetic IOS XE BGP prefix default serialization candidate:"
LIMITDEFAULTS_EXPECTED = [
    "router bgp 64512",
    " bgp router-id 192.0.2.201",
    " neighbor 192.0.2.19 remote-as 64513",
    " neighbor 192.0.2.19 maximum-prefix 180 75",
    " neighbor 192.0.2.20 remote-as 64513",
    " neighbor 192.0.2.20 maximum-prefix 180",
    " neighbor 192.0.2.21 remote-as 64513",
    " neighbor 192.0.2.21 maximum-prefix 190 75 warning-only",
    " neighbor 192.0.2.22 remote-as 64513",
    " neighbor 192.0.2.22 maximum-prefix 200 85 restart 7",
    " neighbor 192.0.2.23 remote-as 64513",
    " neighbor 192.0.2.23 maximum-prefix 210 75 discard-extra",
]
FLEX_EXPECTED = [
    "ip local pool LAB-RA 192.0.2.65 192.0.2.110",
    "ipv6 local pool LAB-V6 2001:db8:400::/56 64",
    "crypto ikev2 authorization policy LAB-REMOTE",
    " pool LAB-RA",
    " ipv6 pool LAB-V6",
]
FLEX_HEADER = "Synthetic IOS XE FlexVPN pools candidate:"
HOSTING_EXPECTED = [
    "app-hosting appid LAB-APP",
    " app-vnic management guest-interface 0",
]
HOSTING_HEADER = "Synthetic IOS XE app-hosting management candidate:"
COMMAND_STATES = {
    "accepted",
    "rejected-invalid-input",
    "rejected-incomplete-command",
    "rejected-ambiguous-command",
    "rejected-command-error",
}
HOSTING_STATES = COMMAND_STATES | {"unconfirmed-global", "unconfirmed-submode"}
READBACK_STATES = {"matched", "not-present", "duplicate", "unavailable"}
DEFAULT_SPELLINGS = {"implicit-default", "explicit-default"}
CONTROL_SPELLING = {"alternate-threshold"}


def _fixed_candidate(source: Path, expected: list[str]) -> list[str]:
    try:
        raw = source.read_bytes()
    except OSError:
        raise ConfigError("Fixed candidate is absent") from None
    if raw != ("\n".join(expected) + "\n").encode("ascii"):
        raise ConfigError("Fixed candidate changed")
    return expected


def verify_status(raw: bytes) -> str:
    if raw == b"complete\n":
        return "complete"
    raise ConfigError("Invalid fixed candidate result status")


def verify(capture: bytes, *, mode: str = "tuning") -> dict[str, list[str]]:
    """Validate the complete allowlisted artifact without raw console content."""
    if mode == "limitdefaults":
        header = LIMITDEFAULTS_HEADER
        expected = _fixed_candidate(
            SOURCE.with_name("bgp-limitdefaults.cfg"), LIMITDEFAULTS_EXPECTED
        )
    elif mode == "limits":
        header = LIMITS_HEADER
        expected = _fixed_candidate(SOURCE.with_name("bgp-limits.cfg"), LIMITS_EXPECTED)
    elif mode == "flex":
        header = FLEX_HEADER
        expected = _fixed_candidate(SOURCE.with_name("flex.cfg"), FLEX_EXPECTED)
    elif mode == "hosting":
        header = HOSTING_HEADER
        expected = _fixed_candidate(SOURCE.with_name("hosting.cfg"), HOSTING_EXPECTED)
    elif mode == "tuning":
        header = HEADER
        expected = _fixed_candidate(SOURCE, EXPECTED)
    else:
        raise ConfigError("Unknown IOS XE candidate")
    if (
        not capture.isascii()
        or len(capture) > 4096
        or not capture.endswith(b"\n")
        or any(byte < 32 and byte not in (9, 10) or byte == 127 for byte in capture)
    ):
        raise ConfigError("Unexpected fixed candidate capture encoding or size")
    lines = capture.decode("ascii").splitlines()
    candidate_end = 1 + len(expected)
    result_end = candidate_end + 1 + len(expected)
    readback_end = result_end + 1 + len(expected)
    if (
        len(lines) != readback_end
        or lines[0] != header
        or lines[1:candidate_end] != expected
        or lines[candidate_end] != COMMAND_RESULTS
        or lines[result_end] != READBACK_RESULTS
    ):
        raise ConfigError("Unexpected fixed candidate artifact structure")
    commands = []
    for index, line in enumerate(lines[candidate_end + 1 : result_end], start=1):
        match = re.fullmatch(rf"command {index} ([a-z-]+)", line)
        allowed = HOSTING_STATES if mode == "hosting" else COMMAND_STATES
        if mode in {"limits", "limitdefaults"} and " maximum-prefix " not in expected[index - 1]:
            allowed = {"accepted"}
        if mode == "hosting" and index == 2 and commands[0] != "accepted":
            allowed = {
                "skipped-parent-rejected"
                if commands[0].startswith("rejected-")
                else "skipped-parent-unconfirmed"
            }
        if not match or match[1] not in allowed:
            raise ConfigError("Invalid fixed candidate command result")
        commands.append(match[1])
    readbacks = []
    for index, line in enumerate(lines[result_end + 1 : readback_end], start=1):
        match = re.fullmatch(rf"readback {index} ([a-z-]+)", line)
        states = READBACK_STATES
        if mode == "limitdefaults" and " maximum-prefix " in expected[index - 1]:
            forms = CONTROL_SPELLING if " 85 restart " in expected[index - 1] else DEFAULT_SPELLINGS
            states = (READBACK_STATES - {"matched"}) | forms
        if not match or match[1] not in states:
            raise ConfigError("Invalid fixed candidate readback result")
        readbacks.append(match[1])
    return {"commands": commands, "readbacks": readbacks}


if __name__ == "__main__":
    import argparse
    import sys

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mode", choices=("tuning", "flex", "hosting", "limits", "limitdefaults"), default="tuning"
    )
    parser.add_argument("capture", type=Path)
    parser.add_argument("--status", type=Path, required=True)
    args = parser.parse_args()
    try:
        status = verify_status(args.status.read_bytes())
        evidence = verify(args.capture.read_bytes(), mode=args.mode)
    except (OSError, ConfigError, ValueError):
        print("Absent or invalid IOS XE fixed candidate artifact.", file=sys.stderr)
        raise SystemExit(1) from None
    print(
        f"Verified {args.mode} trial: {status}; "
        f"{sum(value == 'accepted' for value in evidence['commands'])}/{len(evidence['commands'])} commands accepted; "
        f"{sum(value in {'matched'} | DEFAULT_SPELLINGS | CONTROL_SPELLING for value in evidence['readbacks'])}/{len(evidence['commands'])} settings recognized."
    )
