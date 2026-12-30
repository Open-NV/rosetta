"""Validate the fixed, sourced VyOS commit review candidate."""

from __future__ import annotations

import json
from pathlib import Path

from opennv_rosetta import parse, translate
from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).resolve().parents[3]
CASE_IDS = (
    "vyos-more-config-archive-revisions",
    "vyos-phase3-ipv4-base-chain-acl",
    "vyos-phase3-ipv6-base-chain-acl",
    "vyos-system-snmp-metadata",
    "vyos-srv6-static-segment-route",
)
CANDIDATE = Path(__file__).with_name("candidate.set")


def validate() -> tuple[str, ...]:
    raw = CANDIDATE.read_bytes()
    text = raw.decode("ascii")
    cases = json.loads((ROOT / "fixtures/research/vyos.json").read_text(encoding="utf-8"))
    found = {row["id"]: row for row in cases if row.get("id") in CASE_IDS}
    if set(found) != set(CASE_IDS):
        raise ValueError("research corpus is missing a required source case")
    expected = "".join(found[key]["native"].rstrip() + "\n" for key in CASE_IDS)
    if text != expected:
        raise ValueError("candidate differs from the ordered sourced examples")
    for row in found.values():
        if not row.get("source") or not row.get("assumption"):
            raise ValueError("a sourced case is incomplete")
    commands = tuple(text.splitlines())
    if len(require_valid(text).commands) != 10:
        raise ValueError("candidate failed the VyOS path profile")
    model = parse("vyos", text)
    if parse("vyos", translate("vyos", model)) != model:
        raise ValueError("typed round trip changed the candidate")
    return commands


if __name__ == "__main__":
    print(f"Fixed VyOS commit review candidate passed {len(validate())} path checks.")
