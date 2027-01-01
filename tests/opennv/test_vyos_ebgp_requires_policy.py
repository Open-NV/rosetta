"""Typed native VyOS process-level eBGP policy requirement."""

import pytest

from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.model import ROOT

COMMAND = "set protocols bgp parameters ebgp-requires-policy"


@pytest.mark.parametrize(
    "extra",
    [
        "",
        "set protocols bgp parameters graceful-restart stalepath-time '360'\n",
    ],
)
def test_vyos_ebgp_requires_policy_round_trip_alone_and_with_stale_path(extra):
    text = "set protocols bgp system-as '64512'\n" + extra + COMMAND + "\n"
    model = parse("vyos", text)
    tuning = model[ROOT]["routing"]["bgp"]["config"]["process-tuning"]
    expected = {"profile": "vyos", "ebgp-requires-policy": [None]}
    if extra:
        expected["stale-path-time"] = 360
    assert tuning == expected

    rendered = translate("vyos", model)
    assert COMMAND in rendered
    assert parse("vyos", rendered) == model


@pytest.mark.parametrize(
    "command",
    [
        "set protocols bgp parameters ebgp-requires-policy enable",
        "set protocols bgp parameters ebgp-requires-policy disable",
        "set protocols bgp parameters ebgp-requires-policy foo",
        "set protocols bgp parameters ebgp-requires-policy graceful-restart",
    ],
)
def test_vyos_ebgp_requires_policy_rejects_values_and_extra_flags(command):
    with pytest.raises(ConfigError):
        parse("vyos", f"set protocols bgp system-as '64512'\n{command}\n")


def test_vyos_ebgp_requires_policy_is_bound_to_native_vyos_profile():
    model = parse("vyos", f"set protocols bgp system-as '64512'\n{COMMAND}\n")
    for profile in ("ios", "nxos", "eos", "openconfig"):
        with pytest.raises(ConfigError):
            translate(profile, model)


def test_vyos_ebgp_requires_policy_cannot_be_projected_as_non_native_tuning():
    with pytest.raises(ConfigError):
        parse("ios", f"router bgp 64512\n{COMMAND}\n")
