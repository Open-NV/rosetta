"""Every static EOS command gets a separate attempt on the isolated router."""

import json
from pathlib import Path

from lab.eos.campaign import run as campaign

ROOT = Path(__file__).parents[2]


def test_nat_readbacks_cover_both_fixtures_even_when_one_command_is_rejected():
    case_set_id, cases, markers = campaign.get_case_set("eos-nat44-static-v1")
    assert case_set_id == "eos-nat44-static-v1"
    fixtures = {
        item["id"]: item["native"].splitlines()
        for item in json.loads((ROOT / "fixtures/research/eos.json").read_text())
    }
    assert {"198.51.100.10", "198.51.100.20", "198.51.100.30", "198.51.100.40"} <= set(markers)
    seen = {}
    for case in cases:
        (source,) = case["source_fixture_ids"]
        commands = [step["command"] for step in case["steps"]]
        expected = case["expected"]
        assert commands == ["configure"] + [line.strip() for line in expected]
        assert expected[:3] == fixtures[source][:3]
        assert len(expected) == 4 and commands[-1].startswith("ip nat ")
        seen.setdefault(source, []).append(expected[-1])
        actual, missing = campaign.filter_readback("\n".join(fixtures[source]), expected)
        assert not missing and actual == expected
        wrong = "\n".join(expected).replace("Ethernet1", "Ethernet2")
        actual, missing = campaign.filter_readback(wrong, expected)
        assert not actual and expected[-1] in missing
    assert set(seen) == {"eos-nat44-static-ethernet", "eos-nat44-static-ports"}
    for source, commands in seen.items():
        assert commands == fixtures[source][3:]
