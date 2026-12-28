"""Topology distribution is distinct from negotiating the BGP family."""

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate
from opennv_rosetta.vyos_paths import require_valid

BGP = "set protocols bgp system-as 64512\n"
NEIGHBOR = "set protocols bgp neighbor 192.0.2.3 "
REMOTE = NEIGHBOR + "remote-as 64513\n"
AF = NEIGHBOR + "address-family link-state\n"
IGP = "set protocols isis net 49.0001.1920.0200.2001.00\n"
EXPORT = "set protocols isis distribute link-state\n"


def test_explicit_distribution_and_activation_are_independent():
    for text in (
        BGP + REMOTE + AF,
        IGP + EXPORT,
        BGP + AF + REMOTE + IGP + EXPORT,
        BGP + REMOTE + AF + NEIGHBOR + "address-family ipv4-unicast maximum-prefix 100\n",
    ):
        require_valid(text)
        model = parse("vyos", text)
        output = translate("vyos", model)
        assert (AF in output) == (AF in text)
        assert (EXPORT in output) == (EXPORT in text)
        assert parse("vyos", output) == model
        review = check_device("vyos", text, readback=output)
        assert not review.passed_offline_checks
        assert "vyos-link-state-export-and-collector-review-required" in review.candidate.issues
        for profile in ("iosxe", "iosxe_sdwan", "ios", "iosxr", "nxos", "eos", "sonic"):
            with pytest.raises(ConfigError):
                translate(profile, model)


@pytest.mark.parametrize(
    "text",
    [
        BGP + AF,
        BGP + REMOTE + AF + AF,
        IGP + EXPORT + EXPORT,
        EXPORT,
        BGP + REMOTE + AF.strip() + " maximum-prefix 100\n",
    ],
)
def test_reject_incomplete_or_duplicated_ls(text):
    with pytest.raises(ConfigError):
        parse("vyos", text)


def test_ls_does_not_silently_discard_unicast_options():
    model = parse("vyos", BGP + REMOTE + AF)
    af = model[ROOT]["routing"]["bgp"]["neighbor"][0]["neighbor-afi-safi"][0]
    af["config"]["route-map-in"] = "IMPORT"
    with pytest.raises(ConfigError):
        validate(model)
    af["config"].pop("route-map-in")
    af["profile"] = "nxos"
    with pytest.raises(ConfigError):
        validate(model)
