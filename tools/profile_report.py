"""Generate one navigable evidence table per operating profile for GitHub readers."""

from __future__ import annotations

import csv
import io
import json
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
COLUMNS = (
    ("typed_vectors", "typed", "Vector"),
    ("typed_research", "research", "Strict"),
    ("candidate_only_research", "research", "Candidate"),
    ("inspect_only_research", "research", "Inspect"),
    ("hardware_or_controller_cases", "hardware", "Plan"),
)


def fixture_lines(platform, category):
    # Native examples can themselves contain IDs. Index only the outer records.
    path = BASE / f"fixtures/{category}/{platform}.json"
    body = path.read_text()
    lines = {
        json.loads(line.strip().removeprefix('"id": ').removesuffix(",")): index
        for index, line in enumerate(body.splitlines(), 1)
        if line.startswith('    "id": ')
    }
    if lines.keys() != {case["id"] for case in json.loads(body)}:
        raise ValueError(f"Missing example line references for {platform}/{category}")
    return lines


def profiles(matrix_csv, rows, references, legend, hints):
    all_rows = list(csv.DictReader(io.StringIO(matrix_csv)))
    with (BASE / "inventory/virtual-evidence.psv").open() as stream:
        sources = dict(enumerate(csv.DictReader(stream, delimiter="|"), 2))
    variations = {row["feature"]: row["variations and evidence to collect"] for row in rows}
    for platform, (name, image) in references.items():
        features = [row for row in all_rows if row["platform"] == platform]
        plans = Counter(row["lab_plan"] for row in features)
        examples = sum(any(row[key] for key, _, _ in COLUMNS) for row in features)
        strict = sum(bool(row["typed_vectors"] or row["typed_research"]) for row in features)
        readbacks = sum("local-readback" in row["image_evidence"] for row in features)
        sections = [
            f"# {name}",
            "",
            f"[All platforms](../README.md) · [Release notes and references](../../docs/platforms/{platform}.md) · [Lab status](../../lab/README.md) · [Raw matrix](../matrix.csv)",
            "",
            f"Lab target — {image}.",
            "",
            f"Of {len(features)} feature families, **{examples}** have primary examples, **{strict}** have strict offline cases and **{readbacks}** have at least one local readback. Counts overlap. One successful case cannot qualify a whole family, release or platform.",
            "",
            "| Plan | Families | Evidence needed or available |",
            "|---|---:|---|",
            *[
                f"| {k} | {plans[k]} | {description} |"
                for k, description in legend.items()
                if plans[k]
            ],
            "",
            "The lab plan estimates testability. A blank evidence entry leaves vendor support unverified here. The link beside each grade gives the exact image, scope and source. A readback confirms only the recorded values in that session.",
            "",
            "The [schema lookup](../schema/search.md) is a keyword search across selected upstream configuration models. Matches may be references or shared definitions. They do not establish device or translator support.",
            "",
            "Example links open the first case in each group. Vector includes independent expected model data. Strict means a documented example passes typed parsing and rendering. Candidate covers a separate XR commit boundary. Inspect preserves native syntax only. Plan needs hardware or controller verification. Counts include only primary objectives.",
            "",
        ]
        indexes = {cat: fixture_lines(platform, cat) for cat in ("typed", "research", "hardware")}
        used = set()
        for domain in dict.fromkeys(row["domain"] for row in features):
            sections += [
                f"## {domain}",
                "",
                "| Feature | Plan | Image or platform evidence | Schema lookup | Examples | Variations to investigate |",
                "|---|---|---|---|---|---|",
            ]
            for row in features:
                if row["domain"] != domain:
                    continue
                feature = row["feature"]
                evidence = []
                for ref in map(int, row["virtual_evidence_lines"].split()):
                    source = sources[ref]
                    used.add(ref)
                    evidence.append(f"[{source['evidence']} {ref}](#source-{ref})")
                hint = hints.get((platform, feature))
                lookup = f"[Path](../schema/search.md#match-{hint[0]})" if hint else "—"
                groups = []
                for key, cat, label in COLUMNS:
                    ids = row[key].split()
                    if ids:
                        first = min(indexes[cat][key] for key in ids)
                        groups.append(
                            f"[{label} {len(ids)}](../../fixtures/{cat}/{platform}.json#L{first})"
                        )
                sections.append(
                    f"| {feature} | {row['lab_plan']} | {' · '.join(evidence) or '—'} | {lookup} | {' · '.join(groups) or '—'} | {variations[feature]} |"
                )
            sections.append("")
        sections += ["## Image and platform evidence", ""]
        for ref in sorted(used):
            record = sources[ref]
            url = record["source"]
            if url.startswith("../"):
                url = "../" + url
            sections += [
                f"### Source {ref}",
                "",
                f"**{record['evidence']}** · [{record['image']}]({url})",
                "",
                record["scope"],
                "",
            ]
        if not used:
            sections += ["No separate image evidence has been registered.", ""]
        yield BASE / f"inventory/platforms/{platform}.md", "\n".join(sections)
