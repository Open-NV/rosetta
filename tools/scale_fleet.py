"""Repeat synthetic native pairs, checking every clean and drifted row in one batch."""

import argparse
import json
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from opennv_rosetta import PLATFORMS
from opennv_rosetta.fleet import check_fleet

DEVICES = Path(__file__).resolve().parents[1] / "fixtures/devices"


def _drift_fields(platform):
    # Only the readback is changed. Select exactly one native occurrence.
    shared = {
        "ntp-server": ("192.0.2.123", "192.0.2.124"),
        "interface-ipv6": ("2001:db8:1::1/64", "2001:db8:1::a/64"),
        "bgp-peer-as": ("64513", "64515"),
    }
    if platform == "sonic":
        shared["static-next-hop"] = ('"nexthop": "198.51.100.1"', '"nexthop": "198.51.100.3"')
    elif platform == "vyos":
        shared["export-filter"] = ("rule 10 action 'permit'", "rule 10 action 'deny'")
    elif platform == "iosxr":
        shared["export-filter"] = (
            "LAB-EXPORT-PREFIX\n 203.0.113.0/24",
            "LAB-EXPORT-PREFIX\n 203.0.113.0/25",
        )
    else:
        shared["export-filter"] = ("EXPORT seq 10 permit", "EXPORT seq 10 deny")
    return shared


def _mutate(text, before, after):
    if text.count(before) != 1 or before == after:
        raise ValueError("Expected one distinct change to the synthetic readback")
    return text.replace(before, after)


def run(copies: int, *, mixed: bool = False) -> dict:
    if mixed and copies < 6:
        raise ValueError("Mixed mode requires at least six copies per platform")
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
        fields = Counter()
        for copy in range(copies):
            for idx, row in enumerate(seed["devices"]):
                number = len(devices) + 1
                platform = row["platform"]
                name = "LAB-" + platform.upper().replace("_", "-")
                desired = "R-" + str(number)
                mutations = _drift_fields(platform)
                mutations["hostname"] = (desired, "DRIFT-" + str(number))
                if mixed:
                    cycle = (None, *mutations)
                    field = cycle[(copy + idx) % len(cycle)]
                else:
                    field = "hostname" if (copy + idx) % min(16, copies) == 0 else None
                if field:
                    fields[field] += 1
                    changed.add(number)
                pair = {"platform": platform}
                for role in ("candidate", "readback"):
                    text = (DEVICES / row[role]).read_text()
                    if text.count(name) != 1:
                        raise ValueError("Expected one hostname per document")
                    text = text.replace(name, desired)
                    if role == "readback" and field:
                        text = _mutate(text, *mutations[field])
                    filename = f"{number}-{role}.txt"
                    (root / filename).write_text(text)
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
                or bool(row.changed_fields) != drift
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
            "changes_by_field": dict(sorted(fields.items())),
            "comparison_seconds": round(elapsed, 3),
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--copies", type=int, default=128)
    parser.add_argument(
        "--mixed", action="store_true", help="Rotate five changes and a clean control per profile"
    )
    args = parser.parse_args()
    print(json.dumps(run(args.copies, mixed=args.mixed), indent=2))
