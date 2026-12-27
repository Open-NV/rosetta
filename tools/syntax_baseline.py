"""Record syntax fingerprints after a manual fixture review. CI only compares."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from opennv_rosetta import PLATFORMS, ConfigError, inspect, parse, parse_xr_session, translate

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
        if platform == "iosxr":
            try:
                session = parse_xr_session(text)
                translate(platform, session.candidate)
            except ConfigError:
                pass
            else:
                result["xr_session"] = asdict(session)
    return result


if __name__ == "__main__":
    for collection, target in (("research", "baseline"), ("hardware", "hardware-baseline")):
        folder = BASE / target
        folder.mkdir(exist_ok=True)
        for platform in PLATFORMS:
            cases = json.loads((BASE / collection / f"{platform}.json").read_text())
            records = {c["id"]: fingerprint(platform, c["native"]) for c in cases}
            (folder / f"{platform}.json").write_text(
                json.dumps(records, indent=2, sort_keys=True) + "\n"
            )
