"""IOS XR BFD over Bundle-Ether interface controls."""

import copy

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate, validate


def test_ipv4_bundle_bfd_controls_round_trip():
    source = """interface Bundle-Ether42
 bfd mode ietf
 bfd address-family ipv4 destination 192.0.2.2
 bfd address-family ipv4 fast-detect
 bfd address-family ipv4 minimum-interval 2000
 bfd address-family ipv4 multiplier 7
"""
    model = parse("iosxr", source)
    row = model[ROOT]["routing"]["bfd"]["setting"][0]
    assert row == {
        "id": "interface-Bundle-Ether42",
        "profile": "iosxr",
        "kind": "interface-detection",
        "interface": "Bundle-Ether42",
        "mode": "ietf",
        "ipv4-destination": "192.0.2.2",
        "ipv4-fast-detect": True,
        "ipv4-minimum-interval-ms": 2000,
        "ipv4-multiplier": 7,
    }
    rendered = translate("iosxr", model)
    assert "bfd address-family ipv4 destination 192.0.2.2" in rendered
    assert "bfd address-family ipv4 minimum-interval 2000" in rendered
    assert "bfd address-family ipv4 multiplier 7" in rendered
    assert parse("iosxr", rendered) == model


def test_ipv6_bundle_bfd_controls_round_trip_with_canonical_destination():
    source = """interface Bundle-Ether43
 ipv6 address 2001:db8:43::1/64
 bfd mode ietf
 bfd address-family ipv6 fast-detect
 bfd address-family ipv6 destination 2001:0DB8:43:0:0:0:0:2
 bfd address-family ipv6 minimum-interval 4
 bfd address-family ipv6 multiplier 50
"""
    model = parse("iosxr", source)
    row = model[ROOT]["routing"]["bfd"]["setting"][0]
    assert row["ipv6-destination"] == "2001:db8:43::2"
    assert row["ipv6-minimum-interval-ms"] == 4
    assert row["ipv6-multiplier"] == 50
    assert parse("iosxr", translate("iosxr", model)) == model


def test_spaced_bundle_header_is_normalized_and_rendered_canonically():
    model = parse(
        "iosxr",
        "interface Bundle-Ether 1\n bfd mode ietf\n bfd address-family ipv4 fast-detect\n",
    )
    row = model[ROOT]["routing"]["bfd"]["setting"][0]
    assert row["interface"] == "Bundle-Ether1"
    assert "interface Bundle-Ether1\n" in translate("iosxr", model)


def test_standalone_family_fast_detect_remains_valid_on_physical_interface():
    model = parse(
        "iosxr",
        "interface TenGigE0/0/0/4\n bfd address-family ipv4 fast-detect\n",
    )
    assert model[ROOT]["routing"]["bfd"]["setting"][0]["interface"] == "TenGigE0/0/0/4"
    assert parse("iosxr", translate("iosxr", model)) == model


@pytest.mark.parametrize("interface", ["TenGigE0/0/0/4", "Bundle-Ether42.100"])
def test_ietf_mode_is_restricted_to_main_bundle(interface):
    source = f"interface {interface}\n bfd mode ietf\n bfd address-family ipv4 fast-detect\n"
    with pytest.raises(ConfigError):
        parse("iosxr", source)


@pytest.mark.parametrize(
    "command",
    [
        "bfd address-family ipv4 destination 192.0.2.2",
        "bfd address-family ipv4 minimum-interval 1000",
        "bfd address-family ipv4 multiplier 3",
    ],
)
def test_bundle_parameters_need_ietf_mode_and_matching_fast_detect(command):
    with pytest.raises(ConfigError):
        parse("iosxr", f"interface Bundle-Ether42\n {command}\n")


def test_bundle_parameters_require_explicit_ietf_mode():
    with pytest.raises(ConfigError):
        parse(
            "iosxr",
            "interface Bundle-Ether42\n"
            " bfd address-family ipv4 fast-detect\n"
            " bfd address-family ipv4 multiplier 3\n",
        )


def test_bundle_parameters_require_fast_detect_for_the_same_family():
    with pytest.raises(ConfigError):
        parse(
            "iosxr",
            "interface Bundle-Ether42\n"
            " bfd mode ietf\n"
            " bfd address-family ipv4 fast-detect\n"
            " bfd address-family ipv6 multiplier 3\n",
        )


