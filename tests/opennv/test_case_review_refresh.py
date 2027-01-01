import csv
import sys

import pytest

from tools import case_review as module


def _fixture(tmp_path, monkeypatch):
    monkeypatch.setattr(module, "INV", tmp_path)
    monkeypatch.setattr(module, "PLATFORMS", ("eos", "nxos"))
    matrix = []
    cases = {}
    for platform, name in (("eos", "eos-one"), ("nxos", "nxos-one")):
        row = {"platform": platform, "domain": "System", "feature": "Hostname", "lab_plan": "V"}
        row.update({field: "" for field in module.GROUPS})
        row["typed_vectors"] = name
        matrix.append(row)
        cases[(platform, "typed", name)] = {
            "id": name,
            "native": f"hostname {name}\n",
            "source": "https://example.test/source",
        }
    with (tmp_path / "matrix.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=matrix[0].keys())
        writer.writeheader()
        writer.writerows(matrix)
    monkeypatch.setattr(module, "examples", lambda: dict(cases))
    monkeypatch.setattr(module, "untyped_reviews", lambda rows: {})
    monkeypatch.setattr(module, "report", lambda matrix, rows: "summary\n")

    def checked(item):
        row, field, collection, case = item
        return {
            "platform": row["platform"],
            "domain": row["domain"],
            "feature": row["feature"],
            "lab_plan": row["lab_plan"],
            "collection": collection,
            "id": case["id"],
            "fixture": f"fixtures/{collection}/{row['platform']}.json",
            "native_sha256": module.hashlib.sha256(case["native"].encode()).hexdigest(),
            "round_trip": "yes",
            "offline_pass": "yes",
            "special_handling": "",
            "review_codes": "",
            "missing_references": "",
            "source": case["source"],
        }

    monkeypatch.setattr(module, "review_one", checked)
    prior = [
        checked(
            (row, "typed_vectors", "typed", cases[(row["platform"], "typed", row["typed_vectors"])])
        )
        for row in matrix
    ]
    with (tmp_path / "case-review.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=module.FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(prior)


def test_platform_refresh_rechecks_selected_and_reuses_valid_other_rows(tmp_path, monkeypatch):
    _fixture(tmp_path, monkeypatch)
    recorded = []
    original = module.review_one

    def track(item):
        recorded.append(item[0]["platform"])
        return original(item)

    monkeypatch.setattr(module, "review_one", track)
    results = module.build(platforms=["eos"])
    assert recorded == ["eos"]
    assert results == module.build()
    rows = list(csv.DictReader(results["case-review.csv"].splitlines()))
    assert [row["platform"] for row in rows] == ["eos", "nxos"]
    assert results["case-review.md"] == "summary\n"


@pytest.mark.parametrize(
    "change",
    [
        "native_sha256",
        "source",
        "feature",
        "fixture",
        "round_trip",
        "offline_pass",
        "lab_plan",
        "domain",
    ],
)
def test_platform_refresh_rejects_stale_unselected_rows(tmp_path, monkeypatch, change):
    _fixture(tmp_path, monkeypatch)
    path = tmp_path / "case-review.csv"
    with path.open() as stream:
        rows = list(csv.DictReader(stream))
    rows[1][change] = "stale"
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=module.FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    with pytest.raises(ValueError):
        module.build(platforms=["eos"])


@pytest.mark.parametrize("mutation", ["missing", "duplicate", "extra", "unsafe", "truncated"])
def test_platform_refresh_refuses_an_unusable_prior_report(tmp_path, monkeypatch, mutation):
    _fixture(tmp_path, monkeypatch)
    path = tmp_path / "case-review.csv"
    with path.open() as stream:
        rows = list(csv.reader(stream))
    if mutation == "missing":
        rows.pop()
    elif mutation == "duplicate":
        rows.append(rows[-1])
    elif mutation == "extra":
        row = list(rows[-1])
        row[rows[0].index("id")] = "nxos-extra"
        rows.append(row)
    elif mutation == "unsafe":
        rows[-1][rows[0].index("review_codes")] = " =example"
    else:
        rows[-1].pop()
    with path.open("w", newline="") as stream:
        csv.writer(stream).writerows(rows)
    with pytest.raises(ValueError):
        module.build(platforms=["eos"])


def test_full_check_never_reuses_prior_coverage(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["case_review", "--platform", "eos", "--check"])
    with pytest.raises(SystemExit) as error:
        module.main()
    assert error.value.code == 2
