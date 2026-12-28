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


@pytest.mark.parametrize("v", [4, 6])
def test_pbr_prompt_variants_require_exact_objects_and_command_level(v):
    for level, suffix in [
        ("class", f"cmap-pbr-PBRC{v}"),
        ("policy", f"pmap-pbr-PBRP{v}"),
        ("action", f"pmap-c-pbr-PBRP{v}-PBRC{v}"),
    ]:
        mode = f"pbr-{v}-{level}"
        prompt = f"EOS(config-{suffix})#"
        assert campaign.prompt_matches("EOS", prompt, mode)
        assert not campaign.prompt_matches("EOS", prompt.replace("pbr", "qos"), mode)
        assert not campaign.prompt_matches("EOS", prompt.replace(str(v), "7"), mode)
        assert not campaign.prompt_matches("EOS", prompt.replace("PB", "pb"), mode)
        assert not campaign.prompt_matches("EOS", prompt, f"pbr-{v}-acl")


@pytest.mark.parametrize(
    "identifier,match_id,class_id", [("eos-pbr-v2", 10, 10), ("eos-pbr-numbered-v1", 20, 30)]
)
@pytest.mark.parametrize("idx,af", [(1, "ip"), (2, "ipv6")])
def test_numbered_eos_policy_readback_retains_ancestors(identifier, match_id, class_id, idx, af):
    _, cases, _ = campaign.get_case_set(identifier)
    expected = cases[idx]["expected"]
    inputs = [step["command"] for step in cases[idx]["steps"]]
    assert expected[4].startswith(f"   {match_id} match {af} ")
    assert expected[6].startswith(f"   {class_id} class ")
    for i in (4, 6):
        assert (expected[i].strip() in inputs) == (identifier == "eos-pbr-numbered-v1")
    observed = "\n".join(expected)
    assert campaign.filter_readback(observed, expected) == (expected, [])
    wrong_scope = observed.replace(f"{class_id} class ", "99 class ")
    assert campaign.filter_readback(wrong_scope, expected)[1] == expected[6:8]
    assert check_device("eos", observed).candidate.round_trip
