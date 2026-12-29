from copy import deepcopy

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate

IOSXE = """lacp system-priority 100
interface Port-channel2
 port-channel min-links 2
 lacp max-bundle 3
!
interface GigabitEthernet1/0/1
 channel-group 2 mode active
 lacp port-priority 1000
 lacp rate fast
!
interface GigabitEthernet1/0/2
 channel-group 2 mode active
!"""

NXOS = """feature lacp
lacp system-priority 200
interface port-channel10
 lacp min-links 2
 lacp max-bundle 4
 no lacp suspend-individual
!
interface Ethernet1/1
 channel-group 10 mode active
 lacp port-priority 2000
 lacp rate fast
!
interface Ethernet1/2
 channel-group 10 mode active
!"""


@pytest.mark.parametrize("profile,native", [("iosxe", IOSXE), ("nxos", NXOS)])
def test_cisco_lacp_public_parse_translate_and_check_round_trip(profile, native):
    candidate = parse(profile, native)
    assert validate(candidate) == candidate
    rendered = translate(profile, candidate)
    assert parse(profile, rendered) == candidate
    result = check_device(profile, native, readback=rendered)
    assert result.comparison == "equivalent-model"
    assert result.candidate.round_trip
    assert result.readback.round_trip
    # LACP mode, member negotiation and peer state still need a live review.
    assert not result.passed_offline_checks
    assert "lacp-peer-and-platform-review-required" in result.candidate.issues


def test_iosxe_max_bundle_uses_catalyst_9300_limit_of_eight():
    candidate = parse(
        "iosxe",
        "interface Port-channel2\n port-channel min-links 2\n lacp max-bundle 8\n",
    )
    aggregate = candidate[ROOT]["interfaces"]["interface"][0]
    assert aggregate["config"]["lacp"]["max-bundle"] == 8
    with pytest.raises(ConfigError):
        parse("iosxe", "interface Port-channel2\n lacp max-bundle 9\n")


def test_nxos_minimum_and_maximum_limits_accept_32_and_reject_33():
    candidate = parse(
        "nxos",
        "feature lacp\ninterface port-channel32\n lacp min-links 32\n lacp max-bundle 32\n",
    )
    assert candidate[ROOT]["interfaces"]["interface"][0]["config"]["lacp"] == {
        "profile": "nxos",
        "min-links": 32,
        "max-bundle": 32,
    }
    with pytest.raises(ConfigError):
        parse("nxos", "feature lacp\ninterface port-channel32\n lacp min-links 33\n")
    with pytest.raises(ConfigError):
        parse("nxos", "feature lacp\ninterface port-channel32\n lacp max-bundle 33\n")


def test_nxos_older_platform_limit_is_a_release_qualification_boundary():
    # NX-OS N7K docs cap min-links/max-bundle at 16 through 8.3(2),
    # then allow up to 32 starting in 8.4(1). The data model has no release
    # field, so a value of 17 is syntactically modeled and must be qualified
    # for the actual Nexus family/release by the device reviewer.
    candidate = parse(
        "nxos",
        "feature lacp\ninterface port-channel17\n lacp min-links 17\n lacp max-bundle 18\n",
    )
    result = check_device("nxos", translate("nxos", candidate))
    assert result.candidate.round_trip
    assert "lacp-peer-and-platform-review-required" in result.candidate.issues


def test_wrong_profile_commands_and_cross_profile_translation_are_rejected():
    with pytest.raises(ConfigError):
        parse("ios", "interface Port-channel2\n lacp max-bundle 2\n")
    with pytest.raises(ConfigError):
        parse("iosxe", "interface Port-channel2\n lacp min-links 2\n")
    with pytest.raises(ConfigError):
        parse("nxos", "interface port-channel2\n port-channel min-links 2\n")
    candidate = parse("iosxe", "interface Port-channel2\n port-channel min-links 2\n")
    with pytest.raises(ConfigError):
        translate("nxos", candidate)


def test_direct_yang_validation_rejects_scope_profile_and_type_mutations():
    candidate = parse("iosxe", IOSXE)

    bad_profile = deepcopy(candidate)
    bad_profile[ROOT]["interfaces"]["interface"][0]["config"]["lacp"]["profile"] = "nxos"
    with pytest.raises(ConfigError):
        validate(bad_profile)

    bad_scope = deepcopy(candidate)
    member = next(
        row
        for row in bad_scope[ROOT]["interfaces"]["interface"]
        if row["name"] == "GigabitEthernet1/0/1"
    )
    member["config"]["lacp"]["min-links"] = 2
    with pytest.raises(ConfigError):
        validate(bad_scope)

    bad_type = deepcopy(candidate)
    bad_type[ROOT]["system"]["config"]["lacp"]["system-priority"] = True
    with pytest.raises(ConfigError):
        validate(bad_type)


def test_candidate_validation_and_render_do_not_mutate_the_input():
    candidate = parse("iosxe", IOSXE)
    original = deepcopy(candidate)
    assert validate(candidate) == original
    translate("iosxe", candidate)
    assert candidate == original


def test_check_device_detects_lacp_readback_mutation():
    mutated = IOSXE.replace("lacp rate fast", "lacp rate normal")
    result = check_device("iosxe", IOSXE, readback=mutated)
    assert result.comparison == "different"
    assert not result.passed_offline_checks


@pytest.mark.parametrize(
    "profile,native,expected",
    [
        (
            "iosxe",
            "interface Port-channel20\n port-channel min-links 2\n",
            {"lacp-aggregate-members", "lacp-minimum-members"},
        ),
        (
            "nxos",
            "feature lacp\ninterface port-channel20\n lacp min-links 2\n",
            {"lacp-aggregate-members", "lacp-minimum-members"},
        ),
    ],
)
def test_standalone_aggregate_fragment_preserves_missing_member_references(
    profile, native, expected
):
    candidate = parse(profile, native)
    assert translate(profile, candidate)
    result = check_device(profile, native)
    assert result.candidate.round_trip
    assert expected <= {issue.code for issue in result.candidate.unresolved}
