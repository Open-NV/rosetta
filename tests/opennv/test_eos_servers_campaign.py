"""Verify the exact parent paths and review boundaries of the cEOS probes."""

import pytest

from lab.eos.campaign.run import filter_readback, get_case_set
from opennv_rosetta import check_device, parse, translate

CASES = get_case_set("eos-servers-v1")[1]


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_server_campaign_readback_is_scoped_and_requires_review(case):
    expected = case["expected"]
    assert case["source"].startswith("https://www.arista.com/en/")
    text = "\n".join(expected) + "\n"
    assert filter_readback(text, expected) == (expected, [])
    for changed in (expected[:-1], ["interface Ethernet1", *expected[1:]]):
        assert expected[-1] in filter_readback("\n".join(changed), expected)[1]
    model = parse("eos", text)
    rendered = translate("eos", model)
    assert parse("eos", rendered) == model
    result = check_device("eos", text, readback=rendered)
    assert not result.passed_offline_checks
    assert (
        "rpki-cache-reachability-and-origin-policy-review-required"
        if case["id"] == "bgp-rpki"
        else "dhcp-server-allocation-and-binding-review-required"
    ) in result.candidate.issues


def test_pinned_server_trial_matches_candidates_and_roundtrips():
    import json
    from pathlib import Path

    from lab.eos.campaign.validate_report import validate_report

    trial = Path(__file__).parents[2] / "fixtures/captures/eos/servers/trial-1.json"
    assert validate_report(trial) == [(case["id"], "passed", [], [], "roundtrip") for case in CASES]
    for case in json.loads(trial.read_text())["cases"]:
        before = parse("eos", "\n".join(case["expected_readback"]) + "\n")
        after = parse("eos", "\n".join(case["readback"]) + "\n")
        assert before == after
        assert parse("eos", translate("eos", after)) == after
