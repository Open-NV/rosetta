"""Syntax-check FRR IS-IS SR-MPLS fragments in the pinned SONiC VS image."""

from __future__ import annotations

import os
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from lab.sonic.split import probe as shared  # noqa: E402

CASES = Path(__file__).with_name("cases.json")
CASES_SHA = "7674b1498a41a09f80d5181d98b82741b7e75612e12cd8ebd1685a1c8c55ec26"
FEATURE_DAEMONS = {"IS-IS": "isisd"}
NAME = shared.NAME
OWNER = "opennv.rosetta.sonic.segment"


def probe():
    return shared.run_profile(
        cases_path=CASES,
        cases_sha=CASES_SHA,
        expected_count=6,
        feature_daemons=FEATURE_DAEMONS,
        name=NAME,
        owner=OWNER,
        mode="experimental-sr-mpls-frr-syntax-only",
    )


if __name__ == "__main__":
    try:
        result = probe()
    except (ValueError, KeyError, TypeError, OSError, RuntimeError, shared.subprocess.SubprocessError):
        sys.exit("SONiC SR-MPLS FRR syntax probe failed. Check the pinned image, lab slot and isolation.")
    target = (
        Path(os.environ.get("ROSETTA_CACHE_DIR", Path.home() / "Library/Caches/opennv-rosetta"))
        / "sonic-segment"
    )
    target.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (target / ("sonic-segment-" + uuid.uuid4().hex + ".json")).open("x") as stream:
        import json

        json.dump(result, stream, indent=2)
        stream.write("\n")
        path = stream.name
    print(path)
    if not result["matched"]:
        sys.exit("One or more FRR syntax results differed from the expected parser outcomes.")
