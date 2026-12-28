"""Pin one sourced VyOS IS-IS segment-routing proposal for isolated replay."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

from opennv_rosetta.vyos_paths import require_valid

ROOT = Path(__file__).resolve().parents[3]
SOURCE = "https://docs.vyos.io/en/rolling/configuration/protocols/segment-routing.html"
CASE_ID = "vyos-sr-passive-ethernet-prefix"
CANDIDATE_SHA256 = "4cdbf1ca255fb86b6c1f524fe7b4ae496b331f0dee922f1b34f77547ed0570d1"


def validate(candidate: Path) -> tuple[str, ...]:
    text_bytes = candidate.read_bytes()
    text = text_bytes.decode("ascii")
    research = ROOT / "fixtures/research/vyos.json"
    cases = json.loads(research.read_text(encoding="utf-8"))
    (case,) = (row for row in cases if row.get("id") == CASE_ID)
    if case.get("source") != SOURCE or case.get("native", "").rstrip() + "\n" != text:
        raise ValueError("candidate differs from the sourced SR case")
    if hashlib.sha256(text_bytes).hexdigest() != CANDIDATE_SHA256:
        raise ValueError("candidate differs from the pinned sourced SR case")
    if not case.get("assumption") or len(require_valid(text).commands) != 7:
        raise ValueError("candidate path or statement count differs from the sourced case")
    commands = tuple(line for line in text.splitlines() if line)
    if commands[0] != "set interfaces ethernet eth0 address '192.0.2.60/32'" or any(
        not line.startswith("set protocols isis ") for line in commands[1:]
    ):
        raise ValueError("candidate escaped the IS-IS SR allowlist")
    from opennv_rosetta import parse, translate

    typed = parse("vyos", text)
    if parse("vyos", translate("vyos", typed)) != typed:
        raise ValueError("typed SR round trip changed the input model")
    return commands


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: preflight.py CANDIDATE", file=sys.stderr)
        return 2
    try:
        commands = validate(Path(sys.argv[1]))
    except Exception as exc:
        print(f"VyOS segment-routing preflight failed: {exc}", file=sys.stderr)
        return 1
    print(f"Pinned sourced VyOS SR candidate passed {len(commands)} path checks.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
