"""IOS XE native nested policer actions and their explicit inline equivalent."""

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate

NESTED = """class-map match-any VOICE
 match cos  2
policy-map WAN-IN
 class VOICE
  police cir 1000000 bc 32000
   conform-action transmit
   exceed-action drop
"""

INLINE = """class-map match-any VOICE
 match cos 2
policy-map WAN-IN
 class VOICE
  police cir 1000000 bc 32000 conform-action transmit exceed-action drop
"""

EXPECTED = {
    "kind": "police",
    "rate": "1000000",
    "unit": "bps",
    "burst": 32000,
    "burst-unit": "bytes",
    "conform": "transmit",
    "exceed": "drop",
}


def action(config):
    return config[ROOT]["qos"]["qos-policy-map"][0]["qos-policy-class"][0]["qos-action"][0]


def test_nested_iosxe_policer_and_inline_form_have_same_typed_action():
    nested = parse("iosxe", NESTED)
    inline = parse("iosxe", INLINE)
    assert action(nested) == EXPECTED
    assert action(inline) == EXPECTED
    assert nested == inline
    assert "match cos 2\n" in translate("iosxe", nested)
    assert parse("iosxe", translate("iosxe", nested)) == nested


def test_police_cir_without_burst_accepts_nested_actions():
    config = parse(
        "iosxe",
        NESTED.replace("police cir 1000000 bc 32000", "police cir 1000000").replace(
            "   conform-action transmit\n   exceed-action drop\n", ""
        ),
    )
    assert action(config) == {"kind": "police", "rate": "1000000", "unit": "bps"}


def test_police_cir_without_burst_and_with_nested_actions_is_typed():
    config = parse("iosxe", NESTED.replace(" bc 32000", ""))
    assert action(config) == {
        "kind": "police",
        "rate": "1000000",
        "unit": "bps",
        "conform": "transmit",
        "exceed": "drop",
    }


@pytest.mark.parametrize(
    "body",
    [
        "police cir 1000000 bc 32000\n   conform-action transmit\n",
        "police cir 1000000 bc 32000\n   exceed-action drop\n",
        "police cir 1000000 bc 32000\n   conform-action transmit\n   exceed-action drop\n   exceed-action drop\n",
        "police cir 1000000 bc 32000\n   conform-action transmit\n   conform-action drop\n   exceed-action drop\n",
        "police cir 1000000 bc 32000\n   conform-action transmit\n   exceed-action set-dscp-transmit af11\n",
        "conform-action transmit\n",
    ],
)
def test_partial_duplicate_or_misplaced_nested_actions_fail_closed(body):
    text = "class-map match-any VOICE\n match cos 2\npolicy-map WAN-IN\n class VOICE\n "
    with pytest.raises(ConfigError):
        parse("iosxe", text + body.replace("\n", "\n ").rstrip() + "\n")


@pytest.mark.parametrize("platform", ["ios", "iosxe_sdwan", "eos", "nxos", "iosxr"])
def test_iosxe_cir_bc_form_is_not_accepted_by_other_profiles(platform):
    with pytest.raises(ConfigError):
        parse(platform, NESTED)


@pytest.mark.parametrize("rate,burst", [("0", "32000"), ("10000000001", "32000"), ("1000000", "0")])
def test_nested_policer_rejects_out_of_range_values(rate, burst):
    with pytest.raises(ConfigError):
        parse("iosxe", NESTED.replace("1000000", rate).replace("32000", burst))
