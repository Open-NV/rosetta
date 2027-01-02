"""IS-IS options belong to the activated port regardless of their order in a capture."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.references import check_references

RESEARCH = Path(__file__).resolve().parents[2] / "fixtures/research"
CASES = {
    item["id"]: item["native"]
    for profile in ("nxos", "eos")
    for item in json.loads((RESEARCH / f"{profile}.json").read_text())
    if "-isis-" in item["id"]
}
NX = CASES["nxos-isis-ethernet-pair"]
EOS = CASES["eos-isis-ethernet-pair"]


def checked_process(profile, source):
    model = parse(profile, source)
    assert not check_references(model)
    assert parse(profile, translate(profile, model)) == model
    (process,) = model[ROOT]["routing"]["isis-process"]
    return process


def test_staged_nexus_process_must_not_invent_a_family_or_attachment():
    fragment = CASES["nxos-isis-level-instance"]
    process = checked_process("nxos", fragment)
    assert process["level"] == "level-2-only"
    assert "address-family" not in process and "interface" not in process
    rendered = translate("nxos", parse("nxos", fragment))
    assert "address-family" not in rendered and "ip router isis" not in rendered
    with pytest.raises(ConfigError):
        parse("nxos", fragment + "\n" + CASES["nxos-isis-interface-attach"])


def test_options_before_activation_resolve_on_the_right_transit_links():
    eos = checked_process("eos", EOS)
    transit, passive = eos["interface"]
    assert transit == {
        "name": "Ethernet4",
        "enabled": True,
        "metric": 30,
        "ipv6-metric": 70,
        "multi-topology-family": ["ipv6-unicast"],
    }
    assert passive == {"name": "Ethernet7", "enabled": True, "passive": True}
    nx = checked_process("nxos", NX)
    assert (nx["overload-mode"], nx["overload-seconds"]) == ("on-startup", 60)
    first, second = nx["interface"]
    assert first == {"name": "Ethernet1/24", "enabled": True, "activation-family": ["ipv4"]}
    assert second == {
        "name": "Ethernet1/31",
        "enabled": True,
        "activation-family": ["ipv4"],
        "hello-interval-level-2": 5,
        "hello-multiplier-level-2": 3,
        "metric-level-2": 20,
    }


@pytest.mark.parametrize(
    "profile,native,option,activation",
    [
        ("eos", EOS, "isis ipv6 metric 70", "isis enable LAB"),
        ("eos", EOS, "isis multi-topology address-family ipv6 unicast", "isis enable LAB"),
        ("nxos", NX, "isis hello-interval 5 level-2", "ip router isis LAB"),
        ("nxos", NX, "isis hello-multiplier 3 level-2", "ip router isis LAB"),
    ],
)
def test_duplicate_across_activation_and_settings_without_owner_fail(
    profile, native, option, activation
):
    earlier, _, later = native.partition(" " + option + "\n")
    before, _, after = later.partition(" " + activation + "\n")
    assert " " + activation + "\n" in later
    with pytest.raises(ConfigError):
        parse(profile, earlier + " " + option + "\n" + before + after)
    with pytest.raises(ConfigError):
        parse(
            profile,
            earlier
            + " "
            + option
            + "\n"
            + before
            + " "
            + activation
            + "\n "
            + option
            + "\n"
            + after,
        )


@pytest.mark.parametrize(
    "option",
    [
        "isis passive level-2",
        "isis hello-padding",
        "no isis hello-padding",
        "isis csnp-interval 30 level-2",
        "isis lsp-interval 100",
        "isis authentication-type md5 level-2\n"
        " isis authentication key-chain LAB level-2\n"
        " isis authentication-check level-2",
    ],
)
def test_nexus_reordering_does_not_change_settings(option):
    head, activation = NX.rsplit(" ip router isis LAB", 1)
    before = head + f" {option}\n ip router isis LAB" + activation
    after = NX + f" {option}\n"
    model = parse("nxos", before)
    assert model == parse("nxos", after)
    assert parse("nxos", translate("nxos", model)) == model


@pytest.mark.parametrize(
    "name",
    [
        "nxos-isis-interface-attach",
        "nxos-isis-interface-metric",
        "nxos-isis-overload-bit",
        "eos-isis-metric-interface",
        "eos-isis-ipv6-multitopology",
        "eos-isis-passive-interface",
    ],
)
def test_short_fragments_do_not_silently_gain_context(name):
    with pytest.raises(ConfigError):
        parse(name.split("-")[0], CASES[name])


@pytest.mark.parametrize(
    "profile,native,old,new",
    [
        ("eos", EOS, "passive ethernet 7", "passive ethernet 4"),
        ("eos", EOS, "isis ipv6 metric 70", "isis ipv6 metric 30"),
        ("nxos", NX, "on-startup 60", "always"),
        ("nxos", NX, "isis metric 20 level-2", "isis metric 25 level-2"),
    ],
)
def test_changed_interface_policy_is_detected(profile, native, old, new):
    result = check_device(profile, native, readback=native.replace(old, new))
    assert result.comparison == "different"
    assert result.changed_fields
