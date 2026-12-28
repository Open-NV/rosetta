"""Closed-world NX-OS RIPv2 Ethernet extranet comparisons."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import check_device
from opennv_rosetta.extranet import check_extranet

ROOT = Path(__file__).parents[2]
FOLDER = ROOT / "docs/examples/extranet-nxos"
LEFT = (FOLDER / "left.cfg").read_text()
RIGHT = (FOLDER / "right.cfg").read_text()
AGREEMENT = json.loads((FOLDER / "agreement.json").read_text())


def test_documented_pair_uses_the_saved_regression_inputs():
    fixtures = json.loads((ROOT / "fixtures/research/nxos.json").read_text())
    examples = {case["id"]: case["native"] for case in fixtures}
    for name, text in (("left", LEFT), ("right", RIGHT)):
        assert text == examples[f"nxos-rip-ethernet-extranet-{name}"]


def agreement(**changes):
    value = json.loads(json.dumps(AGREEMENT))
    for side, fields in changes.items():
        value[side].update(fields)
    return json.dumps(value)


def test_exact_nxos_pair_checks_reciprocal_routes_and_passive_lans():
    result = check_extranet(json.dumps(AGREEMENT), LEFT, RIGHT)
    assert result.passed_agreement_checks
    assert result.issues == ()


@pytest.mark.parametrize("reverse", [False, True])
def test_nxos_pair_works_in_both_endpoint_orders(reverse):
    if reverse:
        data = {"left": AGREEMENT["right"], "right": AGREEMENT["left"]}
        left, right = RIGHT, LEFT
    else:
        data, left, right = AGREEMENT, LEFT, RIGHT
    result = check_extranet(json.dumps(data), left, right)
    assert result.passed_agreement_checks


def test_nxos_can_pair_with_existing_classic_ios_peer():
    ios = (ROOT / "fixtures/devices/extranet/ios.cfg").read_text()
    pair = json.loads(json.dumps(AGREEMENT))
    pair["left"]["platform"] = "ios"
    pair["left"]["interface"] = "GigabitEthernet0/1"
    result = check_extranet(json.dumps(pair), ios, RIGHT)
    assert result.passed_agreement_checks


@pytest.mark.parametrize(
    "before,after",
    [
        ("permit 203.0.113.0/24", "permit 203.0.114.0/24"),
        ("permit 198.51.100.0/24", "permit 198.51.101.0/24"),
        ("ip rip route-filter prefix-list PARTNER-IN in\n", ""),
        ("ip rip route-filter prefix-list PARTNER-OUT out\n", ""),
    ],
)
def test_nxos_requires_exact_import_and_export_filter_values(before, after):
    assert before in RIGHT
    result = check_extranet(json.dumps(AGREEMENT), LEFT, RIGHT.replace(before, after, 1))
    assert not result.passed_agreement_checks
    assert result.issues


@pytest.mark.parametrize(
    "before,after",
    [
        ("ip rip passive-interface\n", ""),
        ("ip rip route-filter prefix-list RIP-LOCAL-BLOCK in\n", ""),
        (
            "ip prefix-list RIP-LOCAL-BLOCK seq 10 deny 0.0.0.0/0 le 32",
            "ip prefix-list RIP-LOCAL-BLOCK seq 10 permit 0.0.0.0/0 le 32",
        ),
    ],
)
def test_nxos_local_lan_must_be_passive_and_receive_denied(before, after):
    assert before in RIGHT
    result = check_extranet(json.dumps(AGREEMENT), LEFT, RIGHT.replace(before, after, 1))
    assert not result.passed_agreement_checks
    assert result.issues


@pytest.mark.parametrize(
    "extra",
    [
        "ip prefix-list UNUSED seq 10 permit 192.0.2.0/30\n",
        "feature bgp\n",
        "interface Ethernet1/32\n no switchport\n ip address 192.0.2.5/31\n no shutdown\n ip router rip PARTNER\n",
        "interface Ethernet1/31\n ip rip authentication mode md5\n",
        "router rip OTHER\n address-family ipv4 unicast\n",
    ],
)
def test_nxos_rejects_unreviewed_extra_policy_or_process_configuration(extra):
    result = check_extranet(json.dumps(AGREEMENT), LEFT, RIGHT + extra)
    assert not result.passed_agreement_checks
    assert result.issues


def test_nxos_rejects_tagged_handoff_until_its_subinterface_projection_is_scoped():
    tagged = agreement(right={"vlan": 217})
    result = check_extranet(tagged, LEFT, RIGHT)
    assert not result.passed_agreement_checks
    assert result.issues == ("invalid-agreement",)


def test_general_device_check_still_reports_nxos_filter_review():
    report = check_device("nxos", RIGHT)
    assert report.candidate.issues == ("nxos-rip-route-filter-review-required",)
    assert check_extranet(json.dumps(AGREEMENT), LEFT, RIGHT).passed_agreement_checks


@pytest.mark.parametrize(
    "other", ["GigabitEthernet0/1", "Ethernet1", "Ethernet0/0", "Ethernet01/030"]
)
def test_nexus_physical_spelling_is_required_even_if_both_agree(other):
    a = agreement(right={"interface": other})
    assert not check_extranet(a, LEFT, RIGHT.replace("Ethernet1/30", other)).passed_agreement_checks


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("no switchport", "switchport"),
        ("no shutdown", "shutdown"),
        ("feature rip\n", ""),
        (" ip router rip PARTNER", " ip router rip OTHER"),
        ("203.0.113.1/24", "198.18.20.1/24"),
        ("203.0.113.0/24", "203.0.113.0/24 le 28"),
        ("PARTNER-IN in", "PARTNER-OUT in"),
        ("deny 0.0.0.0/0 le 32", "deny 0.0.0.0/0 le 31"),
    ],
)
def test_nxos_rip_contract_does_not_ignore_policy_or_attachment_changes(before, after):
    assert before in RIGHT
    assert not check_extranet(
        agreement(), LEFT, RIGHT.replace(before, after, 1)
    ).passed_agreement_checks
