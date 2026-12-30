"""Refuse fixture drift before the isolated guest can be launched."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from lab.vyos.rip_static.probe import CASE_CANDIDATES

FIXTURE = Path(__file__).resolve().parents[3] / "fixtures/research/vyos.json"
CASE_IDS = (
    "vyos-rip-static-redistribution-rfc5737-24",
    "vyos-rip-static-redistribution-rfc5737-25",
)
SOURCE = "https://docs.vyos.io/en/rolling/configuration/protocols/rip.html"


def validate() -> None:
    data = json.loads(FIXTURE.read_bytes())
    rows = {row.get("id"): row for row in data if isinstance(row, dict)}
    selected = [rows[case_id] for case_id in CASE_IDS]
    if tuple(row["native"] for row in selected) != CASE_CANDIDATES:
        raise ValueError("case input drift")
    if any(row.get("source") != SOURCE for row in selected):
        raise ValueError("case source drift")
    if any(row.get("feature") != "policy-controlled-static-redistribution" for row in selected):
        raise ValueError("case scope drift")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        raise SystemExit(2)
    try:
        validate()
    except (OSError, ValueError, KeyError, TypeError):
        print("VyOS static RIPv2 preflight refused fixture drift", file=sys.stderr)
        raise SystemExit(1) from None
    print("Pinned VyOS static RIPv2 fixture inputs passed offline preflight.")
