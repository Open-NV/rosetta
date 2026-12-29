"""The public MACsec worklist must replay, including all negative pairs."""

import csv
from collections import Counter
from dataclasses import replace
from itertools import combinations
from math import comb

from tools import macsec_matrix as matrix


def test_metadata_matrix_is_complete_reproducible_and_value_free():
    examples = list(matrix.endpoints())
    names = {endpoint.case for endpoint in examples}
    assert len(names) == len(examples) == 18
    assert {item.profile for item in examples} == {
        "ios",
        "iosxe",
        "iosxe_sdwan",
        "iosxr",
        "nxos",
        "eos",
        "sonic",
        "vyos",
    }
    data = matrix.render()
    assert data == matrix.REPORT.read_bytes()
    assert not any(
        token in data
        for token in (b"LAB-", b"RESERVE-", b"PRIMARY-", b"$", b"GigabitEthernet", b"GCM-AES")
    )
    rows = list(csv.DictReader(data.decode("utf-8").splitlines()))
    assert len(rows) == comb(len(names), 2)
    assert {tuple(sorted([r["left_id"], r["right_id"]])) for r in rows} == set(
        combinations(sorted(names), 2)
    )
    assert Counter(r["offline_result"] for r in rows) == {
        "metadata-aligned": 52,
        "conflict": 68,
        "outside-pair-profile": 33,
    }
    for row in rows:
        assert "key-material-and-keychain-provisioning-review-required" in row["reviews"].split()
        if "ios" in (row["left_profile"], row["right_profile"]):
            assert row["offline_result"] == "outside-pair-profile"
            assert "profile-unsupported" in row["issues"]
        elif row["offline_result"] == "metadata-aligned":
            assert not row["issues"]
        else:
            assert row["issues"] and set(row["issues"].split()) <= {
                "cipher-suite-mismatch",
                "key-server-priority-not-distinct",
            }


def test_removing_evidence_does_not_create_a_compatible_pair():
    endpoints = {ep.case: ep for ep in matrix.endpoints()}
    a, b = (endpoints[f"iosxe-macsec-fallback-{side}"] for side in ("a", "b"))
    original = matrix.compare(a, b)
    assert original["offline_result"] == "metadata-aligned"
    stripped = replace(a, native=a.native.replace(" key-server priority 12\n", ""))
    result = matrix.compare(stripped, b)
    assert result["offline_result"] == "incomplete"
    assert result["left_sha256"] != original["left_sha256"]
    assert "key-server-priority-not-explicit-on-both" in result["reviews"]
    assert not result["issues"]
