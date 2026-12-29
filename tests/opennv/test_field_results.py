"""A private register must match the original scope, fixture and verification instructions."""

import csv
import json

import pytest

from tools import field_checks, field_results

FLAGS = ["--platform", "iosxe", "--feature", "MACsec forwarding"]
FILTERS = {"platforms": ["iosxe"], "features": ["MACsec forwarding"]}
RECORDED = dict(
    test_release="lab-release",
    sku="lab-sku",
    result="pass",
    sanitized_evidence_ref="private-reference",
    rollback_verified="yes",
    date="2024-02-29",
    notes="private note, including\nnewlines",
)


def write(path, rows, fields=field_checks.OUTPUT_FIELDS):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(fields)
        for row in rows:
            writer.writerow([row[k] for k in fields])


@pytest.fixture
def register(tmp_path):
    path = tmp_path / "private-location.csv"
    rows = field_checks.build_rows(**FILTERS)
    assert len(rows) > 1
    return path, [{**row, **RECORDED} for row in rows]


def test_original_export_is_pending_and_unchanged(register, capsys):
    path, rows = register
    field_checks.export(path, **FILTERS)
    before = path.read_bytes()
    assert field_results.main([str(path), *FLAGS]) == 1
    report = json.loads(capsys.readouterr().out)
    assert report["selected"] == report["results"]["pending"] == len(rows)
    assert path.read_bytes() == before


def test_reported_pass_does_not_disclose_details_or_waive_offline_review(register, capsys):
    path, rows = register
    write(path, rows[::-1])
    assert field_results.main([str(path), *FLAGS]) == 0
    output = capsys.readouterr().out
    assert all(value not in output for value in ("private", "lab-sku", "lab-release", "2024-02"))
    report = json.loads(output)
    assert "unverified" in report["scope"]
    assert report["open_field_checks"] == []
    assert report["results"]["pass"] == len(rows)
    assert report["offline_review_required"] == sum(row["offline_pass"] != "yes" for row in rows)


@pytest.mark.parametrize(
    ("changes", "issues"),
    [
        ({"result": "fail", "rollback_verified": "no"}, ["fail", "rollback-unverified"]),
        ({"result": "blocked"}, ["blocked"]),
        ({"rollback_verified": "no"}, ["rollback-unverified"]),
        ({"rollback_verified": "unknown"}, ["invalid"]),
        ({"result": "ok"}, ["invalid"]),
        ({"notes": " =FORMULA()"}, ["invalid"]),
        ({"date": "2025-02-29"}, ["invalid"]),
        ({"date": "20240229"}, ["invalid"]),
        ({"date": "2999-01-01"}, ["invalid"]),
        *[
            ({field: " "}, ["incomplete"])
            for field in field_checks.BLANK_FIELDS
            if field != "notes"
        ],
    ],
)
def test_open_results_are_actionable_without_echoing_input(register, capsys, changes, issues):
    path, rows = register
    rows[0].update(changes)
    write(path, rows)
    assert field_results.main([str(path), *FLAGS]) == 1
    output = capsys.readouterr().out
    assert "private" not in output and "FORMULA" not in output
    assert json.loads(output)["open_field_checks"] == [
        {"platform": "iosxe", "id": rows[0]["id"], "issues": issues}
    ]


@pytest.mark.parametrize("field", field_checks.INPUT_FIELDS)
def test_immutable_case_data_cannot_be_changed(register, field, capsys):
    path, rows = register
    rows[0][field] = "private-value"
    write(path, rows)
    with pytest.raises(SystemExit) as error:
        field_results.main([str(path), *FLAGS])
    assert error.value.code == 2
    result = capsys.readouterr()
    assert not result.out and "private" not in result.err


@pytest.mark.parametrize(
    "kind", ["duplicate", "omitted", "scope", "header", "extra", "short", "utf8", "quote"]
)
def test_rejects_wrong_scope_or_malformed_input(register, kind, capsys):
    path, rows = register
    flags = FLAGS
    fields = field_checks.OUTPUT_FIELDS
    if kind == "duplicate":
        rows[-1] = rows[0]
    if kind == "omitted":
        rows.pop()
    if kind == "scope":
        flags = []
    if kind == "header":
        fields = (*fields[:-1], fields[0])
    write(path, rows, fields)
    with path.open("ab") as stream:
        stream.write(
            {
                "extra": b"," * len(fields) + b"\n",
                "short": b"private\n",
                "utf8": b"\xffprivate\n",
                "quote": b'"private',
            }.get(kind, b"")
        )
    with pytest.raises(SystemExit) as error:
        field_results.main([str(path), *flags])
    assert error.value.code == 2
    result = capsys.readouterr()
    assert not result.out and "private" not in result.err
