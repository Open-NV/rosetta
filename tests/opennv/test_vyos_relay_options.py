"""Verify directional Ethernet relay options through both parser entry points."""

import json
from itertools import product
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, dhcp_relay, parse, translate
from opennv_rosetta.vyos_paths import require_valid

REPO = Path(__file__).parents[2]
CASES = {
    row["id"]: row["native"]
    for row in json.loads((REPO / "fixtures/research/vyos.json").read_text())
    if row["feature"] == "dhcp-relay"
}
BASE = CASES["vyos-relay-omitted-options"]
PREFIX = "set service dhcp-relay "
OPTIONS = PREFIX + "relay-options "


@pytest.mark.parametrize("name", sorted(CASES))
def test_vyos_relay_corpus_path_validation_and_round_trip(name):
    text = CASES[name]
    assert require_valid(text).valid
    model = parse("vyos", text)
    rendered = translate("vyos", model)
    assert require_valid(rendered).valid
    assert parse("vyos", rendered) == model
    assert sorted(text.splitlines()) == sorted(rendered.splitlines())


@pytest.mark.parametrize(
    "policy,size,disabled",
    list(product(["append", "discard", "forward", "replace"], [64, 576, 1400], [False, True])),
)
def test_vyos_relay_option_product(policy, size, disabled):
    text = BASE + OPTIONS + f"relay-agents-packets {policy}\n" + OPTIONS + f"max-size {size}\n"
    if disabled:
        text += PREFIX + "disable\n"
    model = parse("vyos", text)
    row = model[ROOT]["dhcp-relay"]["relay"][0]
    assert row["relay-agents-packets"] == policy
    assert row["max-size"] == size
    assert ("disabled" in row) == disabled
    if disabled:
        assert row["disabled"] is True
    assert parse("vyos", translate("vyos", model)) == model


def test_defaults_and_omission_are_distinct():
    omitted = parse("vyos", BASE)
    explicit = parse("vyos", CASES["vyos-relay-forward-hop-10-size-576"])
    assert omitted != explicit
    row = omitted[ROOT]["dhcp-relay"]["relay"][0]
    assert not row.keys() & {"hop-count", "max-size", "disabled", "relay-agents-packets"}
    assert "relay-options" not in translate("vyos", omitted)


@pytest.mark.parametrize(
    "option",
    [
        "max-size 0",
        "max-size 63",
        "max-size 1401",
        "max-size 064",
        "max-size 6.4",
        "max-size " + "1" * 40,
        "hop-count 0",
        "hop-count 256",
        "relay-agents-packets permit",
    ],
)
def test_reject_invalid_relay_values(option):
    with pytest.raises(ConfigError):
        parse("vyos", BASE + OPTIONS + option + "\n")


@pytest.mark.parametrize(
    "first, second",
    [
        ("hop-count 2", "hop-count 3"),
        ("max-size 576", "max-size 1400"),
        ("relay-agents-packets forward", "relay-agents-packets discard"),
    ],
)
def test_conflicting_and_repeated_scalars_are_never_silently_overwritten(first, second):
    for trailer in [first, second]:
        with pytest.raises(ConfigError):
            parse("vyos", BASE + OPTIONS + first + "\n" + OPTIONS + trailer + "\n")


@pytest.mark.parametrize(
    "field,value",
    [
        ("disabled", False),
        ("disabled", 1),
        ("hop-count", True),
        ("max-size", 63),
        ("max-size", 1401),
        ("max-size", "64"),
        ("max-size", 64.0),
    ],
)
def test_raw_relay_model_cannot_bypass_option_types(field, value):
    model = dhcp_relay.parse(
        "vyos", "\n".join(line for line in BASE.splitlines() if line.startswith(PREFIX)) + "\n"
    )
    model["relay"][0][field] = value
    with pytest.raises(ConfigError):
        dhcp_relay.render("vyos", model)


@pytest.mark.parametrize(
    "tail",
    [
        "disable",
        "relay-options hop-count 4",
        "relay-options max-size 64",
        "relay-options relay-agents-packets forward",
    ],
)
def test_options_without_any_relay_endpoints_cannot_disappear(tail):
    with pytest.raises(ConfigError):
        dhcp_relay.parse("vyos", PREFIX + tail + "\n")


def test_reject_multiple_disable_or_mixed_deprecated_interface_mode():
    for tail in ["disable\n" + PREFIX + "disable", "interface eth1"]:
        with pytest.raises(ConfigError):
            parse("vyos", BASE + PREFIX + tail + "\n")
