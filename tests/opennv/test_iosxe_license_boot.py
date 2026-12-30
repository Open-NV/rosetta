"""Preserve requested software levels without inferring the active package."""

from itertools import permutations

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate
from opennv_rosetta import cisco_licensing as licensing

PAIR = "license boot level network-advantage addon dna-advantage"
TRANSPORT = "license smart transport cslu"
TIERS = ("essentials", "advantage", "premier")
BOOT_REVIEW = "cisco-license-entitlement-reload-and-feature-impact-review-required"
FAMILY_REVIEW = "iosxe-license-boot-device-family-review-required"
TRANSPORT_REVIEW = "cisco-license-transport-and-usage-reporting-review-required"


@pytest.mark.parametrize("tier", TIERS)
@pytest.mark.parametrize("prefix,action", [("", "select"), ("no ", "remove")])
@pytest.mark.parametrize("transport", ["", "automatic", "callhome", "cslu", "off", "smart"])
def test_matching_router_packages_and_independent_transport(tier, prefix, action, transport):
    network, addon = "network-" + tier, "dna-" + tier
    boot = f"{prefix}license boot level {network} addon {addon}\n"
    reporting = f"license smart transport {transport}\n" if transport else ""
    expected = {
        "profile": "iosxe",
        "control": "boot-level",
        "boot": {"action": action, "network": network, "addon": addon},
    }
    flags = {BOOT_REVIEW, FAMILY_REVIEW}
    if transport:
        expected["transport"] = transport
        flags.add(TRANSPORT_REVIEW)
    for text in {boot + reporting, reporting + boot}:
        data = parse("iosxe", text)
        assert data[ROOT]["cisco-licensing"] == licensing.parse("iosxe", text) == expected
        assert translate("iosxe", data) == licensing.render("iosxe", expected) == boot + reporting
        report = check_device("iosxe", text, readback=boot + reporting)
        assert report.comparison in {"identical", "equivalent-model"}
        assert report.candidate.round_trip and not report.passed_offline_checks
        assert set(report.candidate.issues) >= flags


@pytest.mark.parametrize("tier", ["essentials", "advantage"])
def test_switch_base_is_distinct_from_addon_and_explicit_removal(tier):
    base = f"license boot level network-{tier}"
    boot = licensing.parse("iosxe", base)["boot"]
    assert boot == {"action": "select", "network": "network-" + tier}
    reset = "no license boot level"
    assert licensing.parse("iosxe", reset)["boot"] == {"action": "reset"}
    assert licensing.render("iosxe", licensing.parse("iosxe", reset)) == reset + "\n"
    for other in (base + " addon dna-" + tier, reset, TRANSPORT):
        assert check_device("iosxe", base, readback=other).comparison == "different"


@pytest.mark.parametrize("tier,addon", list(permutations(TIERS, 2)))
def test_mixed_license_tiers_are_rejected_in_native_and_model(tier, addon):
    with pytest.raises(ConfigError):
        parse("iosxe", f"license boot level network-{tier} addon dna-{addon}")
    data = parse("iosxe", PAIR)
    row = data[ROOT]["cisco-licensing"]["boot"]
    row.update(network="network-" + tier, addon="dna-" + addon)
    with pytest.raises(ConfigError):
        validate(data)


@pytest.mark.parametrize("profile", ["ios", "iosxe_sdwan", "iosxr", "nxos", "eos", "vyos", "sonic"])
def test_no_automatic_transfer_to_controller_or_different_os(profile):
    with pytest.raises(ConfigError):
        parse(profile, PAIR)
    with pytest.raises(ConfigError):
        translate(profile, parse("iosxe", PAIR))


@pytest.mark.parametrize(
    "bad",
    [
        "license boot level network-premier",
        "license boot level dna-advantage",
        "no license boot level network-advantage",
        "license boot level network-advantage addon",
        PAIR + " switch 2",
        PAIR + " force",
        PAIR + "\nreload",
        PAIR + "\n" + PAIR,
        PAIR + "\nno license boot level",
        TRANSPORT + "\n" + PAIR + "\n" + TRANSPORT,
        "interface GigabitEthernet1\n " + PAIR,
        PAIR + "\nlicense smart trust idtoken PRIVATE",
        PAIR + "\nlicense smart transport invalid",
        PAIR + "\n license smart transport smart",
    ],
)
def test_unqualified_changes_duplicate_controls_and_registration_are_rejected(bad):
    with pytest.raises(ConfigError) as err:
        parse("iosxe", bad)
    assert "PRIVATE" not in str(err.value)


@pytest.mark.parametrize(
    "boot",
    [
        {},
        [],
        {"action": "select"},
        {"action": "remove", "network": "network-advantage"},
        {"action": "reset", "network": "network-advantage"},
        {"action": "reset", "addon": "dna-premier"},
        {"action": "select", "network": "network-premier"},
        {"action": "select", "network": "network-essentials", "addon": None},
        {"action": "select", "network": ["network-essentials"]},
        {"action": "select", "network": "network-essentials", "token": "PRIVATE"},
    ],
)
def test_incomplete_or_extra_model_fields_do_not_produce_commands(boot):
    candidate = {"profile": "iosxe", "control": "boot-level", "boot": boot}
    with pytest.raises(ConfigError):
        licensing.render("iosxe", candidate)
    with pytest.raises(ConfigError):
        validate({ROOT: {"cisco-licensing": candidate}})
