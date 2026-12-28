"""Route-target pair checks compare configuration intent and expose codes only."""

import json
from dataclasses import asdict

import pytest

from opennv_rosetta import vpn_pair
from opennv_rosetta.model import ROOT


def target_set(profile, *, exports=(), imports=(), family="ipv4"):
    rows = []
    if exports:
        rows.append({"family": family, "direction": "export", "value": list(exports)})
    if imports:
        rows.append({"family": family, "direction": "import", "value": list(imports)})
    return {"profile": profile, "target-set": rows}


def compare(left, right, *, expected="bidirectional", family="ipv4"):
    return vpn_pair.compare_vpn_target_sets(
        "iosxe", left, "nxos", right, expected=expected, family=family
    )


def test_bidirectional_intersections_pass_without_returning_values():
    secret = "64512:777"
    left = target_set("iosxe", exports=[secret], imports=["64512:120"])
    right = target_set("nxos", exports=["64512:120"], imports=[secret])
    result = compare(left, right)
    assert result.passed_pair_checks
    assert result.observed == ("left-to-right", "right-to-left")
    assert secret not in json.dumps(asdict(result))


def test_both_expands_to_import_and_export():
    left = {
        "profile": "ios",
        "target-set": [{"family": "vrf", "direction": "both", "value": ["64512:10"]}],
    }
    right = {
        "profile": "ios",
        "target-set": [{"family": "vrf", "direction": "both", "value": ["64512:10"]}],
    }
    result = vpn_pair.compare_vpn_target_sets("ios", left, "ios", right, family="vrf")
    assert result.passed_pair_checks
    assert result.observed == ("left-to-right", "right-to-left")


@pytest.mark.parametrize(
    ("left", "right", "expected", "observed", "issues"),
    [
        (
            target_set("iosxe", exports=["64512:10"]),
            target_set("nxos", imports=["64512:10"]),
            "left-to-right",
            ("left-to-right",),
            (),
        ),
        (
            target_set("iosxe", exports=["64512:10"]),
            target_set("nxos", imports=["64512:10"], exports=["64512:20"]),
            "left-to-right",
            ("left-to-right",),
            (),
        ),
        (
            target_set("iosxe", exports=["64512:10"], imports=["64512:20"]),
            target_set("nxos", exports=["64512:30"], imports=["64512:40"]),
            "isolated",
            (),
            (),
        ),
    ],
)
def test_expected_direction_modes(left, right, expected, observed, issues):
    result = compare(left, right, expected=expected)
    assert result.passed_pair_checks is not bool(issues)
    assert result.observed == observed
    assert result.issues == issues


def test_unintended_reverse_direction_is_rejected():
    left = target_set("iosxe", exports=["64512:10"], imports=["64512:20"])
    right = target_set("nxos", exports=["64512:20"], imports=["64512:10"])
    result = compare(left, right, expected="left-to-right")
    assert not result.passed_pair_checks
    assert result.issues == ("unexpected-direction-present",)


def test_missing_direction_and_wrong_family_are_distinguished():
    left = target_set("iosxe", exports=["64512:10"], family="ipv6")
    right = target_set("nxos", imports=["64512:10"], family="ipv6")
    result = compare(left, right, family="ipv4")
    assert not result.passed_pair_checks
    assert "left-target-family-absent" in result.issues
    assert "right-target-family-absent" in result.issues


def test_missing_scope_and_invalid_target_rows_fail_closed():
    invalid = {
        "profile": "iosxe",
        "target-set": [{"family": "ipv4", "direction": "export", "value": [123]}],
    }
    result = compare(None, invalid)
    assert not result.passed_pair_checks
    assert "left-target-scope-invalid-or-absent" in result.issues
    assert "right-target-scope-invalid-or-absent" in result.issues


@pytest.mark.parametrize(
    ("profile", "family", "code"),
    [("sonic", "ipv4", "profile-unsupported"), ("iosxe", "vrf", "family-profile-mismatch")],
)
def test_scope_profile_limits_are_explicit(profile, family, code):
    side = target_set(profile)
    result = vpn_pair.compare_vpn_target_sets(
        profile, side, "ios", target_set("ios"), family=family
    )
    assert not result.passed_pair_checks
    assert code in result.issues


