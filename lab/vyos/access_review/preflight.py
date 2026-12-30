"""Validate a fixed VyOS access and tunnel declaration review candidate."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from opennv_rosetta import parse, translate
from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).resolve().parents[3]
CANDIDATE = Path(__file__).with_name("candidate.set")
CASE_IDS = (
    "vyos-config-tree-retain-commit-history",
    "vyos-more-operator-group",
    "vyos-openvpn-server-tun-pool",
)
WIREGUARD = (
    "set interfaces wireguard wg23 address '198.51.100.23/32'\n"
    "set interfaces wireguard wg23 disable\n"
)


def validate() -> tuple[tuple[str, ...], ...]:
    raw = CANDIDATE.read_bytes()
    text = raw.decode("ascii")
    cases = json.loads((ROOT / "fixtures/research/vyos.json").read_text(encoding="utf-8"))
    found = {row["id"]: row for row in cases if row.get("id") in CASE_IDS}
    if set(found) != set(CASE_IDS):
        raise ValueError("research corpus is missing a required source case")
    expected_groups = tuple(
        tuple(found[case_id]["native"].strip().splitlines()) for case_id in CASE_IDS
    ) + (tuple(WIREGUARD.strip().splitlines()),)
    actual_groups = tuple(
        tuple(line for line in group.splitlines() if line) for group in text.strip().split("\n\n")
    )
    if actual_groups != expected_groups:
        raise ValueError("candidate differs from the four fixed source groups")
    if any(
        not found[case_id].get("source") or not found[case_id].get("assumption")
        for case_id in CASE_IDS
    ):
        raise ValueError("a sourced case is incomplete")
    if len(require_valid(text).commands) != 12:
        raise ValueError("candidate failed the VyOS path profile")
    typed_text = "\n".join(line for group in actual_groups[:3] for line in group)
    model = parse("vyos", typed_text)
    if parse("vyos", translate("vyos", model)) != model:
        raise ValueError("typed round trip changed the candidate")
    if any(
        token in text.lower()
        for token in ("private-key", "public-key", "peer ", "secret", "password")
    ):
        raise ValueError("candidate contains forbidden access material")
    return actual_groups


def candidate_sha256() -> str:
    return hashlib.sha256(CANDIDATE.read_bytes()).hexdigest()


if __name__ == "__main__":
    groups = validate()
    print(f"Fixed VyOS access review candidate passed {sum(map(len, groups))} path checks.")
