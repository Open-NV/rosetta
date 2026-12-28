"""XR RIPv2 Ethernet agreement checks and strict route-policy bindings."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, check_device, parse, translate
from opennv_rosetta.extranet import check_extranet
from opennv_rosetta.references import check_references

REPO = Path(__file__).parents[2]
XR = REPO / "docs/examples/extranet-xr"
IOS = REPO / "fixtures/devices/extranet"


def pair(tagged=False):
    suffix = "-tagged" if tagged else ""
    ios_path = IOS / "tagged" / "ios.cfg" if tagged else IOS / "ios.cfg"
    return (
        (XR / f"agreement{suffix}.json").read_text(),
        ios_path.read_text(),
        (XR / f"iosxr{suffix}.cfg").read_text(),
    )


def swapped(agreement):
    data = json.loads(agreement)
    return json.dumps({"left": data["right"], "right": data["left"]})


@pytest.mark.parametrize("tagged", [False, True])
@pytest.mark.parametrize("reverse", [False, True])
def test_ios_and_xr_agreements_pass_in_both_orders(tagged, reverse):
    agreement, ios, xr = pair(tagged)
    if reverse:
        agreement, ios, xr = swapped(agreement), xr, ios
    result = check_extranet(agreement, ios, xr)
    assert result.passed_agreement_checks
    assert result.issues == ()


@pytest.mark.parametrize("tagged", [False, True])
def test_xr_prefix_policy_bindings_match_the_declared_directions(tagged):
    _agreement, _ios, xr = pair(tagged)
    model = parse("iosxr", xr)
    process = model[ROOT]["rip"]["rip-process"][0]
    handoff = process["rip-interface"][0]
    policy = model[ROOT]["routing-policy"]
    sets = {row["name"]: row["prefix-entry"] for row in policy["prefix-set"]}
    policies = {row["name"]: row for row in policy["route-policy"]}

    assert handoff["send-version"] == handoff["receive-version"] == "2"
    assert handoff["route-policy-in"] == "RX"
    assert handoff["route-policy-out"] == "TX"
    assert policies["RX"]["prefix-set-ref"] == "FROM-PARTNER"
    assert policies["TX"]["prefix-set-ref"] == "TO-PARTNER"
    assert {row["prefix"] for row in sets["FROM-PARTNER"]} == {"198.51.100.0/24"}
    assert {row["prefix"] for row in sets["TO-PARTNER"]} == {"203.0.113.0/24"}
    assert not check_references(model)
    assert parse("iosxr", translate("iosxr", model)) == model


@pytest.mark.parametrize("tagged", [False, True])
@pytest.mark.parametrize("port", ["TenGigE0/0/0/1", "TenGigE0/0/0/2"])
def test_xr_handoff_and_export_interfaces_must_be_enabled(tagged, port):
    agreement, ios, xr = pair(tagged)
    start = xr.index(f"interface {port}\n")
    end = xr.find("!\n", start)
    stanza = xr[start:end]
    changed = xr[:start] + stanza.replace(" no shutdown", " shutdown") + xr[end:]
    result = check_extranet(agreement, ios, changed)
    assert not result.passed_agreement_checks
    assert "right-interface-not-explicitly-enabled" in result.issues


@pytest.mark.parametrize(
    "mutation",
    [
        ("  route-policy BLOCK in\n", "  route-policy RX in\n"),
        ("  route-policy BLOCK out\n", "  route-policy TX out\n"),
        ("route-policy BLOCK\n drop", "route-policy BLOCK\n pass"),
    ],
)
def test_passive_export_ports_need_drop_policies_in_both_directions(mutation):
    agreement, ios, xr = pair()
    before, after = mutation
    assert before in xr
    changed = xr.replace(before, after, 1)
    result = check_extranet(agreement, ios, changed)
    assert not result.passed_agreement_checks
    assert "right-passive-port-policy-mismatch" in result.issues


@pytest.mark.parametrize(
    "before,after,issue",
    [
        ("198.51.100.0/24", "198.51.101.0/24", "right-import-policy-mismatch"),
        ("203.0.113.0/24", "203.0.114.0/24", "right-export-policy-mismatch"),
        ("route-policy RX in", "route-policy TX in", "right-import-policy-mismatch"),
        ("route-policy TX out", "route-policy RX out", "right-export-policy-mismatch"),
    ],
)
def test_wrong_prefix_or_direction_binding_fails(before, after, issue):
    agreement, ios, xr = pair()
    assert before in xr
    result = check_extranet(agreement, ios, xr.replace(before, after, 1))
    assert not result.passed_agreement_checks
    assert issue in result.issues or "right-outside-exchange-profile" in result.issues


@pytest.mark.parametrize(
    "extra",
    [
        "router rip vrf BLUE\n interface TenGigE0/0/0/3\n  passive-interface\n !\n!\n",
        "route-policy EXTRA\n drop\nend-policy\n",
        "interface TenGigE0/0/0/2\n mtu 1500\n!\n",
    ],
)
def test_extra_vrf_route_policy_or_interface_payload_is_rejected(extra):
    agreement, ios, xr = pair()
    result = check_extranet(agreement, ios, xr + extra)
    assert not result.passed_agreement_checks
    assert result.issues and all(code.startswith("right-") for code in result.issues)


def test_hostname_and_configuration_values_are_not_returned_in_report():
    agreement, ios, xr = pair()
    secret = "PRIVATE-CUSTOMER-HOSTNAME"
    result = check_extranet(agreement, ios, xr.replace("LAB-EXTRANET-XR", secret))
    assert result.passed_agreement_checks
    assert secret not in str(result)

    failed = check_extranet(agreement, ios, xr.replace("TenGigE0/0/0/2", secret))
    assert not failed.passed_agreement_checks
    assert secret not in str(failed)
    assert "TenGigE" not in str(failed)


def test_xr_candidate_has_only_the_two_review_findings_expected_by_checker():
    _agreement, _ios, xr = pair()
    report = check_device("iosxr", xr)
    assert report.candidate.round_trip
    assert not report.candidate.unresolved
    assert set(report.candidate.issues) == {
        "xr-rip-import-and-export-policy-review-required",
        "xr-rip-passive-receive-review-required",
    }