@pytest.mark.parametrize(
    ("family", "expected", "code"),
    [([], "isolated", "family-invalid"), ("ipv4", [], "expectation-invalid")],
)
def test_public_selector_values_fail_closed(family, expected, code):
    result = vpn_pair.compare_vpn_target_sets(
        "ios", target_set("ios"), "ios", target_set("ios"), family=family, expected=expected
    )
    assert not result.passed_pair_checks
    assert result.issues == (code,)


def test_parse_backed_api_selects_profile_specific_vrf_location(monkeypatch):
    sets = {
        "iosxe": {
            "network-instances": {
                "network-instance": [
                    {
                        "name": "VRF_A",
                        "config": {"vpn-targets": target_set("iosxe", exports=["64512:10"])},
                    }
                ]
            }
        },
        "eos": {
            "routing": {
                "bgp": {
                    "vpn-instance": [
                        {"vrf": "VRF_B", "vpn-targets": target_set("eos", imports=["64512:10"])}
                    ]
                }
            }
        },
    }
    monkeypatch.setattr(vpn_pair, "parse", lambda profile, text: {ROOT: sets[profile]})
    result = vpn_pair.check_vpn_pair(
        "iosxe",
        "synthetic-left",
        "VRF_A",
        "eos",
        "synthetic-right",
        "VRF_B",
        expected="left-to-right",
    )
    assert result.passed_pair_checks
    assert result.observed == ("left-to-right",)


def test_parse_backed_api_does_not_return_selectors_or_targets(monkeypatch):
    secret = "ROUTE-TARGET-SENSITIVE"
    device = {
        "network-instances": {
            "network-instance": [
                {
                    "name": "PRIVATE-VRF",
                    "config": {"vpn-targets": target_set("ios", exports=[secret])},
                }
            ]
        }
    }
    monkeypatch.setattr(vpn_pair, "parse", lambda profile, text: {ROOT: device})
    result = vpn_pair.check_vpn_pair(
        "ios", "left", "PRIVATE-VRF", "ios", "right", "OTHER-VRF", expected="isolated"
    )
    serialized = json.dumps(asdict(result))
    assert secret not in serialized
    assert "PRIVATE-VRF" not in serialized
    assert "OTHER-VRF" not in serialized


@pytest.mark.parametrize("profile", ["ios", "iosxe", "iosxr", "nxos", "eos"])
def test_research_symmetric_cases_parse_and_match(profile):
    from pathlib import Path

    rows = json.loads(Path(f"fixtures/research/{profile}.json").read_text())
    native = next(
        row["native"] for row in rows if row["id"] == f"{profile}-vpn-targets-ipv4-symmetric"
    )
    result = vpn_pair.check_vpn_pair(
        profile, native, "PARTNER", profile, native, "PARTNER", expected="bidirectional"
    )
    assert result.passed_pair_checks, result
    assert result.observed == ("left-to-right", "right-to-left")


@pytest.mark.parametrize("profile", ["ios", "iosxe", "iosxr", "nxos", "eos"])
def test_research_asymmetric_cases_are_isolated_when_explicit(profile):
    from pathlib import Path

    rows = json.loads(Path(f"fixtures/research/{profile}.json").read_text())
    native = next(
        row["native"] for row in rows if row["id"] == f"{profile}-vpn-targets-ipv4-asymmetric"
    )
    result = vpn_pair.check_vpn_pair(
        profile, native, "PARTNER", profile, native, "PARTNER", expected="isolated"
    )
    assert result.passed_pair_checks, result
    assert result.observed == ()


def test_one_sided_research_case_matches_one_direction_with_review():
    from pathlib import Path

    iosxe_rows = json.loads(Path("fixtures/research/iosxe.json").read_text())
    ios_rows = json.loads(Path("fixtures/research/ios.json").read_text())
    full = next(
        row["native"] for row in iosxe_rows if row["id"] == "iosxe-vpn-targets-ipv4-symmetric"
    )
    receiving = next(
        row["native"] for row in ios_rows if row["id"] == "ios-vpn-targets-ipv4-receive"
    )
    result = vpn_pair.check_vpn_pair(
        "iosxe", full, "PARTNER", "ios", receiving, "PARTNER", expected="left-to-right"
    )
    assert result.passed_pair_checks, result
    assert result.observed == ("left-to-right",)
    assert "right-export-policy-absent" in result.reviews
    isolated = vpn_pair.check_vpn_pair(
        "iosxe", full, "PARTNER", "ios", receiving, "PARTNER", expected="isolated"
    )
    assert not isolated.passed_pair_checks
    assert "isolation-policy-incomplete" in isolated.issues
