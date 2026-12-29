"""Keep the VyOS lab candidate and hash variations tied to native command paths."""

import json
from itertools import product
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.vyos_paths import require_valid

REPO = Path(__file__).resolve().parents[2]
LAB = REPO / "lab/vyos/lacp"
CASES = {
    row["id"]: row
    for row in json.loads((REPO / "fixtures/research/vyos.json").read_text())
    if row["id"].startswith("vyos-lacp-")
}
POLICIES = ("layer2", "layer2+3", "layer3+4", "encap2+3", "encap3+4")


def verify(native):
    before = require_valid(native)
    data = parse("vyos", native)
    rendered = translate("vyos", data)
    assert parse("vyos", rendered) == data
    assert len(before.commands) == len(native.splitlines()) == len(require_valid(rendered).commands)
    report = check_device("vyos", native, readback=rendered)
    assert report.comparison in ("identical", "equivalent-model")
    assert report.candidate.round_trip and not report.candidate.unresolved
    assert "vyos-bond-peer-and-hardware-review-required" in report.candidate.issues
    rows = data[ROOT]["interfaces"]["interface"]
    assert len(rows) == 1
    return rows[0]["config"]["vyos-bonding"]


def test_exact_peer_candidate_is_a_primary_case():
    native = (LAB / "candidate.set").read_text()
    assert CASES["vyos-lacp-isolated-peer"]["native"] == native
    assert len(CASES) == 11
    assert sum(len(row["native"].splitlines()) for row in CASES.values()) == 91
    assert verify(native) == {
        "mode": "802.3ad",
        "min-links": 1,
        "hash-policy": "layer2+3",
        "lacp-rate": "fast",
        "bond-member": [{"interface": "eth0"}, {"interface": "eth1"}],
    }


@pytest.mark.parametrize("policy,rate", list(product(POLICIES, ("slow", "fast"))))
def test_policy_and_rate_variations(policy, rate):
    key = "vyos-lacp-" + policy.replace("+", "-") + "-" + rate
    native = CASES[key]["native"]
    cfg = verify(native)
    assert cfg["mode"] == "802.3ad" and cfg["hash-policy"] == policy and cfg["lacp-rate"] == rate
    assert len(cfg["bond-member"]) in {2, 3, 4, 16}
    assert 0 <= cfg["min-links"] <= len(cfg["bond-member"])
    assert "879ddc3b32f6bc39e50c897b29afe77f919a80dd" in CASES[key]["source"]
    with pytest.raises(ConfigError):
        parse("vyos", native.replace("mode 802.3ad", "mode active-backup"))
    changed = native.replace(
        "lacp-rate " + rate, "lacp-rate " + ("slow" if rate == "fast" else "fast")
    )
    assert check_device("vyos", native, readback=changed).comparison == "different"


def test_sixteen_member_threshold_fails_after_removing_one():
    native = CASES["vyos-lacp-encap3-4-fast"]["native"]
    cfg = verify(native)
    assert cfg["min-links"] == len(cfg["bond-member"]) == 16
    partial = "\n".join(native.splitlines()[:-1]) + "\n"
    assert parse("vyos", partial)
    assert {issue.code for issue in check_device("vyos", partial).candidate.unresolved} == {
        "vyos-bond-minimum-members"
    }
    with pytest.raises(ConfigError):
        parse("vyos", native.replace("min-links 16", "min-links 17"))
