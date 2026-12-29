"""Strict replay verifier for disposable IOS XE global BGP readback."""

from __future__ import annotations

import argparse
import re
from pathlib import Path

from opennv_rosetta import ROOT, ConfigError, parse, translate

INPUT = "Synthetic IOS XE BGP candidate:"
BASELINE = "Pre-configuration readback: no BGP process exists"
OUTPUT = "Allowlisted global BGP lines matched in final running-config:"
SOURCE = Path(__file__).with_name("bgp.cfg")
EXPECTED = [
    ("router", "router bgp 64512"),
    ("router", " bgp router-id 192.0.2.201"),
    ("router", " neighbor 192.0.2.11 remote-as 64513"),
    ("router", " neighbor 192.0.2.11 ttl-security hops 2"),
    ("router", " neighbor 192.0.2.12 remote-as 64513"),
    ("router", " neighbor 192.0.2.12 ttl-security hops 1"),
    ("router", " neighbor 192.0.2.12 default-originate"),
    ("router", " neighbor 192.0.2.13 remote-as 64513"),
    ("router", " neighbor 192.0.2.13 ttl-security hops 254"),
    ("router", " neighbor 192.0.2.13 soft-reconfiguration inbound"),
]


def _candidate_commands() -> list[str]:
    commands = SOURCE.read_text(encoding="ascii").splitlines()
    if commands != [line for _, line in EXPECTED]:
        raise ConfigError("Fixed BGP candidate changed")
    return ["configure terminal", *(row.strip() for row in commands), "end"]


def verify(capture: bytes) -> str:
    """Require the exact readback projection and replay its typed IOS XE model."""
    if (
        not capture.isascii()
        or len(capture) > 4096
        or not capture.endswith(b"\n")
        or any(b < 32 and b not in (9, 10) or b == 127 for b in capture)
    ):
        raise ConfigError("Unexpected BGP capture size, encoding, or line endings")
    lines = capture.decode("ascii").splitlines()
    header = [INPUT, *_candidate_commands(), BASELINE, OUTPUT]
    if lines[: len(header)] != header:
        raise ConfigError("Unexpected BGP candidate or capture markers")

    observed: list[tuple[str, str]] = []
    for record in lines[len(header) :]:
        block, separator, line = record.partition("\t")
        if (
            not separator
            or block != "router"
            or not line
            or not line.isprintable()
            or line != line.rstrip()
        ):
            raise ConfigError("Malformed BGP readback projection")
        observed.append((block, line))
    if sorted(observed) != sorted(EXPECTED):
        raise ConfigError("Unexpected BGP running-config projection")
    if not observed or observed[0] != EXPECTED[0]:
        raise ConfigError("BGP neighbor settings precede their process")

    parent_count = sum(line == "router bgp 64512" for _, line in observed)
    if parent_count != 1 or any(
        not line.startswith(" ") and line != "router bgp 64512" for _, line in observed
    ):
        raise ConfigError("Unexpected BGP process boundary")

    native = "\n".join(line for _, line in observed) + "\n"
    model = parse("iosxe", native)
    device = model[ROOT]
    bgp = device["routing"]["bgp"]
    if (
        set(device) != {"routing"}
        or set(device["routing"]) != {"bgp"}
        or set(bgp) != {"config", "neighbor"}
        or bgp["config"] != {"local-as": 64512, "router-id": "192.0.2.201"}
    ):
        raise ConfigError("BGP process identity mismatch")
    peers = {peer["address"]: peer["config"] for peer in bgp["neighbor"]}
    if set(peers) != {"192.0.2.11", "192.0.2.12", "192.0.2.13"}:
        raise ConfigError("BGP peer set mismatch")
    required_controls = {
        "192.0.2.11": {"profile": "iosxe", "ttl-security-hops": 2},
        "192.0.2.12": {
            "profile": "iosxe",
            "ttl-security-hops": 1,
            "default-originate": True,
        },
        "192.0.2.13": {
            "profile": "iosxe",
            "ttl-security-hops": 254,
            "soft-reconfiguration-inbound": True,
        },
    }
    for address, required in required_controls.items():
        peer = peers[address]
        if set(peer) != {"remote-as", "peer-controls"}:
            raise ConfigError("Unexpected BGP peer fields")
        if peer["remote-as"] != 64513 or peer["peer-controls"] != required:
            raise ConfigError("BGP peer control mismatch")
    if parse("iosxe", translate("iosxe", model)) != model:
        raise ConfigError("BGP typed round trip mismatch")
    return native


def verify_status(raw: bytes) -> str:
    if not raw.isascii() or not raw.endswith(b"\n") or raw.count(b"\n") != 1:
        raise ConfigError("Invalid BGP result status")
    status = raw.decode("ascii")[:-1]
    if status == "complete":
        return status
    if re.fullmatch(r"timeout (?:readback-(?:pre|post)|command-(?:[1-9]|1[01]))", status):
        return status
    if re.fullmatch(
        r"rejected (?:[1-9]|1[01]) (?:invalid-input|incomplete-command|ambiguous-command|command-error)",
        status,
    ):
        return status
    categories = {
        "candidate-not-fixed",
        "control-sequence",
        "cli-error",
        "duplicate-query-echo",
        "missing-query-echo",
        "preexisting-bgp",
        "sent-command-sequence",
        "unexpected-process",
        "malformed-or-unexpected-process",
        "unscoped-process-child",
        "duplicate-setting",
        "unexpected-setting",
        "unexpected-running-config-line",
        "incomplete-bgp-block",
        "unexpected-framing",
        "unexpected-hostname",
        "incomplete-framing",
    }
    if (
        status.startswith("readback-mismatch ")
        and status.removeprefix("readback-mismatch ") in categories
    ):
        return status
    raise ConfigError("Unknown BGP result category")


def main() -> int:
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("capture", nargs="?", type=Path)
    cli.add_argument("--status", type=Path, metavar="FILE")
    args = cli.parse_args()
    if (args.status is None) == (args.capture is None):
        cli.error("supply exactly one capture path or --status FILE")
    try:
        if args.status is not None:
            verify_status(args.status.read_bytes())
        else:
            verify(args.capture.read_bytes())
    except (OSError, ConfigError, KeyError, TypeError, ValueError):
        cli.exit(1, "Absent or invalid independent IOS XE BGP artifact.\n")
    print("Verified IOS XE BGP status." if args.status else "Verified IOS XE BGP readback.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
