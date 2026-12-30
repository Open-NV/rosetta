"""IOS XE EVC documentation's rate-only police shorthand."""

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.qos import validate as validate_qos

POLICY = """class-map match-any EVC-CLASS
 match cos 5
policy-map EVC-POLICY
 class EVC-CLASS
  police 3000
"""


def test_iosxe_rate_only_police_keeps_omitted_burst_and_actions_unset():
    candidate = parse("iosxe", POLICY)
    qos = candidate[ROOT]["qos"]
    action = qos["qos-policy-map"][0]["qos-policy-class"][0]["qos-action"][0]
    assert action == {"kind": "police", "rate": "3000", "unit": "bps"}
    assert "conform" not in action
    assert "exceed" not in action
    assert "burst" not in action
    rendered = translate("iosxe", candidate)
    assert "police 3000\n" in rendered
    assert "conform-action" not in rendered
    assert "burst" not in rendered
    assert parse("iosxe", rendered) == candidate


def test_explicit_police_actions_and_burst_remain_distinct():
    native = POLICY.replace(
        "police 3000", "police 3000 64000 conform-action transmit exceed-action drop"
    )
    candidate = parse("iosxe", native)
    action = candidate[ROOT]["qos"]["qos-policy-map"][0]["qos-policy-class"][0]["qos-action"][0]
    assert action == {
        "kind": "police",
        "rate": "3000",
        "unit": "bps",
        "burst": 64000,
        "burst-unit": "bytes",
        "conform": "transmit",
        "exceed": "drop",
    }
    assert parse("iosxe", translate("iosxe", candidate)) == candidate


@pytest.mark.parametrize("profile", ["ios", "iosxe_sdwan", "eos", "nxos", "iosxr"])
def test_rate_only_police_is_not_inferred_for_other_profiles(profile):
    with pytest.raises(ConfigError):
        parse(profile, POLICY)


def test_rate_only_police_model_is_rejected_for_other_profiles():
    candidate = parse("iosxe", POLICY)
    qos = candidate[ROOT]["qos"]
    qos["profile"] = "ios"
    with pytest.raises(ConfigError):
        validate_qos(qos)


@pytest.mark.parametrize("rate", ["0", "10000000001", "3000.0", "03000"])
def test_rate_only_police_rejects_invalid_rate(rate):
    with pytest.raises(ConfigError):
        parse("iosxe", POLICY.replace("police 3000", f"police {rate}"))


def test_rate_only_police_rejects_trailing_parameters():
    with pytest.raises(ConfigError):
        parse("iosxe", POLICY.replace("police 3000", "police 3000 drop"))
