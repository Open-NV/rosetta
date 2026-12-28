"""Check the scope of the local EOS private VLAN trial, including negative controls."""

import pytest

from lab.eos.campaign.run import CampaignError, filter_readback, get_case_set

PLAN, CASES, MARKERS = get_case_set("eos-pvlan-v1")


def test_private_vlan_probes_have_separate_contexts():
    assert PLAN == "eos-pvlan-v1"
    assert len(CASES) == 6
    assert [case["expected"][0] for case in CASES] == [
        "vlan 310",
        "vlan 320",
        "vlan 330",
        "interface Ethernet1",
        "interface Ethernet2",
        "interface Ethernet3",
    ]
    assert "private-vlan" in MARKERS
    assert CASES[1]["expected"][-1].strip() == "private-vlan isolated primary vlan 310"
    assert CASES[2]["expected"][-1].strip() == "private-vlan community primary vlan 310"
    assert CASES[3]["expected"][-1].strip() == "switchport access vlan 320"
    assert CASES[4]["expected"][-1].strip() == "switchport trunk private-vlan secondary"
    assert CASES[5]["expected"][-1].strip() == "switchport vlan translation out 320,330 310"


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_vlans_and_port_settings_are_never_matched_in_another_scope(case):
    expected = case["expected"]
    assert [step["command"] for step in case["steps"]] == [
        "configure",
        *[s.strip() for s in expected],
    ]
    whole = "!\n".join("\n".join(c["expected"]) + "\n" for c in CASES)
    found, missing = filter_readback(whole, expected)
    assert found == expected and not missing
    wrong = "\n".join([*expected[:-1], "!", "vlan 900", expected[-1]])
    assert filter_readback(wrong, expected) == (expected[:-1], expected[-1:])
    nested = "\n".join([*expected[:-1], "   nested-command", "   " + expected[-1]])
    assert filter_readback(nested, expected) == (expected[:-1], expected[-1:])
    with pytest.raises(CampaignError):
        filter_readback(whole + whole, expected)


def test_complete_plan_keeps_secondary_and_promiscuous_trunk_roles_separate():
    from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate

    native = "\n".join(line for case in CASES for line in case["expected"]) + "\n"
    model = parse("eos", native)
    ports = model[ROOT]["private-vlan"]["pvlan-port"]
    assert [row["role"] for row in ports] == ["host", "secondary-trunk", "promiscuous-trunk"]
    assert ports[1]["secondary-vlan"] == [320]
    assert ports[2]["secondary-vlan"] == [320, 330]
    assert parse("eos", translate("eos", model)) == model
    assert (
        "private-vlan-isolation-and-trunk-review-required"
        in check_device("eos", native).candidate.issues
    )
    for wrong in (
        native.replace("allowed vlan 310,320", "allowed vlan 310,320,340", 1),
        native.replace("allowed vlan 310,320", "allowed vlan 310,320,330", 1),
        native.replace("allowed vlan 310,320", "allowed vlan 310,330", 1),
        native.replace("out 320,330 310", "out 320 310"),
        native.replace("out 320,330 310", "out 320,330 330"),
        native.replace("access vlan 320", "access vlan 320\n   switchport access vlan 330"),
        native.replace(
            "vlan 310\n   name LAB_PVLAN_310", "vlan 310\n   private-vlan isolated primary vlan 320"
        ),
    ):
        with pytest.raises(ConfigError):
            parse("eos", wrong)


def test_actual_ceos_order_is_preserved_as_replay_evidence():
    import json
    from pathlib import Path

    from lab.eos.campaign.validate_report import validate_report
    from opennv_rosetta import check_device

    captures = Path(__file__).parents[2] / "fixtures/captures/eos/pvlan"
    trial = captures / "trial-1.json"
    assert [r[:4] for r in validate_report(trial)] == [(c["id"], "passed", [], []) for c in CASES]
    rows = json.loads(trial.read_text())["cases"]
    before = "".join(x + "\n" for row in rows for x in row["expected_readback"])
    after = "".join(x + "\n" for row in rows for x in row["readback"])
    assert len(after.splitlines()) == 18
    assert after == (captures / "combined-readback.cfg").read_text()
    assert before != after
    check = check_device("eos", before, readback=after)
    assert check.comparison == "equivalent-model"
    assert not check.passed_offline_checks
    assert check.readback.issues == ("private-vlan-isolation-and-trunk-review-required",)


@pytest.mark.parametrize("case_index", [4, 5])
def test_trunk_option_order_is_independent_of_presence(case_index):
    from itertools import permutations

    from opennv_rosetta import ConfigError, parse

    domain = "".join(line + "\n" for case in CASES[:3] for line in case["expected"])
    header, *options = CASES[case_index]["expected"]

    def candidate(children):
        return parse("eos", domain + header + "\n" + "\n".join(children) + "\n")

    expected = candidate(options)
    for perm in permutations(options):
        assert candidate(perm) == expected
        with pytest.raises(ConfigError):
            candidate([*perm, perm[0]])
    for omitted in options[:2]:
        with pytest.raises(ConfigError):
            candidate([opt for opt in options if opt != omitted])
