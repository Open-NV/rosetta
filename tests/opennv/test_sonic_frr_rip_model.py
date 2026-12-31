import json
from pathlib import Path

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.sonic_frr_rip import ROOT, parse, render, validate

ROOT_DIR = Path(__file__).resolve().parents[2]
CASES = ROOT_DIR / "lab" / "sonic" / "rip" / "cases.json"
PARTNER = ROOT_DIR / "lab" / "sonic" / "rip" / "dual-stack-partner.cfg"
GUARD = ROOT_DIR / "lab" / "sonic" / "rip" / "guard"


def test_supported_frr_cases_round_trip_through_yang_model():
    for case in json.loads(CASES.read_text(encoding="utf-8")):
        if case["expect_syntax"]:
            model = parse(case["native"])
            assert validate(model) == model
            assert parse(render(model)) == model
        else:
            with pytest.raises(ConfigError):
                parse(case["native"])


def test_partner_and_dual_stack_fixtures_preserve_field_order_and_optionality():
    for path in (
        PARTNER,
        ROOT_DIR / "lab" / "sonic" / "rip" / "partner" / "partner-a.cfg",
        ROOT_DIR / "lab" / "sonic" / "rip" / "partner" / "partner-b.cfg",
        ROOT_DIR / "lab" / "sonic" / "rip" / "partner" / "partner-cross-a.cfg",
        ROOT_DIR / "lab" / "sonic" / "rip" / "partner" / "partner-cross-b.cfg",
        ROOT_DIR / "lab" / "sonic" / "rip" / "partner" / "partner-passive-both.cfg",
        ROOT_DIR / "lab" / "sonic" / "rip" / "partner" / "partner-passive4.cfg",
        ROOT_DIR / "lab" / "sonic" / "rip" / "partner" / "partner-passive6.cfg",
    ):
        model = parse(path.read_text(encoding="utf-8"))
        assert parse(render(model)) == model
    model = parse(PARTNER.read_text(encoding="utf-8"))
    assert [item["kind"] for item in model[ROOT]["protocol"]] == ["rip", "ripng"]
    assert [item["name"] for item in model[ROOT]["prefix-list"]] == [
        "PARTNER-IN",
        "PARTNER-OUT",
        "PARTNER-IN",
        "PARTNER-OUT",
    ]


@pytest.mark.parametrize("path", sorted(GUARD.glob("*.cfg")))
def test_guard_fixtures_round_trip(path):
    model = parse(path.read_text(encoding="utf-8"))
    assert parse(render(model)) == model


def test_range_and_default_block_entries_keep_optional_bounds():
    model = parse((GUARD / "range.cfg").read_text(encoding="utf-8"))
    entries = [entry for row in model[ROOT]["prefix-list"] for entry in row["entry"]]
    assert entries[0]["ge"] == 24 and entries[0]["le"] == 26
    assert entries[1] == {
        "sequence": 10,
        "action": "permit",
        "prefix": "198.51.100.0/24",
    }
    both = parse((GUARD / "both.cfg").read_text(encoding="utf-8"))
    assert both[ROOT]["prefix-list"][0]["entry"][0] == {
        "sequence": 10,
        "action": "deny",
        "prefix": "0.0.0.0/0",
        "le": 32,
    }


@pytest.mark.parametrize(
    "mutate",
    [
        lambda model: model.update({"unexpected": True}),
        lambda model: model[ROOT]["protocol"][0].update({"unexpected": True}),
        lambda model: model[ROOT]["protocol"][0].update({"version": True}),
        lambda model: model[ROOT]["protocol"][0]["network"].append("2001:db8::/64"),
        lambda model: model[ROOT]["prefix-list"][0]["entry"][0].update({"le": True}),
        lambda model: model[ROOT]["prefix-list"][0]["entry"][0].update({"ge": 99}),
    ],
)
def test_invalid_yang_types_unknown_keys_and_ranges_fail_closed(mutate):
    model = parse((GUARD / "both.cfg").read_text(encoding="utf-8"))
    mutate(model)
    with pytest.raises(ConfigError, match="^Invalid FRR RIP YANG data$"):
        validate(model)


@pytest.mark.parametrize("field", ["prefix-list", "filter", "passive-interface"])
def test_explicit_empty_lists_cannot_disappear_on_render(field):
    model = parse("router rip\n version 2\n network Ethernet0\n")
    parent = model[ROOT] if field == "prefix-list" else model[ROOT]["protocol"][0]
    parent[field] = []
    with pytest.raises(ConfigError):
        render(model)


def test_cross_family_filter_reference_is_rejected():
    text = (
        "ipv6 prefix-list ONLY6 seq 10 permit 2001:db8::/32\n"
        "router rip\n version 2\n network Ethernet0\n"
        " distribute-list prefix ONLY6 in Ethernet0\n"
    )
    with pytest.raises(ConfigError, match="^Invalid FRR RIP YANG data$"):
        parse(text)

    model = parse((GUARD / "both.cfg").read_text(encoding="utf-8"))
    model[ROOT]["protocol"][0]["filter"][0]["prefix-list"] = "PARTNER-IN"
    model[ROOT]["prefix-list"][0]["family"] = "ipv6"
    with pytest.raises(ConfigError, match="^Invalid FRR RIP YANG data$"):
        render(model)


@pytest.mark.parametrize("value", [None, "", [], {ROOT: {"protocol": []}}])
def test_malformed_inputs_return_value_free_config_error(value):
    with pytest.raises(ConfigError, match="^Invalid FRR RIP YANG data$"):
        validate(value)
    with pytest.raises(ConfigError, match="^Invalid FRR RIP YANG data$"):
        parse(value)
