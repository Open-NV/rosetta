"""Select release evidence, open checks and native examples for an offline lab plan."""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

INVENTORY = Path(__file__).resolve().parents[1] / "inventory"
ETHERNET_WAN = (
    "Ethernet WAN",
    "Ethernet identity",
    "Routed Ethernet",
    "802.1Q subinterfaces",
    "LACP",
    "IPv4 addressing",
    "Static routes",
    "Active probes",
    "RIP and RIPng",
    "MACsec policy",
    "MACsec forwarding",
)
PLANS = {
    "V": "virtual candidate",
    "T": "vendor virtual test for a subset",
    "P": "partial virtual coverage",
    "C": "controller or managed environment",
    "H": "hardware required",
    "X": "documented virtual limitation",
    "N": "documented platform limitation",
    "?": "applicability unresolved",
    "-": "outside current scope",
}
SUPPLEMENTAL = (
    "operational_examples",
    "host_file_examples",
    "setup_cli_examples",
    "manager_examples",
    "distribution_case_ids",
    "frr_file_examples",
    "controller_files",
    "macsec_variant_ids",
    "supplemental_files",
)


def _rows(directory, name):
    with (directory / name).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream, delimiter="|" if name.endswith(".psv") else ","))


def _select(values, available, kind):
    selected = set(values or available)
    if not selected or selected - available:
        raise ValueError(f"Unknown or empty {kind} selection")
    return selected


def build(features, platforms=None, *, directory=INVENTORY):
    """Join checked-in inventory indices without changing measurements or contacting a guest."""
    rows = _rows(directory, "gaps.csv")
    if not features:
        raise ValueError("Select at least one feature")
    features = _select(features, {r["feature"] for r in rows}, "feature")
    platforms = _select(platforms, {r["platform"] for r in rows}, "platform")
    evidence = dict(enumerate(_rows(directory, "virtual-evidence.psv"), 2))
    cases = defaultdict(list)
    for case in _rows(directory, "case-review.csv"):
        key = case["platform"], case["feature"]
        if key[0] in platforms and key[1] in features:
            cases[key].append(case)

    selected = []
    seen = set()
    counts = Counter()
    for row in rows:
        key = platform, feature = row["platform"], row["feature"]
        if platform not in platforms or feature not in features:
            continue
        if key in seen:
            raise ValueError("Repeated feature and platform")
        seen.add(key)
        plan = row["lab_plan"]
        records = []
        for line in row["evidence_lines"].split():
            record = evidence.get(int(line))
            if (
                not record
                or record["platform"] != platform
                or feature not in [s.strip() for s in record["feature"].split(",")]
            ):
                raise ValueError("Evidence index is stale. Regenerate the inventory.")
            source = record["source"]
            if source.startswith("../"):
                source = source[3:]
            records.append(
                {
                    "line": int(line),
                    "image": record["image"],
                    "status": record["evidence"],
                    "scope": record["scope"],
                    "source": source,
                }
            )
        examples = cases[key]
        primary = "native example" if examples else "missing"
        if any(example["round_trip"] == "yes" for example in examples):
            primary = "typed fragment"
        if row["primary_case"] != primary or any(
            example["lab_plan"] != plan for example in examples
        ):
            raise ValueError("Case index is stale. Regenerate the inventory.")
        counts[plan] += 1
        selected.append(
            {
                "platform": platform,
                "feature": feature,
                "plan": plan,
                "requirement": PLANS[plan],
                "objective": row["lab_objective"],
                "open_checks": row["open_checks"].split(" / ") if row["open_checks"] else [],
                "primary_case": row["primary_case"],
                "cases": [
                    {
                        k: v
                        for k, v in item.items()
                        if k not in {"platform", "domain", "feature", "lab_plan"}
                    }
                    for item in examples
                ],
                "supplemental": {k: row[k].split() for k in SUPPLEMENTAL if row[k]},
                "evidence": records,
            }
        )
    if len(seen) != len(features) * len(platforms):
        raise ValueError("Missing requested feature and platform")
    return {
        "scope": "Offline lab plan only. Verify the target release, dependencies and behavior before deployment.",
        "combinations": len(selected),
        "by_plan": dict(sorted(counts.items())),
        "rows": selected,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--platform", action="append", help="Exact profile ID, repeatable. Defaults to all eight."
    )
    parser.add_argument(
        "--feature", action="append", help="Exact inventory feature name, repeatable"
    )
    parser.add_argument(
        "--ethernet-wan", action="store_true", help="Include the Ethernet partner handoff checklist"
    )
    args = parser.parse_args()
    features = list(ETHERNET_WAN) if args.ethernet_wan else []
    features.extend(args.feature or [])
    try:
        report = build(features, args.platform)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
