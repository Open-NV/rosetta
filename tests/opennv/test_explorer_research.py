import csv
import json
from pathlib import Path

import pytest

from tools.explorer import render
from tools.inventory import INV, read_features
from tools.research_notes import FIELDS, load


def write_notes(path: Path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, delimiter="|", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def note(**updates):
    value = {
        "platform": "eos",
        "feature": "BGP monitoring",
        "finding": "A concise scope finding.",
        "remaining": "Verify the exact platform behavior.",
        "source": "https://www.arista.com/en/um-eos/eos-bgp",
    }
    value.update(updates)
    return value


def test_research_notes_validate_pairs_duplicates_and_sources(tmp_path):
    path = tmp_path / "notes.psv"
    write_notes(
        path,
        [
            note(),
            note(
                platform="vyos",
                source="https://docs.vyos.io/en/rolling/",
                feature="BGP monitoring",
            ),
        ],
    )
    loaded = load(path)
    assert loaded[("eos", "BGP monitoring")]["finding"] == "A concise scope finding."
    assert loaded[("vyos", "BGP monitoring")]["source"] == "https://docs.vyos.io/en/rolling/"


@pytest.mark.parametrize(
    "rows",
    [
        [note(), note()],
        [note(platform="unknown")],
        [note(feature="not an inventory feature")],
        [note(finding="")],
        [note(source="http://www.arista.com/example")],
        [note(source="https://example.invalid/reference")],
        [note(source="https://user@www.arista.com/reference")],
        [note(source="https://www.arista.com:443/reference")],
    ],
)
def test_research_notes_reject_invalid_rows_and_sources(tmp_path, rows):
    path = tmp_path / "notes.psv"
    write_notes(path, rows)
    with pytest.raises(ValueError):
        load(path)


def test_research_notes_reject_malformed_header_and_extra_fields(tmp_path):
    path = tmp_path / "notes.psv"
    path.write_text("platform|feature|finding|remaining\neos|BGP|Finding|Check\n")
    with pytest.raises(ValueError, match="header"):
        load(path)
    path.write_text(
        "platform|feature|finding|remaining|source\n"
        "eos|BGP|Finding|Check|https://www.arista.com/x|unexpected\n"
    )
    with pytest.raises(ValueError, match="Malformed"):
        load(path)


def test_rendered_note_is_explicitly_supplemental_and_out_of_coverage():
    research = load()
    assert research
    pair, note_data = next(iter(research.items()))
    row = {"p": pair[0], "feature": pair[1], "coverage": "missing", "research_note": note_data}
    html = render({"rows": [row]})
    encoded = html.partition('type="application/json">')[2].partition("</script>")[0]
    embedded = json.loads(encoded)
    displayed = embedded["rows"][0]
    assert (displayed["p"], displayed["feature"]) == pair
    assert displayed["research_note"] == note_data
    assert displayed["coverage"] == "missing"
    assert "Supplemental scope note" in html
    assert "does not count as support evidence or qualification" in html
    assert "r.research_note.finding" in html


def test_empty_source_is_allowed_for_unresolved_notes(tmp_path):
    path = tmp_path / "notes.psv"
    write_notes(path, [note(source="")])
    assert load(path)[("eos", "BGP monitoring")]["source"] == ""


def test_note_pair_must_match_a_public_inventory_pair(tmp_path):
    # Every public feature is crossed with each public profile.
    known = read_features()[0]["feature"]
    path = tmp_path / "notes.psv"
    write_notes(path, [note(platform="eos", feature=known)])
    assert ("eos", known) in load(path)


def test_open_examples_have_distinct_research_and_next_checks():
    with (INV / "gaps.csv").open(encoding="utf-8", newline="") as stream:
        pending = {
            (row["platform"], row["feature"])
            for row in csv.DictReader(stream)
            if row["lab_plan"] not in ("-", "N") and row["primary_case"] == "missing"
        }
    notes = load()
    assert set(notes) == pending
    for note in notes.values():
        assert note["finding"] != note["remaining"]
