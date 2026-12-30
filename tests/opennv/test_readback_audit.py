"""Compare the committed pairs, fail on any new mismatch or disappearing negative result."""

import csv
from pathlib import Path

from tools.readback_audit import compare_records, summary

ROOT = Path(__file__).resolve().parents[2]


def test_all_archived_pairs_match_or_have_explicit_exceptions():
    with (ROOT / "inventory/readback-exceptions.psv").open(encoding="utf-8") as stream:
        ledger = list(csv.DictReader(stream, delimiter="|"))
    expected = {"fixtures/captures/" + row["record"]: row["expected"] for row in ledger}
    assert len(expected) == len(ledger)
    assert all(
        row["scope"].strip() and row["expected"] in {"different", "unavailable"} for row in ledger
    )
    rows = list(compare_records())
    assert len(rows) == len({r.record for r in rows})
    actual = {
        r.record: r.comparison
        for r in rows
        if r.comparison not in {"identical", "equivalent-model"}
    }
    assert actual == expected
    assert not any(r.offline_pass for r in rows if r.record in expected)
    for row in rows:
        if row.comparison in {"identical", "equivalent-model"}:
            assert row.candidate_round_trip and row.observed_round_trip, row.record
    bfd = [r for r in rows if "/vyos/bfd-static/" in r.record]
    assert len(bfd) == 2 and bfd[0].observed_sha256 == bfd[1].observed_sha256
    paths = [r for r in rows if "/vyos/staticpaths/" in r.record]
    assert len(paths) == 1
    assert all(r.comparison == "equivalent-model" and not r.offline_pass for r in bfd + paths)
    transit = [r for r in rows if "/vyos/urpf/" in r.record]
    assert len(transit) == 4 and all(r.comparison == "equivalent-model" for r in transit)
    assert transit[0].observed_sha256 == transit[-1].observed_sha256
    assert len({r.input_sha256 for r in transit}) == 3
    overrides = [r for r in rows if "/vyos/rpfpolicy/" in r.record]
    assert len(overrides) == 4 and all(r.comparison == "equivalent-model" for r in overrides)
    assert (
        len({r.input_sha256 for r in overrides}) == len({r.observed_sha256 for r in overrides}) == 4
    )
    # A lower bound catches lost directories or accidental changes to the discovery rules.
    totals = summary(rows)
    for name, n in {"sonic": 367, "vyos": 52, "iosxe": 3, "eos": 2}.items():
        assert totals[name]["total"] >= n
    assert not any("c8000v-trial-11/" in row.record for row in rows)


def test_digest_comparison_keeps_missing_key_and_json_type_changes_distinct(tmp_path):
    import json

    directory = tmp_path / "fixtures/captures/sonic"
    directory.mkdir(parents=True)
    path = directory / "capture.json"
    for before, after in [
        ({"hostname": "device1"}, {"hostname": "device2"}),
        ({"hostname": "device1"}, {"hostname": True}),
        ({"hostname": "device1"}, {}),
    ]:
        path.write_text(
            json.dumps(
                {
                    "expected_config": {"DEVICE_METADATA": {"localhost": before}},
                    "sanitized_readback_config": {"DEVICE_METADATA": {"localhost": after}},
                }
            )
        )
        (row,) = compare_records(tmp_path)
        assert not row.offline_pass and row.input_sha256 != row.observed_sha256
        assert "device1" not in repr(row)
