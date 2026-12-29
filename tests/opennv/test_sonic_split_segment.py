"""Bounded parser coverage for the existing packaged SONiC FRR SR cases."""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest

from opennv_rosetta.frr_split import (
    IsisPrefixSid,
    parse_frr_split,
    render_frr_split,
    validate_frr_split,
)
from opennv_rosetta.model import ConfigError

ROOT = Path(__file__).resolve().parents[2]
CASES = json.loads((ROOT / "lab/sonic/segment/cases.json").read_text(encoding="utf-8"))


def test_four_observed_positive_segment_cases_round_trip_canonically():
    positive = [case for case in CASES if case["expect_syntax"]]
    assert len(positive) == 4
    for case in positive:
        typed = parse_frr_split(case["native"])
        rendered = render_frr_split(typed)
        assert parse_frr_split(rendered) == typed, case["id"]
        assert render_frr_split(parse_frr_split(rendered)) == rendered, case["id"]
        assert typed.isis_router is not None and typed.isis_router.segment_routing


def test_two_observed_negative_segment_cases_are_rejected():
    negative = [case for case in CASES if not case["expect_syntax"]]
    assert len(negative) == 2
    for case in negative:
        with pytest.raises(ConfigError):
            parse_frr_split(case["native"])


@pytest.mark.parametrize(
    "replacement",
    [
        {"srgb_start": 16, "srgb_end": 65551},  # Block exceeds the FRR 65535 size limit.
        {"srgb_start": 16000, "srgb_end": 23999, "srlb_start": 23000, "srlb_end": 23999},
        {
            "srgb_start": 16000,
            "srgb_end": 23999,
            "prefix_sids": (IsisPrefixSid("192.0.2.8/32", "index", 8000),),
        },
        {
            "srgb_start": 16000,
            "srgb_end": 23999,
            "prefix_sids": (IsisPrefixSid("192.0.2.8/32", "absolute", 24000),),
        },
        {
            "srgb_start": 16000,
            "srgb_end": 23999,
            "prefix_sids": (
                IsisPrefixSid("192.0.2.8/32", "index", 4),
                IsisPrefixSid("192.0.2.9/32", "absolute", 16004),
            ),
        },
        {"srgb_start": None, "srgb_end": None, "srlb_start": 24000, "srlb_end": 24999},
        {"srgb_start": 16000, "srgb_end": 23999, "node_msd": 17},
    ],
)
def test_typed_segment_merge_rejects_out_of_range_or_ambiguous_data(replacement):
    base = parse_frr_split(CASES[0]["native"])
    router = replace(base.isis_router, segment_routing=True, **replacement)
    with pytest.raises(ConfigError):
        validate_frr_split(replace(base, isis_router=router))


def test_implicit_default_srgb_bounds_index():
    base = parse_frr_split(CASES[2]["native"])
    router = replace(
        base.isis_router,
        prefix_sids=(IsisPrefixSid("2001:db8:100::1/128", "index", 8000),),
    )
    with pytest.raises(ConfigError):
        validate_frr_split(replace(base, isis_router=router))


@pytest.mark.parametrize(
    "router_config",
    [
        {
            "segment_routing": True,
            "srgb_start": 16000,
            "srgb_end": 23999,
            "prefix_sids": (
                IsisPrefixSid("192.0.2.8/32", "index", 4, "no-php-flag"),
                IsisPrefixSid("192.0.2.9/32", "absolute", 16004, "explicit-null"),
            ),
        },
        {
            "segment_routing": True,
            "prefix_sids": (
                IsisPrefixSid("192.0.2.8/32", "index", 4),
                IsisPrefixSid("192.0.2.9/32", "absolute", 16004),
            ),
        },
        {
            "segment_routing": True,
            "srgb_start": 16000,
            "srgb_end": 23999,
            "prefix_sids": (IsisPrefixSid("192.0.2.8/32", "index", 4, "unknown"),),
        },
    ],
)
def test_effective_sid_collisions_and_unsupported_flags_are_rejected(router_config):
    base = parse_frr_split(CASES[0]["native"])
    router = replace(base.isis_router, **router_config)
    with pytest.raises(ConfigError):
        validate_frr_split(replace(base, isis_router=router))


@pytest.mark.parametrize(
    "suffix",
    [
        " segment-routing global-block 23999 16000",
        " segment-routing global-block 16000 23999 local-block 23000 24000",
        " segment-routing global-block 16000 16000",
        " segment-routing global-block 16000 23999 local-block 80 80",
        " segment-routing global-block 14999 15000",
        " segment-routing global-block 15999 17000",
        " segment-routing prefix 192.0.2.1/32 index 8000",
        " segment-routing prefix 192.0.2.1/32 absolute 24000",
        " segment-routing node-msd 17",
        " segment-routing prefix 192.0.2.1/32 index 1 nonsense",
    ],
)
def test_malformed_or_unsafe_segment_text_fails_closed(suffix):
    source = "router isis LAB\n net 49.0001.0000.0000.0001.00\n segment-routing on\n"
    if "prefix " in suffix:
        source += " segment-routing global-block 16000 23999\n"
    with pytest.raises(ConfigError):
        parse_frr_split(source + suffix + "\n!\ninterface Ethernet0\n ip router isis LAB\n!\n")
