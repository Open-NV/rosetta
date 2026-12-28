"""Repeat synthetic native pairs, checking every clean and drifted row in one batch."""

import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from opennv_rosetta import PLATFORMS
from opennv_rosetta.fleet import check_fleet

DEVICES = Path(__file__).resolve().parents[1] / "fixtures/devices"


def run(copies: int) -> dict:
    if type(copies) is not int or not 2 <= copies <= 4096:
        raise ValueError("Use 2 to 4096 copies per profile")
    seed = json.loads((DEVICES / "fleet.json").read_text())
    if seed["input_kind"] != "synthetic" or [r["platform"] for r in seed["devices"]] != list(
        PLATFORMS
    ):
        raise ValueError("Expected one synthetic pair per platform in profile order")
    with TemporaryDirectory(prefix="rosetta-fleet-") as tmp:
        root = Path(tmp)
        devices = []
        changed = set()
        for copy in range(copies):
            for idx, row in enumerate(seed["devices"]):
                number = len(devices) + 1
                platform = row["platform"]
                name = "LAB-" + platform.upper().replace("_", "-")
                desired = "R-" + str(number)
                drift = (copy + idx) % min(16, copies) == 0
                if drift:
                    changed.add(number)
                pair = {"platform": platform}
                for role in ("candidate", "readback"):
                    text = (DEVICES / row[role]).read_text()
                    if text.count(name) != 1:
                        raise ValueError("Expected one hostname per document")
                    target = "DRIFT-" + str(number) if drift and role == "readback" else desired
                    filename = f"{number}-{role}.txt"
                    (root / filename).write_text(text.replace(name, target))
                    pair[role] = filename
                devices.append(pair)
        manifest = root / "fleet.json"
        manifest.write_text(json.dumps({"input_kind": "synthetic", "devices": devices}))
        start = perf_counter()
        result = check_fleet(manifest, require_all_profiles=True)
        elapsed = perf_counter() - start
        if (
            result.checked != len(devices)
            or result.failed != len(changed)
            or result.passed_offline_checks
            or result.missing_profiles
        ):
            raise ValueError("Unexpected batch summary")
        for position, (row, device) in enumerate(zip(result.rows, devices, strict=True), 1):
            drift = position in changed
            if (
                row.number != position
                or row.platform != device["platform"]
                or row.passed_offline_checks == drift
                or row.comparison != ("different" if drift else "equivalent-model")
                or row.issues != (("configuration-drift",) if drift else ())
            ):
                raise ValueError(f"Unexpected result at position {position}")
        return {
            "input_kind": "synthetic",
            "profiles": len(PLATFORMS),
            "pairs": result.checked,
            "equivalent": result.passed,
            "deliberate_changes": len(changed),
            "detected_changes": result.failed,
            "unexpected_results": 0,
            "comparison_seconds": round(elapsed, 3),
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--copies", type=int, default=128)
    print(json.dumps(run(parser.parse_args().copies), indent=2))
