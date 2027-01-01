"""Export only public metadata coupled to the in-container equality result."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

if __package__:
    from . import probe
else:
    import probe

PLAN = Path(__file__).parents[1] / "campaign-nat-4.json"


def report(bitmap, archive, image, *, batch=False):
    inputs = probe.cases()
    plan = json.loads(PLAN.read_text())
    if archive != plan["artifact_sha256"] or image != plan["image_config_id"]:
        raise ValueError("Unexpected image")
    if not re.fullmatch("[01]{" + str(len(inputs)) + "}", bitmap):
        raise ValueError("Malformed result")
    return {
        "scope": "isolated CONFIG_DB equality for two synthetic tables",
        "archive_sha256": archive,
        "image_config_id": image,
        "build_label": plan["build_label"],
        "probe_sha256": hashlib.sha256(Path(probe.__file__).read_bytes()).hexdigest(),
        "limits": {
            **plan["limits"],
            **({"container_name": "opennv-rosetta-lab-sonic"} if batch else {}),
        },
        "checks": [
            {"name": name, "public_input": data, "exact_match_in_guest": bit == "1"}
            for (name, data), bit in zip(inputs.items(), bitmap)
        ],
        "forwarding_verified": False,
        "credential_validity_verified": False,
    }


if __name__ == "__main__":
    if len(sys.argv) != 5:
        raise SystemExit(2)
    output = Path(sys.argv[1])
    try:
        outcome = report(*sys.argv[2:], batch=os.environ.get("ROSETTA_BATCH_PROFILE") == "sonic")
        outcome["observed_utc"] = datetime.now(timezone.utc).isoformat()
        with output.open("x", encoding="ascii") as stream:
            stream.write(json.dumps(outcome, indent=2) + "\n")
    except (OSError, ValueError):
        raise SystemExit("Cannot validate or record MACsec metadata results.") from None
    if not all(c["exact_match_in_guest"] for c in outcome["checks"]):
        raise SystemExit("One or more database cases did not match.")
    print("All four public MACsec metadata cases matched in CONFIG_DB.")
