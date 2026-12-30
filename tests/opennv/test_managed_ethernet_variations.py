"""Cisco-qualified weighted encapsulation choices on managed WAN transports."""

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate

EDGE = "iosxe_sdwan"
PREFIX = "sdwan\n interface GigabitEthernet1\n  tunnel-interface\n   "


@pytest.mark.parametrize("weight", [1, 100, 255])
@pytest.mark.parametrize("encapsulation", ["gre", "ipsec"])
def test_weighted_encapsulation_round_trips(encapsulation, weight):
    source = PREFIX + f"encapsulation {encapsulation} weight {weight}"
    model = parse(EDGE, source)
    options = model[ROOT]["sd-wan"]["transport"][0]["tunnel"]["encapsulation-options"]
    assert options == [{"type": encapsulation, "weight": weight}]
    rendered = translate(EDGE, model)
    assert f"encapsulation {encapsulation} weight {weight}" in rendered
    assert parse(EDGE, rendered) == model


@pytest.mark.parametrize(
    "source,expected",
    [
        (
            "encapsulation gre\n   encapsulation ipsec",
            [{"type": "gre"}, {"type": "ipsec"}],
        ),
        (
            "encapsulation gre weight 10\n   encapsulation ipsec weight 20",
            [{"type": "gre", "weight": 10}, {"type": "ipsec", "weight": 20}],
        ),
        (
            "encapsulation gre weight 7\n   encapsulation ipsec",
            [{"type": "gre", "weight": 7}, {"type": "ipsec"}],
        ),
    ],
)
def test_dual_encapsulation_choices_keep_each_weight(source, expected):
    model = parse(EDGE, PREFIX + source)
    tunnel = model[ROOT]["sd-wan"]["transport"][0]["tunnel"]
    assert tunnel["encapsulation-options"] == expected
    rendered = translate(EDGE, model)
    for option in expected:
        command = f"encapsulation {option['type']}"
        if "weight" in option:
            command += f" weight {option['weight']}"
        assert command in rendered
    assert parse(EDGE, rendered) == model


def test_single_unweighted_encapsulation_keeps_legacy_model_shape():
    model = parse(EDGE, PREFIX + "encapsulation ipsec")
    tunnel = model[ROOT]["sd-wan"]["transport"][0]["tunnel"]
    assert tunnel["encapsulation"] == "ipsec"
    assert "encapsulation-options" not in tunnel
    assert parse(EDGE, translate(EDGE, model)) == model


@pytest.mark.parametrize(
    "source",
    [
        PREFIX + "encapsulation gre weight 0",
        PREFIX + "encapsulation ipsec weight 256",
        PREFIX + "encapsulation gre weight 01",
        PREFIX + "encapsulation gre\n   encapsulation gre weight 2",
        PREFIX + "encapsulation ipsec weight 8\n   encapsulation ipsec weight 8",
    ],
)
def test_invalid_or_duplicate_encapsulation_options_are_refused(source):
    with pytest.raises(ConfigError):
        parse(EDGE, source)


def test_legacy_leaf_and_options_list_cannot_be_combined():
    model = parse(EDGE, PREFIX + "encapsulation gre")
    tunnel = model[ROOT]["sd-wan"]["transport"][0]["tunnel"]
    tunnel["encapsulation-options"] = [{"type": "ipsec", "weight": 5}]
    with pytest.raises(ConfigError):
        translate(EDGE, model)


@pytest.mark.parametrize("platform", ["ios", "iosxe", "iosxr", "nxos"])
def test_managed_transport_encapsulation_does_not_cross_profiles(platform):
    source = PREFIX + "encapsulation gre weight 10"
    with pytest.raises(ConfigError):
        parse(platform, source)
    with pytest.raises(ConfigError):
        translate(platform, parse(EDGE, source))


@pytest.mark.parametrize("value", ["9" * 5000, "009", "-2", "2.5", "0x20"])
def test_weight_token_must_be_a_bounded_decimal(value):
    with pytest.raises(ConfigError):
        parse(EDGE, PREFIX + "encapsulation ipsec weight " + value)


def test_single_unweighted_list_entry_would_not_roundtrip():
    candidate = parse(EDGE, PREFIX + "encapsulation gre weight 42")
    tunnel = candidate[ROOT]["sd-wan"]["transport"][0]["tunnel"]
    del tunnel["encapsulation-options"][0]["weight"]
    with pytest.raises(ConfigError):
        translate(EDGE, candidate)


def test_merge_by_type_keeps_other_tloc_and_omitted_weight():
    original = parse(EDGE, PREFIX + "encapsulation ipsec\n   color biz-internet")
    result = merge(parse(EDGE, PREFIX + "encapsulation gre"), original)
    assert result == parse(
        EDGE, PREFIX + "encapsulation ipsec\n   encapsulation gre\n   color biz-internet"
    )
    result = merge(parse(EDGE, PREFIX + "encapsulation ipsec weight 9"), result)
    result = merge(parse(EDGE, PREFIX + "encapsulation gre weight 255"), result)
    result = merge(parse(EDGE, PREFIX + "encapsulation gre"), result)
    assert result == parse(
        EDGE,
        PREFIX
        + "encapsulation ipsec weight 9\n   encapsulation gre weight 255\n   color biz-internet",
    )
    assert parse(EDGE, translate(EDGE, result)) == result
    assert merge(original, original) == original
    assert original[ROOT]["sd-wan"]["transport"][0]["tunnel"]["encapsulation"] == "ipsec"
    report = check_device(EDGE, translate(EDGE, result), readback=translate(EDGE, result))
    assert report.comparison == "identical"
    assert "sdwan-transport-tloc-and-weight-review-required" in report.candidate.issues
    assert not report.passed_offline_checks
