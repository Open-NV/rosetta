"""Build a self-contained offline feature inventory from the checked-in evidence."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from pathlib import Path

if __package__:
    from .case_review import GROUPS, key, untyped_reviews
    from .case_review import examples as read_examples
    from .evidence import matrix
    from .inventory import BASE, HEADINGS, INV, LEGEND, PLATFORMS, read_features
    from .operations import index as operation_index
    from .qualification import build as qualification_build
    from .qualification import distribution_cases
    from .research_notes import load as load_research_notes
else:
    from case_review import GROUPS, key, untyped_reviews
    from case_review import examples as read_examples
    from evidence import matrix
    from operations import index as operation_index
    from qualification import build as qualification_build
    from qualification import distribution_cases
    from research_notes import load as load_research_notes

    from inventory import BASE, HEADINGS, INV, LEGEND, PLATFORMS, read_features


def payload():
    features = read_features()
    feature_matrix = matrix(features)
    operation_cases = operation_index()
    qualification_csv, _ = qualification_build(feature_matrix, operation_cases)
    qualifications = {
        (row["platform"], row["feature"]): row
        for row in csv.DictReader(io.StringIO(qualification_csv))
    }
    variants = {r["feature"]: r["variations and evidence to collect"] for r in features}
    research_notes = load_research_notes()
    with (INV / "virtual-evidence.psv").open() as stream:
        sources = dict(enumerate(csv.DictReader(stream, delimiter="|"), start=2))
    cases = read_examples()
    distribution = {}
    for case in distribution_cases():
        distribution.setdefault(case["feature"], []).append(case)
    with (INV / "case-review.csv").open() as stream:
        reviewed = {key(r): r for r in csv.DictReader(stream)}
    checks = untyped_reviews(reviewed.values())
    entries = []
    for row in csv.DictReader(io.StringIO(feature_matrix)):
        p = row["platform"]
        qualification = qualifications[p, row["feature"]]
        examples = []
        for column, (category, label) in GROUPS.items():
            for name in row[column].split():
                lookup = p, category, name
                example = cases.pop(lookup)
                check = reviewed.pop(lookup)
                if (
                    check["feature"] != row["feature"]
                    or check["native_sha256"]
                    != hashlib.sha256(example["native"].encode()).hexdigest()
                ):
                    raise ValueError("Stale review. Run make inventory")
                examples.append(
                    {
                        "status": label,
                        **example,
                        "round_trip": check["round_trip"] == "yes",
                        "offline_pass": check["offline_pass"] == "yes",
                        "handling": check["special_handling"],
                        "untyped_review": checks.get(lookup),
                        "issues": check["review_codes"].split(),
                        "missing": check["missing_references"].split(),
                    }
                )
        entries.append(
            {
                "p": p,
                "feature": row["feature"],
                "research_note": research_notes.get((p, row["feature"])),
                "domain": row["domain"],
                "plan": row["lab_plan"],
                "refs": [int(s) for s in row["virtual_evidence_lines"].split()],
                "examples": examples,
                "primary_case": qualification["primary_case"],
                "coverage": ""
                if row["lab_plan"] in {"N", "-"}
                else {
                    "missing": "missing",
                    "native example": "native-only",
                    "typed fragment": "typed",
                }[qualification["primary_case"]],
                "typed_hardware": qualification["typed_hardware_or_controller_cases"].split(),
                "lab_objective": qualification["lab_objective"],
                "open_checks": [item for item in qualification["open_checks"].split(" / ") if item],
                "operations": [item["id"] for item in operation_cases.get((p, row["feature"]), [])],
                "host_files": qualification["host_file_examples"].split(),
                "setup_cli": qualification["setup_cli_examples"].split(),
                "manager_files": qualification["manager_examples"].split(),
                "controller_files": qualification["controller_files"].split(),
                "macsec_variants": qualification["macsec_variant_ids"].split(),
                "distribution_cases": qualification["distribution_case_ids"].split(),
                "distribution_examples": distribution.get(row["feature"], [])
                if p == "sonic"
                else [],
                "frr_files": qualification["frr_file_examples"].split(),
                "supplements": [
                    {"path": path, "text": (BASE / path).read_text(encoding="utf-8")}
                    for path in qualification["supplemental_files"].split()
                ],
            }
        )
    if set(distribution) - set(variants):
        raise ValueError("Unmapped distribution feature")
    if cases or reviewed:
        raise ValueError("Unmapped inventory examples")
    return {
        "names": dict(zip(PLATFORMS, HEADINGS, strict=True)),
        "variants": variants,
        "legend": LEGEND,
        "sources": sources,
        "rows": entries,
    }


def render(data):
    # Escape markup even when a synthetic native configuration contains HTML.
    raw = json.dumps(data, separators=(",", ":"), ensure_ascii=True).replace("<", r"\u003c")
    template = Path(__file__).with_name("explorer.html").read_text()
    return template.replace("__ROSETTA_DATA__", raw)


if __name__ == "__main__":
    target = INV / "explorer.html"
    target.write_text(render(payload()))
    print(target.relative_to(BASE))
