import csv
import io
import re
from pathlib import Path

from tools.qualification import build, native_only_section

BASE = Path(__file__).resolve().parents[2]


def test_native_examples_distinguish_workflows_from_negative_evidence():
    generated, document = build((BASE / "inventory/matrix.csv").read_text())
    native = [
        row
        for row in csv.DictReader(io.StringIO(generated))
        if row["primary_case"] == "native example" and row["lab_plan"] not in {"N", "-"}
    ]
    section = document.split("## Examples outside normal device configuration", 1)[1].split(
        "\n## ", 1
    )[0]
    parsed = re.findall(r"^\| (\w+) \| \[([^\]]+)\]\(([^)]+)\) \| ([^|]+) \|", section, re.M)
    assert {(p, f) for p, f, _, _ in parsed} == {(r["platform"], r["feature"]) for r in native}
    assert {(p, f) for p, f, _, kind in parsed if kind == "Negative example"} == {
        ("ios", "OTV"),
        ("iosxe_sdwan", "Reverse path validation"),
    }
    for _, _, path, _ in parsed:
        assert (BASE / "inventory" / path.split("#")[0]).is_file()


def test_unknown_examples_get_no_automatic_credit():
    row = {"platform": "future", "feature": "New workflow", "primary_case": "native example"}
    assert "Separate review" in "\n".join(native_only_section([row]))
    assert native_only_section([{**row, "lab_plan": "N"}]) == []
    assert native_only_section([{**row, "primary_case": "typed fragment"}]) == []
