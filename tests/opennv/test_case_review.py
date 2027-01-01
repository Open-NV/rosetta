"""Per-example results cannot be inferred from the best example in a family."""

import csv
import io
from collections import Counter

from tools.case_review import CAPTURE_PLANS, CHANGE_MARKERS, INV, TEMPLATES, build, key


def test_all_primary_example_results_are_current():
    results = build(jobs=None)
    for name, expected in results.items():
        assert (INV / name).read_text() == expected
    rows = list(csv.DictReader(io.StringIO(results["case-review.csv"])))
    assert len(rows) == len({key(row) for row in rows})
    assert {row["collection"] for row in rows} == {"research", "typed", "hardware"}
    groups = Counter()
    for row in rows:
        assert row["round_trip"] in {"yes", "no"}
        typed = row["round_trip"] == "yes"
        missing = bool(row["missing_references"])
        flagged = bool(row["review_codes"])
        assert (row["offline_pass"] == "yes") == (typed and not missing and not flagged)
        groups[typed, missing, flagged] += 1
        if row["special_handling"]:
            assert not typed and row["offline_pass"] == "no"
            if row["special_handling"] == "Controller policy":
                assert row["platform"] == "iosxe_sdwan"
                assert row["collection"] == (
                    "research" if row["id"] == "iosxe-sdwan-sig-action" else "hardware"
                )
            else:
                assert row["collection"] == (
                    "hardware"
                    if row["special_handling"]
                    in {"XR administration", "Stack election", "SD-WAN transaction"}
                    else "research"
                )
        if row["special_handling"] == "SD-WAN transaction":
            assert row["id"] == "iosxe-sdwan-system-preview"
        if row["special_handling"] == "XR transaction":
            assert row["platform"] == "iosxr"
        assert len(row["native_sha256"]) == 64
        assert row["fixture"].endswith(f"/{row['collection']}/{row['platform']}.json")
    assert all((True, m, f) in groups for m in (False, True) for f in (False, True))
    assert {
        (r["platform"], r["id"]) for r in rows if r["special_handling"] == "Stack election"
    } == {("ios", "ios-3750x-stack-priority"), ("iosxe", "iosxe-c9300-stackwise-priority")}
    assert any(r["special_handling"] == "XR transaction" for r in rows)
    admin = [r for r in rows if r["special_handling"] == "XR administration"]
    assert len(admin) >= 8
    assert all(r["platform"] == "iosxr" and r["collection"] == "hardware" for r in admin)
    assert {
        (r["platform"], r["id"])
        for r in rows
        if r["special_handling"] == "MACsec placeholder template"
    } == TEMPLATES
    for group, expected in (("Capture setup", CAPTURE_PLANS), ("Change marker", CHANGE_MARKERS)):
        assert {
            (r["platform"], r["id"]) for r in rows if r["special_handling"] == group
        } == expected
    assert all(not r["special_handling"] for r in rows if r["id"] == "nxos-checkpoint-create")
