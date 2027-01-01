"""Compare each cEOS access test to the same case from a fresh switch."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from .reuse import plan

STANDALONE = Path(__file__).resolve().parents[3] / "fixtures/captures/eos"
BASELINES = {
    "eos-standard-acl-v1": "standard-acl/trial-1.json",
    "eos-pvlan-v1": "pvlan/trial-1.json",
    "eos-icmp6-v1": "icmp6/trial-1/observations.json",
    "eos-icmp6-v2": "icmp6/trial-2/observations.json",
    "eos-icmp6-v3": "icmp6/trial-3/observations.json",
    "eos-route-metric-v1": "route-metric/trial-1.json",
    "eos-route-metric-v2": "route-metric/trial-2.json",
    "eos-prefix-limits-v1": "prefix-boundaries/trial-1.json",
    "eos-prefix-limits-v2": "prefix-boundaries/trial-2.json",
    "eos-rip-filters-v2": "rip-filters/trial-2.json",
    "eos-ospfv3-v2": "ospfv3/trial-4.json",
    "eos-pbr-v2": "pbr/trial-4.json",
    "eos-pbr-numbered-v1": "pbr/trial-5.json",
}


def outcomes(report):
    """Retain every command and response classification. Only retry counts can vary."""
    entries = {}
    for case in report["cases"]:
        key = case["id"]
        if key in entries:
            raise ValueError("Duplicate case")
        commands = [{k: v for k, v in cmd.items() if k != "attempts"} for cmd in case["commands"]]
        entries[key] = dict(case, commands=commands)
    return entries


def differences(current):
    name = current["case_set_id"]
    previous = json.loads((STANDALONE / BASELINES[name]).read_bytes())
    if previous["case_set_id"] != name:
        raise ValueError("Incorrect cEOS baseline")
    before, after = outcomes(previous), outcomes(current)
    return [
        f"{name}/{key}"
        for key in sorted(before.keys() | after.keys())
        if before.get(key) != after.get(key)
    ]


def counts(names, captures, validate):
    files = sorted((captures / "campaign").glob("campaign-*.json"))
    if len(files) != len(names):
        raise ValueError("Missing or extra cEOS campaign reports")
    reports = []
    for report in files:
        validate(report)
        reports.append(json.loads(report.read_bytes()))
    cases = [case for data in reports for case in data["cases"]]
    passed = sum(row["status"] == "passed" for row in cases)
    totals = {"passed": passed, "failed": len(cases) - passed}
    if len(names) > 1:
        expected = plan(names)
        observed = {d["case_set_id"] for d in reports}
        failures = {d["case_set_id"] for d in reports if d["overall_status"] == "mismatches"}
        summary = json.loads((captures / "restores.json").read_bytes())
        if observed != set(expected) or summary != {
            "case_sets": expected,
            "verified_restores": len(names),
            "mismatches": [name for name in expected if name in failures],
        }:
            raise ValueError("Unverified cEOS restore sequence")
        totals["verified_restores"] = len(names)
        totals["changed_cases"] = sorted(key for data in reports for key in differences(data))
    return totals


if __name__ == "__main__":
    from .validate_report import validate_report

    print(json.dumps(counts(sys.argv[2:], Path(sys.argv[1]), validate_report)))
