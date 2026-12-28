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


def test_vlan_without_matching_subinterface_is_invalid():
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


TAGGED = json.loads((FOLDER / "agreement-tagged.json").read_text())
TAG_LEFT = (FOLDER / "left-tagged.cfg").read_text()
TAG_RIGHT = (FOLDER / "right-tagged.cfg").read_text()


def test_nexus_distinct_units_same_wire_vlan():
    examples = {
        row["id"]: row["native"]
        for row in json.loads((ROOT / "fixtures/research/nxos.json").read_text())
    }
    assert TAG_LEFT == examples["nxos-rip-ethernet-extranet-tagged-left"]
    assert TAG_RIGHT == examples["nxos-rip-ethernet-extranet-tagged-right"]
    assert TAGGED["left"]["interface"] != TAGGED["right"]["interface"]
    assert check_extranet(json.dumps(TAGGED), TAG_LEFT, TAG_RIGHT).passed_agreement_checks


@pytest.mark.parametrize(
    "unit,vid,valid",
    [
        (1, 2, True),
        (4094, 4093, True),
        (4095, 217, False),
        (0, 217, False),
        (910, 1, False),
        (911, 4094, False),
        (911, True, False),
    ],
)
def test_nexus_subinterface_bounds(unit, vid, valid):
    a = json.loads(json.dumps(TAGGED))
    a["left"]["interface"] = f"Ethernet1/30.{unit}"
    for end in a.values():
        end["vlan"] = vid
    left = TAG_LEFT.replace(".911", f".{unit}").replace("dot1q 217", f"dot1q {vid}")
    right = TAG_RIGHT.replace("dot1q 217", f"dot1q {vid}")
    result = check_extranet(json.dumps(a), left, right)
    assert result.passed_agreement_checks is valid
    if not valid:
        assert result.issues == ("invalid-agreement",)


@pytest.mark.parametrize(
    "old,new",
    [
        (" no switchport\n", ""),
        (" no shutdown\n", " shutdown\n"),
        ("interface Ethernet1/30\n no switchport\n no shutdown\n", ""),
        (" no switchport\n", " no switchport\n ip address 192.0.2.21/30\n"),
        (" no switchport\n", " no switchport\n ip router rip PARTNER\n"),
        (" encapsulation dot1q 217", " encapsulation dot1q 218"),
        (" encapsulation dot1q 217", " encapsulation dot1q 217 native"),
        (" encapsulation dot1q 217", " no switchport\n encapsulation dot1q 217"),
        (" encapsulation dot1q 217", ""),
        ("Ethernet1/30.912", "Ethernet1/30.911"),
        ("ip router rip PARTNER", "ip router rip DIFFERENT"),
        ("PARTNER-IN in", "PARTNER-OUT in"),
        ("ip rip passive-interface", ""),
        ("ip rip route-filter prefix-list RIP-LOCAL-BLOCK in", ""),
    ],
)
def test_tagged_nexus_prevents_extra_and_unguarded_rip_attachments(old, new):
    candidate = TAG_RIGHT.replace(old, new, 1)
    assert candidate != TAG_RIGHT
    result = check_extranet(json.dumps(TAGGED), TAG_LEFT, candidate)
    assert not result.passed_agreement_checks
    assert any(code.startswith("right-") for code in result.issues)
