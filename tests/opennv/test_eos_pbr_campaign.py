"""The cEOS policy campaign must verify full policy and port ancestry."""

import sys
from pathlib import Path

import pytest

from opennv_rosetta import check_device

sys.path.insert(0, str(Path(__file__).parents[2] / "lab/eos/campaign"))

import run as campaign  # noqa: E402


def test_pbr_campaign_is_fixed():
    name, plans, markers = campaign.get_case_set("eos-pbr-v1")
    assert name == "eos-pbr-v1"
    assert [r["id"] for r in plans] == [
        "icmp-redirect-disable",
        "ipv4-pbr-routed",
        "ipv6-pbr-routed",
    ]
    assert campaign.initial_config_conflict("class-map type pbr match-any PBRC4", markers)
    assert campaign.initial_config_conflict("policy-map type pbr PBRP6", markers)
    for plan in plans:
        assert [
            s["command"] for s in plan["steps"] if s["command"] not in ("configure", "exit")
        ] == [line.strip() for line in plan["expected"]]
        check = check_device("eos", "\n".join(plan["expected"]))
        assert check.candidate.round_trip
        assert not check.candidate.unresolved and not check.passed_offline_checks


@pytest.mark.parametrize("idx,v,port", [(1, 4, "Ethernet2"), (2, 6, "Ethernet3")])
def test_pbr_readback_rejects_wrong_acl_class_or_port(idx, v, port):
    expected = campaign.get_case_set("eos-pbr-v1")[1][idx]["expected"]
    actual = "\n".join(expected) + "\n"
    assert campaign.filter_readback(actual, expected) == (expected, [])
    for old, new, missing in [
        (f"PBRA{v}", "DIFFERENT", expected[2]),
        (f"class PBRC{v}", "class DIFFERENT", expected[7]),
        (port, "Ethernet1", expected[-1]),
    ]:
        matched, absent = campaign.filter_readback(actual.replace(old, new, 1), expected)
        assert missing not in matched and missing in absent
    with pytest.raises(campaign.CampaignError):
        campaign.filter_readback(actual + actual, expected)


@pytest.mark.parametrize("v", [4, 6])
def test_class_action_prompt_is_scoped_to_exact_policy_and_family(v):
    mode = f"pbr-{v}-action"
    prompt = f"EOS(config-pmap-c-PBRP{v}-PBRC{v})#"
    assert campaign.prompt_matches("EOS", prompt, mode)
    assert not campaign.prompt_matches("EOS", prompt.replace(f"PBRP{v}", "OTHER"), mode)
    assert not campaign.prompt_matches("EOS", "EOS(config)#", mode)
