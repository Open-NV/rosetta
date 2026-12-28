"""Ensure unrelated BGP policy and route redistribution can coexist in CONFIG_DB."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.model import validate
from opennv_rosetta.references import check_references

CASES = json.loads((Path(__file__).parents[2] / "fixtures/research/sonic.json").read_text())
NATIVE = next(row["native"] for row in CASES if row["id"] == "sonic-redistribute-static-bgp")


@pytest.mark.parametrize("reverse", [False, True])
def test_whole_map_ownership_does_not_depend_on_table_or_statement_order(reverse):
    db = json.loads(NATIVE)
    db["ROUTE_MAP"]["LAB-REDIST|20"] = {"route_operation": "deny"}
    db["ROUTE_MAP"]["OTHER|10"] = {"route_operation": "permit", "set_local_pref": "192"}
    if reverse:
        db["ROUTE_MAP"] = dict(reversed(db["ROUTE_MAP"].items()))
        db = dict(reversed(db.items()))
    native = json.dumps(db)
    model = parse("sonic", native)
    device = model[ROOT]
    assert {r["name"] for r in device["routing-policy"]["route-map"]} == {"OTHER"}
    assert len(device["sonic-redistribution"]["route-map-statement"]) == 2
    assert json.loads(translate("sonic", model)) == db
    assert not check_references(model)
    assert (
        "redistribution-route-export-review-required"
        in check_device("sonic", native).candidate.issues
    )
    device["routing-policy"]["route-map"][0]["name"] = "LAB-REDIST"
    with pytest.raises(ConfigError):
        validate(model)


def test_missing_external_redistribution_definitions_are_visible():
    native = json.dumps({"ROUTE_REDISTRIBUTE": {"VrfBlue|static|bgp|ipv6": {"route_map": ["LAB"]}}})
    model = parse("sonic", native)
    assert {r.code for r in check_references(model)} == {
        "redistribution-vrf",
        "redistribution-map-set",
        "redistribution-map-statement",
    }
    assert parse("sonic", translate("sonic", model)) == model


@pytest.mark.parametrize("proto,family", [("ospf", "ipv6"), ("ospf3", "ipv4")])
def test_export_af_incompatible_with_source_process(proto, family):
    with pytest.raises(ConfigError):
        parse(
            "sonic",
            json.dumps(
                {"ROUTE_REDISTRIBUTE": {f"default|{proto}|bgp|{family}": {"metric": "100"}}}
            ),
        )


def test_unfiltered_exports_need_distinct_review():
    native = json.dumps({"ROUTE_REDISTRIBUTE": {"default|static|bgp|ipv6": {"metric": "0"}}})
    assert (
        "unfiltered-redistribution-review-required"
        in check_device("sonic", native).candidate.issues
    )
