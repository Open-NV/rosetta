"""Record syntax fingerprints after a manual fixture review. CI only compares."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from opennv_rosetta import PLATFORMS, ConfigError, inspect, parse, translate

BASE = Path(__file__).resolve().parents[1] / "fixtures"


def fingerprint(platform, text):
    snapshot = inspect(platform, text)
    statements = [asdict(item) for item in snapshot.statements]
    encoded = json.dumps(statements, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    result = {
        "statements": len(statements),
        "syntax_sha256": hashlib.sha256(encoded.encode()).hexdigest(),
        "native_sha256": hashlib.sha256(text.encode()).hexdigest(),
    }
    try:
        model = parse(platform, text)
        translate(platform, model)
        result["typed"] = model
    except ConfigError:
        result["typed"] = None
    return result


if __name__ == "__main__":
    folder = BASE / "baseline"
    folder.mkdir(exist_ok=True)
    for platform in PLATFORMS:
        cases = json.loads((BASE / "research" / f"{platform}.json").read_text())
        records = {c["id"]: fingerprint(platform, c["native"]) for c in cases}
        (folder / f"{platform}.json").write_text(
            json.dumps(records, indent=2, sort_keys=True) + "\n"
        )
