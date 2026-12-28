"""EOS SR controls and exact scoped readback from three isolated guests."""

import hashlib
import json
from pathlib import Path

import pytest

from lab.eos.campaign.run import filter_readback, get_case_set
from opennv_rosetta import ConfigError, check_device, parse, translate, validate
from opennv_rosetta.model import ROOT

BASE = Path(__file__).resolve().parents[2]
CAPTURES = BASE / "fixtures/captures/eos/segment"
HASHES = [
    "2527a3793c12000e3ec61361549a2dc2a556b9870f089d265fd6eb43bcbf45e9",
    "8ed1c1e4949a1649292b9d11a5cd30a8511856b5fa4b1973f7a6b21d94b66829",
    "ff68b973d90c433e08ee40d74705616361b525a8377ee670f8ecb86ed88afe99",
]
CASES = {row["id"]: row for row in get_case_set("eos-segment-v3")[1]}


def sample(key):
    return "\n".join(CASES[key]["expected"]) + "\n"


@pytest.mark.parametrize("version", [1, 2, 3])
def test_prompt_history_is_separate_from_config_matches(version):
    path = CAPTURES / f"trial-{version}.json"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == HASHES[version - 1]
    doc = json.loads(path.read_text())
    assert doc["raw_cli_output_retained"] is False and doc["network_mode"] == "none"
    assert doc["container_name"] == "opennv-rosetta-lab"
    assert doc["case_set_id"] == f"eos-segment-v{version}"
    assert doc["overall_status"] == ("passed" if version == 3 else "mismatches")
    plan = get_case_set(doc["case_set_id"])[1]
    failed = ({"policy", "link-state"}, {"policy", "policy-weighted", "link-state"}, set())[
        version - 1
    ]
    assert len(plan) == len(doc["cases"]) == 12
    for case, row in zip(plan, doc["cases"], strict=True):
        key = case["id"]
        assert row["id"] == key
        assert case["expected"] == row["expected_readback"]
        assert row["status"] == ("prompt_mismatch" if key in failed else "passed")
        assert row["commands"][-1]["command"] == "end"
        assert row["commands"][-1]["status"] == "accepted"
        for step, record in zip(case["steps"], row["commands"][:-1], strict=True):
            assert (step["command"], step["mode"]) == (record["command"], record["mode"])
            if key not in failed:
                assert record["status"] == "accepted" and record["attempts"] > 0
        assert set(row["readback"]) <= set(case["expected"])
        if key == "link-state" and version < 3:
            assert row["missing"] == case["expected"][-2:]
        else:
            assert not row["missing"] and row["readback"] == case["expected"]


def test_observed_device_keeps_both_policies_and_peer_families():
    text = "".join(sample(k) for k in CASES)
    observed = json.loads((CAPTURES / "trial-3.json").read_text())
    readback = "".join(line + "\n" for case in observed["cases"] for line in case["readback"])
    expected = json.loads((CAPTURES / "expected.json").read_text())
    assert parse("eos", text) == parse("eos", readback) == expected
    assert parse("eos", translate("eos", expected)) == expected
    check = check_device("eos", text, readback=readback)
    assert check.comparison == "identical" and not check.candidate.unresolved
    assert "eos-segment-labels-paths-and-failure-recovery-review-required" in check.candidate.issues
    cfg = expected[ROOT]["eos-segment"]
    assert len(cfg["eos-sr-policy"]) == 2
    assert len(cfg["eos-te-af"]) == 2
    weighted = cfg["eos-sr-policy"][1]["eos-candidate"][0]
    assert weighted["explicit-null"] == "ipv6" and weighted["eos-label-stack"][0]["weight"] == 7


@pytest.mark.parametrize("case", list(CASES))
def test_scoped_guest_fragments(case):
    text = sample(case)
    model = parse("eos", text)
    assert parse("eos", translate("eos", model)) == model


@pytest.mark.parametrize(
    "original,replacement",
    [
        ("color 100", "color 101"),
        ("preference 100", "preference 90"),
        ("16001 16021", "16021 16001"),
    ],
)
def test_capture_filter_preserves_ancestry_and_stack_order(original, replacement):
    changed = sample("policy").replace(original, replacement)
    assert filter_readback(changed, CASES["policy"]["expected"])[1]
    assert parse("eos", changed) != parse("eos", sample("policy"))


@pytest.mark.parametrize(
    "bad",
    [
        "router srv6\n   vrf default\n      local address 192.0.2.1",
        "router srv6\n   vrf LAB\n      disabled",
        "router srv6\n   vrf default",
        "mpls rsvp",
        "mpls rsvp\n   no shutdown\n   shutdown",
        "mpls label range isis-sr 1048575 2",
        "interface Ethernet1\n node-segment ipv4 index 77",
        sample("loopback-sid").replace("77 explicit-null", "65536 explicit-null"),
        "mpls label range isis-sr 900000 77\n" + sample("loopback-sid"),
        sample("isis-full").replace("192.0.2.0/24", "192.0.2.1/24"),
        sample("isis-full").replace("prefix-segment", "proxy-node-segment"),
        sample("isis-full") + "      no shutdown\n",
        sample("policy").replace("16001", "7"),
        sample("policy").replace("16001", "1048576"),
        sample("policy").replace("binding-sid 16020", "binding-sid 10"),
        sample("policy-weighted").replace("weight 7", "weight 0"),
        sample("policy-weighted").replace("weight 7", "weight 1.5"),
        sample("policy") + "            segment-list label-stack 16001 16021 weight 9",
        sample("policy") + sample("policy-weighted").replace("16044", "16020"),
        sample("link-state") + "      neighbor 192.0.2.44 activate\n",
        sample("link-state").replace("activate", "unsupported"),
    ],
)
def test_invalid_scope_conflict_or_range(bad):
    with pytest.raises(ConfigError):
        parse("eos", bad + "\n")


def test_model_mutation_order_and_foreign_target():
    model = parse("eos", sample("policy"))
    with pytest.raises(ConfigError):
        translate("iosxe", model)
    lists = model[ROOT]["eos-segment"]["eos-sr-policy"][0]["eos-candidate"][0]["eos-label-stack"]
    lists[0]["eos-stack-entry"].reverse()
    with pytest.raises(ConfigError):
        validate(model)


def test_references_and_disabled_state():
    issues = check_device("eos", sample("isis-full")).candidate
    assert "eos-sr-mpls-forwarding" in {i.code for i in issues.unresolved}
    disabled = sample("isis-full").replace("no shutdown", "shutdown")
    assert "eos-isis-sr-activation" in {
        i.code for i in check_device("eos", disabled).candidate.unresolved
    }
    assert "eos-segment-peer" in {
        i.code
        for i in check_device(
            "eos", sample("link-state").replace("   neighbor 192.0.2.44 remote-as 64513\n", "")
        ).candidate.unresolved
    }
