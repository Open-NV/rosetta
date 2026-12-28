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
    with TemporaryDirectory(dir=CAPTURES, prefix=".compare-") as work:
        fresh = Path(work) / campaign
        subprocess.run(
            ["bash", "lab/sonic/run.sh", "export-campaign", str(plan), str(fresh)],
            cwd=ROOT,
            check=True,
        )
        names = {p.name for p in archive.iterdir()}
        if names != {p.name for p in fresh.iterdir()}:
            raise ValueError("Different set of capture files")
        for name in sorted(names):
            if (fresh / name).read_bytes() != (archive / name).read_bytes():
                raise ValueError(f"Evidence changed in {name}")
    print(f"{campaign} matched {len(names)} archived files byte for byte.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: compare_campaign.py PLAN.json")
    compare(Path(sys.argv[1]).resolve(strict=True))
