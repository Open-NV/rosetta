"""Check passive-port receive filters against packets and FRR route-table samples."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.sonic.rip.guard import run
from opennv_rosetta import sonic_frr_rip

BASE = Path(__file__).resolve().parents[2]
OBSERVED = BASE / "fixtures/captures/sonic/rip/guard"
CAPTURE = json.loads((OBSERVED / "provenance.json").read_text())
A4, B4 = "192.0.2.0/24", "198.51.100.0/24"
A6, B6 = "2001:db8:1::/64", "2001:db8:2::/64"
CASES = {
    "ipv4": ("passive4", [A6], [B6]),
    "ipv6": ("passive6", [A4], [B4]),
    "both": ("passive-both", [], []),
    "range": ("a", [A4, A6], [B4, B6]),
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def observed(name):
    data = json.loads((OBSERVED / f"{name}.json").read_text())
    results = {"phase": "complete", "scoped_config": (OBSERVED / f"{name}.cfg").read_text()}
    for key in run.lab.MASKS:
        order = run.guest.LAN if key in ("exported", "during_withdrawal") else run.guest.NETS
        results[key] = sum(1 << order.index(net) for net in data[key])
    return data, results


def test_independent_pinned_guests_and_scope():
    assert CAPTURE["network"] == "none" and CAPTURE["removed"] is True
    assert CAPTURE["image_config_id"] == run.lab.IMAGE
    assert CAPTURE["archive_sha256"] == run.lab.PIN["artifact_sha256"]
    assert [r["name"] for r in CAPTURE["trials"]] == list(CASES)
    assert CAPTURE["cpu_limit"] == 0.5 and CAPTURE["memory_mib"] == 512
    assert CAPTURE["read_only_root"] is True
    for item in CAPTURE["trials"]:
        name = item["name"]
        assert item["control"] == "partner-" + CASES[name][0]
        assert item["report_sha256"] == digest(OBSERVED / (name + ".json"))
        assert item["readback_sha256"] == digest(OBSERVED / (name + ".cfg"))


@pytest.mark.parametrize("name", CASES)
def test_import_export_and_withdrawal_with_independent_positive_controls(name):
    original, installed, exported = CASES[name]
    before = json.loads((OBSERVED.parent / "partner" / f"partner-{original}.json").read_text())
    assert before["installed"] == [A4, A6]
    assert before["exported"] == exported
    report, result = observed(name)
    assert report["installed"] == installed and report["exported"] == exported
    assert set(report["during_withdrawal"]) <= set(exported)
    assert report["before"] == report["remaining"] == []
    assert report["readback_before_and_after"] and report["both_families_filter_status_checked"]
    assert report["matched"] is True
    checked = run.validate(name, result)
    assert checked | {"captured_utc": report["captured_utc"]} == report

    candidate = run.BASE / (name + ".cfg")
    assert digest(candidate) == report["candidate_sha256"]
    expected = sonic_frr_rip.parse(candidate.read_text())
    assert sonic_frr_rip.parse(result["scoped_config"]) == expected
    assert sonic_frr_rip.parse(sonic_frr_rip.render(expected)) == expected


@pytest.mark.parametrize("field", run.lab.MASKS)
def test_one_unexpected_route_or_invalid_mask_breaks_the_check(field):
    _, result = observed("both")
    assert run.validate("both", result | {field: 1})["matched"] is False
    for bad in (True, -1, 16):
        with pytest.raises(ValueError):
            run.validate("both", result | {field: bad})


def test_modified_policy_or_unreviewed_text_cannot_be_published():
    _, result = observed("ipv4")
    for raw in (
        result["scoped_config"].replace("le 32", "le 24"),
        result["scoped_config"] + " description PRIVATE\n",
    ):
        with pytest.raises(ValueError):
            run.validate("ipv4", result | {"scoped_config": raw})
