#!/usr/bin/env python3
"""Replay the bounded IPv6 candidate, configuration readback and route evidence."""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from lab.eos.ipv6.invoke import make_report  # noqa: E402
from lab.eos.ipv6.session import (  # noqa: E402
    ALLOWED_IN,
    ALLOWED_OUT,
    DENIED_OUT,
    EXPECTED,
    PEER_IP,
    STEPS,
    WITHDRAW_STEPS,
)
from opennv_rosetta import ROOT, parse, translate  # noqa: E402
from opennv_rosetta.references import check_references  # noqa: E402


def replay_candidate(candidate: list[str]) -> None:
    """Reconstruct EOS configuration hierarchy from the fixed CLI mode transitions."""
    if len(candidate) != len(STEPS):
        raise ValueError("candidate length does not match its mode transitions")
    allowed_port = {"interface Ethernet1", "interface Ethernet1/1"}
    depth = {"global": 0, "interface": 1, "ipv6-pfx": 1, "route-map": 1, "bgp": 1, "bgp-af": 2}
    mode = "global"
    native_lines = []
    for actual, (expected, next_mode) in zip(candidate, STEPS, strict=True):
        if actual != expected and not (
            expected == "interface Ethernet1" and actual in allowed_port
        ):
            raise ValueError("candidate command outside the approved mode transitions")
        if actual not in {"exit", "end"}:
            native_lines.append(" " * depth[mode] + actual)
        mode = next_mode
    model = parse("eos", "\n".join(native_lines) + "\n")
    if check_references(model) or parse("eos", translate("eos", model)) != model:
        raise ValueError("EOS candidate did not round trip with resolved policy references")
    device = model[ROOT]
    bgp = device["routing"]["bgp"]
    if bgp["neighbor"] != [{"address": PEER_IP, "config": {"remote-as": 64513}}]:
        raise ValueError("EOS candidate did not preserve the IPv6 transport peer")
    if bgp["afi-safi"] != [
        {
            "name": "ipv6-unicast",
            "peer": [
                {
                    "address": PEER_IP,
                    "config": {
                        "activate": True,
                        "route-map-in": "LAB-V6-IN",
                        "route-map-out": "LAB-V6-OUT",
                    },
                }
            ],
            "network": [ALLOWED_OUT, DENIED_OUT],
        }
    ]:
        raise ValueError("EOS candidate did not preserve the IPv6 AF and directional policy")
    routing_policy = device["routing-policy"]
    if routing_policy["prefix-list"] != [
        {
            "name": name,
            "family": "ipv6",
            "rule": [{"sequence": 10, "action": "permit", "prefix": prefix}],
        }
        for name, prefix in (("LAB-V6-IN", ALLOWED_IN), ("LAB-V6-OUT", ALLOWED_OUT))
    ]:
        raise ValueError("EOS candidate did not preserve the intended IPv6 prefix allowlists")


def validate_capture(root: Path) -> None:
    candidate = (root / "candidate.txt").read_text().splitlines()
    verified = (root / "verified-lines.txt").read_text().splitlines()
    withdrawal = (root / "withdraw-candidate.txt").read_text().splitlines()
    for port in ("interface Ethernet1", "interface Ethernet1/1"):
        expected_commands = [
            port if command == "interface Ethernet1" else command for command, _ in STEPS
        ]
        expected_readback = {port if line == "interface Ethernet1" else line for line in EXPECTED}
        if candidate == expected_commands and verified == sorted(expected_readback):
            break
    else:
        raise ValueError("candidate or verified configuration was outside its exact allowlist")
    replay_candidate(candidate)
    if withdrawal != [command for command, _ in WITHDRAW_STEPS]:
        raise ValueError("withdrawal candidate did not match its exact allowlist")
    report = json.loads((root / "readback.json").read_text())
    expected = make_report(report["observed_bgp_table"], schema_version=report["schema_version"])
    stamp = dt.datetime.fromisoformat(report["captured_utc"])
    if stamp.utcoffset() != dt.timedelta(0):
        raise ValueError("capture timestamp was not UTC")
    expected["captured_utc"] = report["captured_utc"]
    if json.dumps(report, sort_keys=True) != json.dumps(expected, sort_keys=True):
        raise ValueError("IPv6 report schema or observed evidence did not match")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: validate_capture.py CAPTURE_DIR")
    try:
        validate_capture(Path(sys.argv[1]))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print("IPv6 capture validation failed: " + type(exc).__name__, file=sys.stderr)
        raise SystemExit(1)
    print("IPv6 candidate, verified configuration, and bounded route evidence matched.")
