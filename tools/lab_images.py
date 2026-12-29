"""List lab targets or compare one local file to its recorded bytes. No network or Docker."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import stat
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def inventory():
    targets = json.loads((ROOT / "lab/images.json").read_bytes())
    for target in targets:
        if "artifact" in target:
            pin = target["artifact"]
            evidence = json.loads((ROOT / target["evidence"]).read_bytes())
            if evidence[pin["evidence_key"]] != pin["digest"]:
                raise ValueError("Lab inventory disagrees with the recorded observation")
    return targets


def matches(path: Path, pin: dict) -> bool:
    """Compare exact file content, including the archive compression and headers."""
    if not path.is_file():
        raise ValueError("Expected a local regular file")
    with path.open("rb") as source:
        before = os.fstat(source.fileno())
        if not stat.S_ISREG(before.st_mode):
            raise ValueError("Expected a local regular file")
        if before.st_size != pin["bytes"]:
            return False
        observed = hashlib.file_digest(source, pin["algorithm"]).hexdigest()
        after = os.fstat(source.fileno())
        if before.st_mtime_ns != after.st_mtime_ns or before.st_size != after.st_size:
            raise ValueError("File changed during verification")
        return observed == pin["digest"]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", nargs=2, metavar=("ID", "FILE"))
    parser.add_argument("--json", action="store_true", help="Emit a machine-readable result")
    args = parser.parse_args(argv)
    rows = inventory()
    if not args.verify:
        if args.json:
            print(json.dumps(rows, indent=2))
        else:
            for item in rows:
                print(f"{item['id']:14} {item['platform']:12} {item['status']:22} {item['target']}")
        return 0
    key, filename = args.verify
    item = next((row for row in rows if row["id"] == key), None)
    if item is None:
        parser.error("Unknown target ID")
    if "artifact" not in item:
        parser.error("No local image digest recorded for this target")
    try:
        ok = matches(Path(filename), item["artifact"])
    except (OSError, ValueError):
        parser.error("Unable to read a stable regular file")
    if args.json:
        print(json.dumps({"id": key, "status": item["status"], "bytes_match": ok}))
    else:
        result = "match" if ok else "differ"
        print(
            f"{key} bytes {result} against the recorded digest. Lab status remains {item['status']}."
        )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
