"""Replay selected snippets against checked-in syntax and typed baselines."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from functools import lru_cache
from pathlib import Path

from opennv_rosetta import PLATFORMS, ConfigError, parse, translate
from tools.case_workers import ordered_results
from tools.syntax_baseline import fingerprint

ROOT = Path(__file__).resolve().parents[1]
REFERENCE_FIELDS = {
    "typed_vectors": "typed",
    "typed_research": "research",
    "candidate_only_research": "research",
    "inspect_only_research": "research",
    "hardware_or_controller_cases": "hardware",
}


def read_inventory(root: Path) -> list[dict[str, str]]:
    with (root / "inventory/matrix.csv").open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def select(
    root: Path, features: list[str], case_ids: list[str], platforms: list[str]
) -> list[dict]:
    if not (features or case_ids or platforms):
        raise ValueError("choose --feature, --case-id, --platform or --all")
    if set(platforms) - set(PLATFORMS):
        raise ValueError("unknown platform")
    rows = read_inventory(root)
    features, case_ids = set(features), set(case_ids)
    aliases = features - {row["feature"] for row in rows}

    @lru_cache(None)
    def load(platform, collection):
        path = root / "fixtures" / collection / f"{platform}.json"
        records = json.loads(path.read_bytes())
        if isinstance(records, dict):
            return records
        return {row["id"]: row for row in records}

    # A vector ID may occur on several platforms, or describe several features.
    selected = {}
    matched = set()
    for row in rows:
        platform = row["platform"]
        if platforms and platform not in platforms:
            continue
        direct = row["feature"] in features
        if features and not direct and not aliases:
            continue
        for field, collection in REFERENCE_FIELDS.items():
            for case_id in row[field].split():
                if case_ids and case_id not in case_ids:
                    continue
                case = load(platform, collection).get(case_id)
                if case is None:
                    raise ValueError(
                        f"inventory references missing {collection} case {platform}/{case_id}"
                    )
                alias = case.get("feature")
                if features and not direct and alias not in aliases:
                    continue
                if direct:
                    matched.add(row["feature"])
                if alias in aliases:
                    matched.add(alias)
                key = platform, collection, case_id
                if key not in selected:
                    entry = dict(case, platform=platform, collection=collection)
                    if collection != "typed":
                        directory = "baseline" if collection == "research" else "hardware-baseline"
                        baseline = load(platform, directory)
                        if case_id not in baseline:
                            raise ValueError(
                                f"missing {directory} baseline for {platform}/{case_id}"
                            )
                        entry["expected"] = baseline[case_id]
                    selected[key] = entry
    missing = case_ids - {case["id"] for case in selected.values()}
    if missing:
        raise ValueError("unknown case ID for selection: " + ", ".join(sorted(missing)))
    if features - matched:
        raise ValueError("feature matched no snippets: " + ", ".join(sorted(features - matched)))
    if not selected:
        raise ValueError("selection matched no snippets")
    return list(selected.values())


def replay(case: dict) -> list[str]:
    platform, native = case["platform"], case["native"]
    try:
        if case["collection"] == "typed":
            model = parse(platform, native)
            # translate also re-parses its output and checks normalized equality.
            translate(platform, model)
            return [] if model == case["expected"] else ["typed-model"]
        actual = fingerprint(platform, native)
    except ConfigError:
        return ["parse-or-render"]
    expected = case["expected"]
    return [
        key
        for key in sorted(actual.keys() | expected.keys())
        if key not in actual or key not in expected or actual[key] != expected[key]
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--feature", action="append", default=[], help="inventory feature or native fixture feature"
    )
    parser.add_argument("--case-id", action="append", default=[], help="fixture ID (repeatable)")
    parser.add_argument(
        "--platform",
        action="append",
        default=[],
        choices=PLATFORMS,
        help="platform profile (repeatable)",
    )
    parser.add_argument(
        "--all", action="store_true", help="Replay every indexed configuration snippet"
    )
    parser.add_argument(
        "--jobs", type=int, choices=range(1, 9), help="Worker processes (default automatic)"
    )
    args = parser.parse_args(argv)
    if args.all:
        if args.platform or args.feature or args.case_id:
            parser.error("--all cannot be combined with filters")
        args.platform = list(PLATFORMS)
    try:
        cases = select(ROOT, args.feature, args.case_id, args.platform)
    except (OSError, ValueError, KeyError) as exc:
        print(f"replay-snippets: {exc}", file=sys.stderr)
        return 2
    counts = {"OK": 0, "MISMATCH": 0, "CANDIDATE-ONLY": 0, "INSPECT-ONLY": 0}
    examples = []
    for case, mismatches in zip(cases, ordered_results(replay, cases, args.jobs), strict=True):
        if mismatches:
            counts["MISMATCH"] += 1
            if len(examples) < 12:
                examples.append(f"{case['platform']}/{case['id']}={','.join(mismatches)}")
        elif case["collection"] != "typed" and case["expected"]["typed"] is None:
            if "xr_session" in case["expected"]:
                counts["CANDIDATE-ONLY"] += 1
                continue
            counts["INSPECT-ONLY"] += 1
        else:
            counts["OK"] += 1
    print(
        f"replayed {len(cases)} snippets: "
        + " ".join(f"{name}={count}" for name, count in counts.items())
    )
    if examples:
        print("mismatches: " + "; ".join(examples))
    return 1 if counts["MISMATCH"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
