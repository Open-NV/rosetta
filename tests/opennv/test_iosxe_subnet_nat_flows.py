"""Exercise subnet NAT decisions against the saved C8000V candidate."""

import json
from pathlib import Path

from opennv_rosetta import check_nat_flows

BASE = Path(__file__).parents[2]
CANDIDATE = (BASE / "lab/c8000v/subnet-nat.cfg").read_text()
FLOWS = (BASE / "examples/iosxe-subnet-nat-flows.json").read_text()


def test_saved_candidate_matches_all_ten_subnet_nat_flows():
    report = check_nat_flows("iosxe", CANDIDATE, FLOWS)

    assert report["passed_known_checks"]
    assert len(report["results"]) == 10
    assert [row["actual"] for row in report["results"]].count("static") == 6
    assert [row["actual"] for row in report["results"]].count("no-match") == 4


def test_changed_host_mapping_changes_the_expected_packet_decision():
    cases = json.loads(FLOWS)
    cases[0]["expected"]["address"] = "203.0.113.130"

    report = check_nat_flows("iosxe", CANDIDATE, json.dumps(cases[:1]))

    assert not report["passed_known_checks"]
    assert report["results"][0]["different"] == ["address"]
