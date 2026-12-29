"""Record syntax fingerprints after a manual fixture review. CI only compares."""

from __future__ import annotations

import hashlib
import json
import re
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


def generate(base=BASE):
    """Check all IDs before writing any baselines. Duplicate keys would erase cases."""
    seen = set()
    pending = {}
    for collection, target in (("research", "baseline"), ("hardware", "hardware-baseline")):
        for platform in PLATFORMS:
            source = base / collection / f"{platform}.json"
            cases = json.loads(source.read_text())
            for case in cases:
                name = case.get("id")
                if not isinstance(name, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
                    raise ValueError(f"Invalid fixture ID in {source.name}")
                if name in seen:
                    raise ValueError(f"Duplicate fixture ID {name} in {source.name}")
                seen.add(name)
            pending[target, platform] = cases

    for (target, platform), cases in pending.items():
        folder = base / target
        folder.mkdir(exist_ok=True)
        records = {c["id"]: fingerprint(platform, c["native"]) for c in cases}
        (folder / f"{platform}.json").write_text(
            json.dumps(records, indent=2, sort_keys=True) + "\n"
        )


if __name__ == "__main__":
    generate()
