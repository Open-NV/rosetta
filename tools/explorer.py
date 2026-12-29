"""Build a self-contained offline feature inventory from the checked-in evidence."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path

if __package__:
    from .evidence import matrix
    from .inventory import BASE, HEADINGS, INV, LEGEND, PLATFORMS, read_features
    from .operations import index as operation_index
    from .qualification import build as qualification_build
else:
    from evidence import matrix
    from operations import index as operation_index
    from qualification import build as qualification_build

    from inventory import BASE, HEADINGS, INV, LEGEND, PLATFORMS, read_features

GROUPS = {
    "typed_vectors": ("typed", "Typed vector"),
    "typed_research": ("research", "Typed research"),
    "candidate_only_research": ("research", "XR candidate"),
    "inspect_only_research": ("research", "Inspection only"),
    "hardware_or_controller_cases": ("hardware", "Hardware or controller"),
}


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
    with (INV / "virtual-evidence.psv").open() as stream:
        sources = dict(enumerate(csv.DictReader(stream, delimiter="|"), start=2))
    cases = {}
    for platform in PLATFORMS:
        for category in ("typed", "research", "hardware"):
            path = BASE / f"fixtures/{category}/{platform}.json"
            for row in json.loads(path.read_text()):
                cases[platform, category, row["id"]] = row

    entries = []
    for row in csv.DictReader(io.StringIO(feature_matrix)):
        p = row["platform"]
        qualification = qualifications[p, row["feature"]]
        examples = []
        for key, (category, label) in GROUPS.items():
            for name in row[key].split():
                examples.append({"status": label, **cases.pop((p, category, name))})
        entries.append(
            {
                "p": p,
                "feature": row["feature"],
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
                "distribution_cases": qualification["distribution_case_ids"].split(),
                "frr_files": qualification["frr_file_examples"].split(),
            }
        )
    if cases:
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
