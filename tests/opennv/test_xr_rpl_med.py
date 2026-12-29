"""IOS XR RPL distinguishes MED operands, fallthrough and attach points."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate

BGP = """router bgp 64512
 neighbor 192.0.2.2
  remote-as 64513
  address-family ipv4 unicast
   route-policy LAB-MED {}
"""
RIP = """router rip
 interface GigabitEthernet0/0/0/0
  route-policy LAB-MED {}
"""


def policy(operand):
    return f"route-policy LAB-MED\n set med {operand}\n pass\nend-policy\n"


def entry(model):
    return model[ROOT]["routing-policy"]["route-policy"][0]


@pytest.mark.parametrize(
    ("operand", "expected"),
    [
        ("0", {"value": 0}),
        ("156", {"value": 156}),
        ("4294967295", {"value": 4294967295}),
        ("max-reachable", {"source": "max-reachable"}),
        ("igp-cost", {"source": "igp-cost"}),
        ("+ 10", {"increase": 10}),
        ("- 10", {"decrease": 10}),
        ("+ 4294967295", {"increase": 4294967295}),
        ("- 0", {"decrease": 0}),
    ],
)
def test_xr_med_operand_is_preserved(operand, expected):
    native = policy(operand)
    model = parse("iosxr", native)
    assert entry(model) == {"name": "LAB-MED", "set-med": expected}
    assert translate("iosxr", model).strip() == native.strip()
    assert (
        "iosxr-bgp-med-and-attachment-review-required"
        in check_device("iosxr", native).candidate.issues
    )


@pytest.mark.parametrize(
    "operand",
    [
        "1 2",
        "rtt",
        "01",
        "+ -10",
        "+ 01",
        "+ 4294967296",
        "4294967296",
        "- 4294967296",
        "igp",
        "max",
        "$med_param",
        "10\n set med 100",
        "igp-cost\n set med max-reachable",
    ],
)
def test_reject_unsupported_rpl_or_repeated_actions(operand):
    with pytest.raises(ConfigError):
        parse("iosxr", policy(operand))


@pytest.mark.parametrize(
    "operand",
    [
        {},
        {"source": "maximum"},
        {"increase": True},
        {"value": -1},
        {"decrease": 4294967296},
        {"value": "10"},
        {"value": 10, "increase": 10},
        {"source": "igp-cost", "value": 0},
    ],
)
def test_bad_med_payloads(operand):
    model = parse("iosxr", policy("75"))
    entry(model)["set-med"] = operand
    with pytest.raises(ConfigError):
        validate(model)


def test_rpl_med_cannot_accompany_unconditional_drop():
    model = parse("iosxr", "route-policy LAB-MED\n drop\nend-policy\n")
    entry(model)["set-med"] = {"value": 75}
    with pytest.raises(ConfigError):
        validate(model)


def test_literal_maximum_cannot_replace_reachable_keyword():
    a, b = policy("4294967295"), policy("max-reachable")
    assert check_device("iosxr", a, readback=b).comparison == "different"
    with pytest.raises(ConfigError, match="MED policy"):
        merge(parse("iosxr", a), parse("iosxr", b))


@pytest.mark.parametrize("profile", ("ios", "iosxe", "iosxe_sdwan", "nxos", "eos", "vyos", "sonic"))
def test_rpl_has_no_implicit_route_map_mapping(profile):
    with pytest.raises(ConfigError):
        translate(profile, parse("iosxr", policy("156")))


def test_igp_cost_requires_outbound_bgp_even_when_policy_is_defined_last():
    for config in (BGP.format("in") + policy("igp-cost"), policy("igp-cost") + BGP.format("in")):
        with pytest.raises(ConfigError, match="outbound BGP"):
            parse("iosxr", config)
    for operand, direction in (("igp-cost", "out"), ("75", "in"), ("- 10", "out")):
        data = parse("iosxr", policy(operand) + BGP.format(direction))
        assert parse("iosxr", translate("iosxr", data)) == data
    for direction in ("in", "out"):
        with pytest.raises(ConfigError, match="BGP policy"):
            parse("iosxr", policy("75") + RIP.format(direction))


def test_xr_med_conditional_has_an_explicit_else_drop_and_closed_reference():
    rows = json.loads(
        (Path(__file__).resolve().parents[2] / "fixtures/research/iosxr.json").read_text()
    )
    native = next(row["native"] for row in rows if row["id"] == "iosxr-rpl-med-destination")
    model = parse("iosxr", native)
    assert entry(model) == {
        "name": "LAB-MED",
        "prefix-set-ref": "LAB-V4",
        "local-preference": 150,
        "add-community": "64512:70",
        "set-med": {"value": 70},
    }
    assert parse("iosxr", translate("iosxr", model)) == model
    for bad in (
        native.replace("  drop\n", ""),
        native.replace("  pass\n", ""),
        native.replace("set med", "set metric"),
    ):
        with pytest.raises(ConfigError):
            parse("iosxr", bad)
