"""Run a fixed, isolated customer/provider handoff through the lab switch."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from lab.eos.campaign import run as campaign
from lab.eos.qinq.frames import CASES

WORKER = Path(__file__).with_name("frames.py")


def complete(rows):
    if not isinstance(rows, list) or len(rows) != len(CASES):
        raise ValueError("Incomplete test")
    success = True
    for row, (case, _, _, expected) in zip(rows, CASES, strict=True):
        if (
            not isinstance(row, dict)
            or set(row) != {"case", "sent", "matched", "unexpected"}
            or row["case"] != case
        ):
            raise ValueError("Unrecognized case")
        if (
            any(type(row[k]) is not int or row[k] < 0 for k in ("sent", "matched", "unexpected"))
            or row["sent"] != 3
            or row["matched"] > 3
        ):
            raise ValueError("Unexpected counts")
        success &= row["unexpected"] == 0 and row["matched"] == (3 if expected is not None else 0)
    return success


def test_switch(cid):
    if not re.fullmatch("[0-9a-f]{64}", cid):
        raise ValueError("Require owned guest ID")
    campaign.verify_owned_container(cid)
    code, path = campaign.run_campaign(cid, "eos-qinq-v1")
    if code or not path:
        return 1
    report = json.loads(path.read_text())
    worker = WORKER.read_bytes()
    # Allow normal spanning-tree transitions to settle. No STP overrides.
    time.sleep(40)
    campaign.verify_owned_container(cid)
    observed = subprocess.run(
        ["docker", "exec", "-i", cid, "python3", "-"],
        input=worker,
        timeout=35,
        capture_output=True,
        check=False,
    )
    if observed.returncode:
        status = "endpoint-unavailable"
        rows = []
        print("endpoint test failed", observed.returncode)
    else:
        rows = json.loads(observed.stdout)
        status = "passed" if complete(rows) else "mismatch"
    report["frames"] = {
        "status": status,
        "worker_sha256": hashlib.sha256(worker).hexdigest(),
        "rows": rows,
    }
    saved = campaign.save_report(report)
    print("scoped_frame_result=" + str(saved))
    return int(status != "passed")


if __name__ == "__main__":
    raise SystemExit(test_switch(sys.argv[1]))
