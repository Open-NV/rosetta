"""Nexus send-community belongs to one explicitly activated unicast neighbor family."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate

BASE = Path(__file__).parents[2]
RESEARCH = json.loads((BASE / "fixtures/research/nxos.json").read_text())
PEER = "feature bgp\nrouter bgp 64512\n neighbor 192.0.2.2\n  remote-as 64513\n"
REVIEW = "nxos-bgp-community-export-and-peer-refresh-review-required"


def family(version, suffix):
    return f"  address-family ipv{version} unicast\n   send-community{suffix}\n"


def families(model):
    (peer,) = model[ROOT]["routing"]["bgp"]["neighbor"]
    return {a["name"]: a for a in peer["neighbor-afi-safi"]}


@pytest.mark.parametrize("version", [4, 6])
@pytest.mark.parametrize("suffix", ["", " standard", " extended", " both"])
def test_preserve_explicit_keywords_and_bare_form_including_caps(version, suffix):
    text = PEER + family(version, suffix) + "   maximum-prefix 2000 80 discard\n"
    model = parse("nxos", text)
    row = families(model)[f"ipv{version}-unicast"]
    assert row["profile"] == "nxos"
    assert row["config"]["send-community"] == (suffix.strip() or "bare")
    assert row["config"]["peer-controls"]["discard-excess"] is True
    rendered = translate("nxos", model)
    assert [line.strip() for line in rendered.splitlines() if "send-community" in line] == [
        "send-community" + suffix
    ]
    assert parse("nxos", rendered) == model
    result = check_device("nxos", text, readback=rendered)
    assert result.comparison in {"identical", "equivalent-model"}
    assert REVIEW in result.candidate.issues
    assert not result.passed_offline_checks


def test_change_is_per_family_and_independent_of_receive_policy():
    native = (
        PEER + family(4, "") + "   maximum-prefix 800 75 warning-only\n" + family(6, " extended")
    )
    old = parse("nxos", native)
    new = parse("nxos", PEER + family(4, " both"))
    changed = merge(new, old)
    assert families(old)["ipv4-unicast"]["config"]["send-community"] == "bare"
    v4 = families(changed)["ipv4-unicast"]["config"]
    assert v4["send-community"] == "both"
    assert v4["peer-controls"]["warning-only"] is True
    assert families(old)["ipv6-unicast"] == families(changed)["ipv6-unicast"]
    assert parse("nxos", translate("nxos", changed)) == changed
    assert (
        check_device("nxos", native, readback=translate("nxos", changed)).comparison == "different"
    )


@pytest.mark.parametrize(
    "line",
    [
        " standard\n   send-community extended",
        " both\n   send-community both",
        " large",
        " both extended",
        " disabled",
        " bare",
        " all",
        " none",
        " 1",
    ],
)
def test_unknown_repeated_or_ambiguous_selection(line):
    with pytest.raises(ConfigError):
        parse("nxos", PEER + family(4, line))


@pytest.mark.parametrize(
    "prefix", [PEER, "router bgp 64512\n", PEER + "  address-family link-state\n"]
)
def test_requires_neighbor_unicast_scope(prefix):
    with pytest.raises(ConfigError):
        parse("nxos", prefix + "   send-community both\n")


@pytest.mark.parametrize(
    "profile", ["iosxr", "vyos", "ios", "iosxe", "iosxe_sdwan", "eos", "sonic"]
)
def test_no_cross_profile_export(profile):
    candidate = parse("nxos", PEER + family(4, " both"))
    with pytest.raises(ConfigError):
        translate(profile, candidate)
    row = families(candidate)["ipv4-unicast"]
    row["profile"] = profile
    with pytest.raises(ConfigError):
        validate(candidate)


def test_all_neighbor_examples_including_original_bare_case():
    examples = [
        row
        for row in RESEARCH
        if row["id"] == "nxos-bgp-feature" or row["id"].startswith("nxos-bgp-advertise-")
    ]
    assert len(examples) == 5
    for example in examples:
        native = example["native"]
        model = parse("nxos", native)
        assert parse("nxos", translate("nxos", model)) == model
        assert REVIEW in check_device("nxos", native).candidate.issues
