"""Review guidance must match an exact, still-untyped configuration."""

import csv

import pytest

from tools.case_review import INV, untyped_reviews


def inputs():
    with (INV / "case-review.csv").open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def test_each_untyped_example_has_one_check_until_it_gains_another_handler():
    rows = inputs()
    notes = untyped_reviews(rows)
    assert {item["group"] for item in notes.values()} == {
        "requires review",
        "retain rejection",
        "synthetic value",
    }
    assert set(notes) == {
        (r["platform"], r["collection"], r["id"])
        for r in rows
        if r["round_trip"] == "no" and not r["special_handling"]
    }


@pytest.mark.parametrize(
    "change",
    [
        "typed",
        "special",
        "changed",
        "lost",
        "duplicate",
        "extra",
        "blank",
        "unknown",
        "unsafe",
        "multiline",
        "header",
    ],
)
def test_untyped_register_rejects_drift(tmp_path, change):
    primary = inputs()
    with (INV / "untyped-review.csv").open(encoding="utf-8", newline="") as source:
        notes = list(csv.DictReader(source))
    first = notes[0]
    (hit,) = (r for r in primary if r["id"] == first["id"] and r["fixture"] == first["fixture"])
    if change == "typed":
        hit["round_trip"] = "yes"
    if change == "special":
        hit["special_handling"] = "XR transaction"
    if change == "changed":
        hit["native_sha256"] = "f" * 64
    if change == "lost":
        del notes[-1]
    if change == "duplicate":
        notes.append(first)
    if change == "blank":
        first["isolated_check"] = ""
    if change == "unknown":
        first["review_group"] = "device accepted"
    if change == "unsafe":
        first["isolated_check"] = "=1+2"
    if change == "multiline":
        first["isolated_check"] = "first\nsecond"
    path = tmp_path / "review.csv"
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(list(first)[::-1] if change == "header" else first.keys())
        if change == "extra":
            writer.writerow([*first.values(), "unexpected"])
        writer.writerows(row.values() for row in notes)
    with pytest.raises(ValueError, match="untyped review"):
        untyped_reviews(primary, path)
