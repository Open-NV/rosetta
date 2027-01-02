"""Replay selected snippets against checked-in syntax and typed baselines."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from dataclasses import asdict
from functools import lru_cache
from pathlib import Path

from opennv_rosetta import (
    PLATFORMS,
    ConfigError,
    parse,
    sonic_asternos_qinq,
    sonic_asternos_raguard,
    sonic_asternos_rip,
    sonic_asternos_source_guard,
    sonic_asternos_urpf,
    sonic_dell_ospfv3,
    sonic_dell_poe,
    sonic_dell_ptp,
    sonic_dhcp_snooping,
    sonic_snooping,
    translate,
)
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
_DISTRIBUTION_ADAPTERS = {
    "sonic-asternos-qinq": ({"asternos-enterprise-v6"}, sonic_asternos_qinq, False, False),
    "sonic-asternos-raguard": (
        {"asternos-routing-gateway-v6.1"},
        sonic_asternos_raguard,
        False,
        False,
    ),
    "sonic-asternos-rip": ({"asternos-routing-gateway"}, sonic_asternos_rip, True, False),
    "sonic-asternos-source-guard": (
        {"asternos-enterprise-v6"},
        sonic_asternos_source_guard,
        False,
        False,
    ),
    "sonic-asternos": (
        {"asternos-enterprise-v5", "asternos-enterprise-v6"},
        sonic_asternos_urpf,
        True,
        False,
    ),
    "sonic-dell-ospfv3": ({"dell-enterprise"}, sonic_dell_ospfv3, False, False),
    "sonic-dell-poe": ({"dell-enterprise"}, sonic_dell_poe, False, False),
    "sonic-dell": ({"dell-enterprise"}, None, True, False),
    "sonic-micas": ({"micas-4.4.0"}, sonic_dhcp_snooping, True, False),
    "sonic-supermicro": ({"supermicro-enterprise-advanced"}, sonic_snooping, False, True),
}


def _distribution_adapter(case: dict):
    filename = case["distribution_file"]
    expected_root = next(iter(case["expected"].values()), {})
    profile = case.get("profile", expected_root.get("profile"))
    if filename not in _DISTRIBUTION_ADAPTERS:
        raise ValueError(f"unknown distribution fixture: {filename}")
    profiles, adapter, takes_profile, trailing_newline = _DISTRIBUTION_ADAPTERS[filename]
    if profile not in profiles:
        raise ValueError(f"unknown distribution profile for {case['id']}: {profile!r}")
    if "profile" in case and expected_root.get("profile") not in (None, profile):
        raise ValueError(f"distribution profile mismatch for {case['id']}")
    if filename == "sonic-dell":
        if case["feature"] == "PTP and SyncE":
            return sonic_dell_ptp, False, False
        if case["feature"] == "DHCP snooping":
            return sonic_dhcp_snooping, True, False
        raise ValueError(f"unknown Dell distribution feature for {case['id']}")
    return adapter, takes_profile, trailing_newline


def _distribution_parse(case: dict, native: str) -> dict:
    adapter, takes_profile, trailing_newline = _distribution_adapter(case)
    if trailing_newline:
        native += "\n" if not native.endswith("\n") else ""
    if takes_profile:
        return adapter.parse(native, case["profile"])
    return adapter.parse(native)


def read_inventory(root: Path) -> list[dict[str, str]]:
    with (root / "inventory/matrix.csv").open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def select(
    root: Path, features: list[str], case_ids: list[str], platforms: list[str], *, common=False
) -> list[dict]:
    if not (features or case_ids or platforms or common):
        raise ValueError("choose --feature, --case-id, --platform or --all")
    if set(platforms) - set(PLATFORMS):
        raise ValueError("unknown platform")
    rows = read_inventory(root)
    if common:
        from tools.common_scope import areas, select_rows

        if features or case_ids:
            raise ValueError("common accepts only platform and jobs filters")
        scope = areas(root / "inventory/common.psv")
        rows = select_rows(rows, scope)
        features = list(scope)
    features, case_ids = set(features), set(case_ids)
    aliases = features - {row["feature"] for row in rows}
    # A successful syntax fingerprint alone cannot catch a regression in a
    # session, Controller, capture or template parser. Keep those checks distinct.
    with (root / "inventory/case-review.csv").open(encoding="utf-8", newline="") as stream:
        workflows = {
            (r["platform"], r["collection"], r["id"]): r["special_handling"]
            for r in csv.DictReader(stream)
            if r["special_handling"]
        }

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
                        if key in workflows:
                            entry["workflow"] = workflows[key]
                            entry["inventory_field"] = field
                    selected[key] = entry
    for profile, collection, filename, folder in (
        ("eos", "sessions", "eos", "sessions"),
        ("eos", "license actions", "operations", "supplements/eos-license"),
        ("vyos", "monitor operations", "vyos-monitor-ethernet", "supplements"),
        ("vyos", "monitor operations", "vyos-monitor-traffic", "supplements"),
        ("sonic", "FRR", "sonic-frr-eigrp", "supplements"),
        ("sonic", "FRR", "sonic-frr-isis-lfa", "supplements"),
        ("sonic", "FRR", "sonic-frr-ospf-paths", "supplements"),
    ):
        if platforms and profile not in platforms:
            continue
        records = load(filename, folder)
        if filename == "vyos-monitor-traffic":
            records = {
                r["id"]: dict(r, feature="Packet capture", interface_status="not-checked")
                for r in records["cases"]
            }
        for case in records.values():
            if (case_ids and case["id"] not in case_ids) or (
                features and case["feature"] not in features
            ):
                continue
            selected[(profile, collection, case["id"])] = dict(
                case, platform=profile, collection=collection
            )
            if case["feature"] in features:
                matched.add(case["feature"])
    if not platforms or "sonic" in platforms:
        for filename in _DISTRIBUTION_ADAPTERS:
            for case in load(filename, "distribution").values():
                direct = case.get("feature") in features
                if case_ids and case["id"] not in case_ids:
                    continue
                if features and not direct:
                    continue
                entry = dict(
                    case, platform="sonic", collection="distribution", distribution_file=filename
                )
                _distribution_adapter(entry)  # Reject unknown profile selections before replay.
                selected[("sonic", "distribution", case["id"])] = entry
                if direct:
                    matched.add(case["feature"])
    missing = case_ids - {case["id"] for case in selected.values()}
    if missing:
        raise ValueError("unknown case ID for selection: " + ", ".join(sorted(missing)))
    # A platform-specific core replay may have no native cases for several
    # topics. The roadmap lists them. Explicit feature filters stay strict.
    if features - matched and not common:
        raise ValueError("feature matched no snippets: " + ", ".join(sorted(features - matched)))
    if not selected:
        raise ValueError("selection matched no snippets")
    return list(selected.values())


def replay(case: dict) -> list[str]:
    platform, native = case["platform"], case["native"]
    try:
        if case["collection"] == "monitor operations":
            from opennv_rosetta import vyos_monitor_traffic as monitor
            from opennv_rosetta.operation_audit import audit_operation

            model = monitor.parse(native)
            if model != case["expected"]:
                return ["typed-model"]
            if monitor.render(model) != native:
                return ["render-roundtrip"]
            report = audit_operation(
                "monitor-traffic", platform, native, configuration=case.get("configuration")
            )
            if (
                report["interface_status"] != case["interface_status"]
                or not report["deployment_blocked"]
            ):
                return ["interface-review"]
            return []
        if case["collection"] == "license actions":
            from opennv_rosetta import eos_license

            model = eos_license.parse(native)
            if model != case["typed"] or eos_license.render(model) != native:
                return ["license-action"]
            return []
        if case["collection"] == "FRR":
            from opennv_rosetta import sonic_frr_eigrp, sonic_frr_routing

            adapter = {
                "EIGRP": sonic_frr_eigrp,
                "IGP fast reroute": sonic_frr_routing,
                "ECMP and hashing": sonic_frr_routing,
                "OSPFv2": sonic_frr_routing,
            }.get(case["feature"])
            if adapter is None:
                raise ValueError("Unknown standalone FRR feature")
            model = adapter.parse(native)
            if model != case["expected"]:
                return ["typed-model"]
            return [] if adapter.render(model) == native else ["render-roundtrip"]
        if case["collection"] == "sessions":
            from opennv_rosetta.eos_session import parse_eos_session, render_eos_session

            session = parse_eos_session(native)
            if asdict(session) != case["expected"]:
                return ["typed-model"]
            return [] if render_eos_session(session) == native else ["render-roundtrip"]
        if case["collection"] == "distribution":
            model = _distribution_parse(case, native)
            if model != case["expected"]:
                return ["typed-model"]
            adapter, _, _ = _distribution_adapter(case)
            rendered = adapter.render(model)
            reparsed = _distribution_parse(case, rendered)
            return [] if reparsed == model else ["render-roundtrip"]
        if case["collection"] == "typed":
            model = parse(platform, native)
            # translate also re-parses its output and checks normalized equality.
            translate(platform, model)
            return [] if model == case["expected"] else ["typed-model"]
        if "workflow" in case:
            from tools.case_review import check_special

            try:
                actual_workflow = check_special(platform, case["inventory_field"], case)
            except ValueError:
                return ["workflow-check"]
            if actual_workflow != case["workflow"]:
                return ["workflow-type"]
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
    parser.add_argument(
        "--common", action="store_true", help="Replay the everyday network feature list"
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
    if args.common and (args.all or args.feature or args.case_id):
        parser.error("--common accepts only platform and jobs filters")
    if args.all:
        if args.platform or args.feature or args.case_id:
            parser.error("--all cannot be combined with filters")
        args.platform = list(PLATFORMS)
    try:
        if args.common:
            cases = select(ROOT, [], [], args.platform, common=True)
        else:
            cases = select(ROOT, args.feature, args.case_id, args.platform)
    except (OSError, ValueError, KeyError) as exc:
        print(f"replay-snippets: {exc}", file=sys.stderr)
        return 2
    counts = {"OK": 0, "MISMATCH": 0, "CANDIDATE-ONLY": 0, "INSPECT-ONLY": 0}
    extra_counts = {
        key: {"OK": 0, "MISMATCH": 0}
        for key in ("distribution", "sessions", "FRR", "license actions", "monitor operations")
    }
    examples = []
    workflows_passed = 0
    for case, mismatches in zip(cases, ordered_results(replay, cases, args.jobs), strict=True):
        if "workflow" in case and not mismatches:
            workflows_passed += 1
        if case["collection"] in extra_counts:
            extra_counts[case["collection"]]["MISMATCH" if mismatches else "OK"] += 1
            if mismatches and len(examples) < 12:
                examples.append(f"{case['platform']}/{case['id']}={','.join(mismatches)}")
            continue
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
        f"replayed {sum(counts.values())} snippets: "
        + " ".join(f"{name}={count}" for name, count in counts.items())
    )
    if workflows_passed:
        print(f"separate workflow checks passed for {workflows_passed} of the snippets above")
    for collection, totals in extra_counts.items():
        total = sum(totals.values())
        if total:
            print(
                f"replayed {total} {collection.removesuffix('s')} snippets: "
                + " ".join(f"{name}={count}" for name, count in totals.items())
            )
    if examples:
        print("mismatches: " + "; ".join(examples))
    return int(bool(counts["MISMATCH"]) or any(t["MISMATCH"] for t in extra_counts.values()))


if __name__ == "__main__":
    raise SystemExit(main())