@pytest.mark.parametrize(
    "command",
    [
        "bfd address-family ipv4 destination 2001:db8::2",
        "bfd address-family ipv6 destination 192.0.2.2",
        "bfd address-family ipv4 destination not-an-address",
        "bfd address-family ipv4 destination 224.0.0.1",
        "bfd address-family ipv4 destination 0.0.0.0",
        "bfd address-family ipv6 destination ff02::1",
        "bfd address-family ipv6 destination ::",
    ],
)
def test_destination_requires_canonical_family_unicast_address(command):
    family = "ipv6" if " ipv6 destination " in command else "ipv4"
    source = (
        f"interface Bundle-Ether42\n bfd mode ietf\n"
        f" bfd address-family {family} fast-detect\n {command}\n"
    )
    with pytest.raises(ConfigError):
        parse("iosxr", source)


@pytest.mark.parametrize(
    "command",
    [
        "bfd address-family ipv4 minimum-interval 3",
        "bfd address-family ipv4 minimum-interval 30001",
        "bfd address-family ipv6 minimum-interval 3",
        "bfd address-family ipv6 minimum-interval 30001",
        "bfd address-family ipv4 multiplier 2",
        "bfd address-family ipv4 multiplier 51",
        "bfd address-family ipv6 multiplier 2",
        "bfd address-family ipv6 multiplier 51",
    ],
)
def test_timer_and_multiplier_bounds(command):
    family = "ipv6" if " ipv6 " in command else "ipv4"
    source = (
        f"interface Bundle-Ether42\n bfd mode ietf\n"
        f" bfd address-family {family} fast-detect\n {command}\n"
    )
    with pytest.raises(ConfigError):
        parse("iosxr", source)


@pytest.mark.parametrize(
    "command",
    [
        "bfd address-family ipv4 minimum-interval 999999999999999999",
        "bfd address-family ipv4 multiplier 999999999999999999",
        "bfd address-family ipv4 minimum-interval +10",
    ],
)
def test_oversized_or_nondecimal_values_reject_without_conversion(command):
    source = (
        "interface Bundle-Ether42\n bfd mode ietf\n"
        " bfd address-family ipv4 fast-detect\n " + command + "\n"
    )
    with pytest.raises(ConfigError):
        parse("iosxr", source)


@pytest.mark.parametrize(
    "commands",
    [
        ["bfd mode ietf", "bfd mode ietf"],
        [
            "bfd mode ietf",
            "bfd address-family ipv4 fast-detect",
            "bfd address-family ipv4 fast-detect",
        ],
        [
            "bfd mode ietf",
            "bfd address-family ipv4 fast-detect",
            "bfd address-family ipv4 multiplier 3",
            "bfd address-family ipv4 multiplier 4",
        ],
    ],
)
def test_duplicate_bundle_parameters_reject(commands):
    source = "interface Bundle-Ether42\n" + "".join(" " + line + "\n" for line in commands)
    with pytest.raises(ConfigError):
        parse("iosxr", source)


@pytest.mark.parametrize(
    "field,value",
    [
        ("ipv4-destination", "2001:db8::2"),
        ("ipv4-destination", "224.0.0.1"),
        ("ipv4-destination", "0.0.0.0"),
        ("ipv6-destination", "192.0.2.2"),
        ("ipv6-destination", "ff02::1"),
        ("ipv6-destination", "::"),
        ("ipv6-destination", "2001:0DB8:43:0:0:0:0:2"),
        ("ipv4-minimum-interval-ms", 3),
        ("ipv4-minimum-interval-ms", 30001),
        ("ipv6-multiplier", 2),
        ("ipv6-multiplier", 51),
    ],
)
def test_direct_model_validation_rejects_wrong_family_or_out_of_bounds(field, value):
    model = parse(
        "iosxr",
        "interface Bundle-Ether42\n bfd mode ietf\n bfd address-family ipv4 fast-detect\n",
    )
    changed = copy.deepcopy(model)
    changed[ROOT]["routing"]["bfd"]["setting"][0][field] = value
    with pytest.raises(ConfigError):
        validate(changed)


def test_direct_model_validation_rejects_noncanonical_bundle_name():
    model = parse(
        "iosxr",
        "interface Bundle-Ether42\n bfd mode ietf\n bfd address-family ipv4 fast-detect\n",
    )
    model[ROOT]["routing"]["bfd"]["setting"][0]["interface"] = "Bundle-Ether 42"
    with pytest.raises(ConfigError):
        validate(model)


def test_destination_and_parameter_commands_are_rejected_on_other_profiles():
    with pytest.raises(ConfigError):
        parse(
            "iosxe",
            "interface Bundle-Ether42\n bfd address-family ipv4 destination 192.0.2.2\n",
        )
