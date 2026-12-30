"""Compare a fresh sanitized export with a frozen campaign without overwriting it."""

import json
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
CAPTURES = ROOT / "fixtures/captures/sonic/campaigns"


def compare(plan):
    campaign = json.loads(plan.read_text(encoding="utf-8"))["campaign_id"]
    if not re.fullmatch(r"sonic-[a-z0-9-]+", campaign):
        raise ValueError("Invalid campaign ID")
    archive = CAPTURES / campaign
    if not (archive / "manifest.json").is_file():
        raise ValueError("Missing archived manifest")
    # The exporter returns one for a complete run with mismatches. Check
    # the frozen outcome as well as every byte before accepting that code.
    frozen = json.loads((archive / "manifest.json").read_bytes())
    cases = frozen["cases"]
    failed = sum(row["status"] == "failed" for row in cases)
    passed = sum(row["status"] == "passed" for row in cases)
    ids = [row["case_id"] for row in cases]
    if (
        frozen["campaign_id"] != campaign
        or not ids
        or len(set(ids)) != len(ids)
        or ids != json.loads(plan.read_bytes())["source_fixture_ids"]
        or (frozen["failed"], frozen["passed"]) != (failed, passed)
        or passed + failed != len(ids)
    ):
        raise ValueError("Inconsistent archive manifest")
    names = {"manifest.json"} | {key + ".json" for key in ids}
    if names != {p.name for p in archive.iterdir()}:
        raise ValueError("Incomplete frozen campaign")
    with TemporaryDirectory(dir=CAPTURES, prefix=".compare-") as work:
        fresh = Path(work) / campaign
        process = subprocess.run(
            ["bash", "lab/sonic/run.sh", "export-campaign", str(plan), str(fresh)],
            cwd=ROOT,
            check=False,
        )
        if process.returncode != int(failed > 0):
            raise ValueError("Unexpected export status")
        if names != {p.name for p in fresh.iterdir()}:
            raise ValueError("Different set of capture files")
        for name in sorted(names):
            if (fresh / name).read_bytes() != (archive / name).read_bytes():
                raise ValueError(f"Evidence changed in {name}")
    print(
        f"{campaign} matched {len(names)} archived files byte for byte ({failed} recorded failures)."
    )


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: compare_campaign.py PLAN.json")
    compare(Path(sys.argv[1]).resolve(strict=True))
