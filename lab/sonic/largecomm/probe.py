"""Syntax-check BGP large-community configuration in the pinned SONiC VS FRR."""

from __future__ import annotations

import json
import os
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from lab.sonic.split import probe as shared  # noqa: E402

CASES = Path(__file__).with_name("cases.json")
CASES_SHA = "affdeed87e10aabe99765d28be97c79b0dda060469360e35c2ba3bd8e2b99a74"
FEATURE_DAEMONS = {"BGP large community": "bgpd"}
OWNER = "opennv.rosetta.sonic.largecomm"


def probe():
    return shared.run_profile(
        cases_path=CASES,
        cases_sha=CASES_SHA,
        expected_count=13,
        feature_daemons=FEATURE_DAEMONS,
        name=shared.NAME,
        owner=OWNER,
        mode="bgp-large-community-frr-syntax-only",
    )


if __name__ == "__main__":
    try:
        result = probe()
    except (
        ValueError,
        KeyError,
        TypeError,
        OSError,
        RuntimeError,
        shared.subprocess.SubprocessError,
    ):
        sys.exit(
            "SONiC BGP large-community syntax probe failed. Check the pinned image, lab slot and isolation."
        )
    target = (
        Path(os.environ.get("ROSETTA_CACHE_DIR", Path.home() / "Library/Caches/opennv-rosetta"))
        / "sonic-largecomm"
    )
    target.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (target / ("sonic-largecomm-" + uuid.uuid4().hex + ".json")).open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
        path = stream.name
    print(path)
    if not result["matched"]:
        sys.exit("One or more FRR syntax results differed from the expected parser outcomes.")
