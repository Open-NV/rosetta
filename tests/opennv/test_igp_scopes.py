"""Check whole-device ownership, rejection boundaries and the five live cEOS scopes."""

import json
from pathlib import Path

import pytest

from lab.eos.campaign.run import filter_readback, get_case_set
from lab.eos.campaign.validate_report import validate_report
from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate
from opennv_rosetta.references import check_references

BASE = Path(__file__).parents[2] / "fixtures"
EOS = BASE / "captures/eos/isis-mt"
XR = """segment-routing global-block 16000 23999
interface Loopback0
 ipv4 address 192.0.2.1 255.255.255.255
interface TenGigE0/0/0/1
 ipv4 address 198.51.100.1 255.255.255.252
router isis CORE
 net 49.0001.0000.0000.0101.00
 address-family ipv4 unicast
  metric-style wide
  segment-routing mpls sr-prefer
  segment-routing prefix-sid-map advertise-local
  segment-routing prefix-sid-map receive disable
 interface Loopback0
  address-family ipv4 unicast
   prefix-sid index 101
 interface TenGigE0/0/0/1
  point-to-point
  address-family ipv4 unicast
   adjacency-sid index 32 protected
segment-routing
 mapping-server
  prefix-sid-map
   address-family ipv4
    203.0.113.0/32 2048 range 8
"""


def test_scoped_readbacks_assemble_once_and_preserve_both_metric_families():
    path = EOS / "trial-1.json"
    checked = validate_report(path)
    assert len(checked) == 5 and all(r[1] == "passed" for r in checked)
    trial = json.loads(path.read_text())
    _, plans, _ = get_case_set(trial["case_set_id"])
    first, second, *links = [r["readback"] for r in trial["cases"]]
    assert first[1] == second[1] == "router isis EOS-ISIS-LAB"
    lines = [first[0], second[0], *first[1:], *second[2:]] + sum(links, [])
    actual = (EOS / "combined-scoped.cfg").read_text()
    assert actual == "\n".join(lines) + "\n"
    assert len(lines) == 31
    expected = json.loads((EOS / "combined-expected.json").read_text())
    assert parse("eos", actual) == expected
    assert not check_references(expected)
    assert parse("eos", translate("eos", expected)) == expected
    assert check_device("eos", actual).candidate.issues == (
        "eos-isis-topology-cost-and-peer-review-required",
    )
    assert sum(len(plan["expected"]) for plan in plans) == 32
    for plan in plans:
        assert [s["command"] for s in plan["steps"] if s["command"] != "configure"] == [
            line.strip() for line in plan["expected"]
        ]
        assert filter_readback(actual, plan["expected"]) == (plan["expected"], [])
    for n, link in enumerate(expected[ROOT]["routing"]["isis-process"][0]["interface"], 1):
        assert link["metric"] == 29 + n and link["ipv6-metric"] == 69 + n
        assert link.get("multi-topology-family") == {1: ["ipv4-unicast"], 2: ["ipv6-unicast"]}.get(
            n
        )


def test_per_port_costs_require_the_intended_address_families():
    missing = (
        (EOS / "combined-scoped.cfg")
        .read_text()
        .replace("   ipv6 address 2001:db8:71::1/64\n", "")
        .replace("   ipv6 address 2001:db8:73::1/64\n", "")
    )
    assert {r.code for r in check_references(parse("eos", missing))} == {
        "eos-isis-dual-stack-port",
        "eos-isis-ipv6-cost-port",
    }


def test_xr_composed_activation_ownership_and_canonical_echo():
    model = parse("iosxr", XR)
    result = translate("iosxr", model)
    assert result.count("segment-routing mpls") == result.count("router isis CORE") == 1
    assert (
        result.count("prefix-sid index 101")
        == result.count("adjacency-sid index 32 protected")
        == 1
    )
    assert result.count("segment-routing prefix-sid-map") == 2
    assert parse("iosxr", result) == model
    assert not check_references(model)
    assert not check_device("iosxr", XR).passed_offline_checks
    with pytest.raises(ConfigError):
        translate("iosxe", model)


@pytest.mark.parametrize(
    "before,after",
    [
        ("  point-to-point\n", ""),
        ("  segment-routing mpls sr-prefer\n", ""),
        ("index 101", "index 8000"),
        ("index 101", "absolute 15999"),
        ("index 101", "absolute 24000"),
        ("index 101", "index 2054"),
        ("2048 range 8", "7999 range 2"),
        ("2048 range 8", "2048 range 0"),
        ("Loopback0\n  address-family", "TenGigE0/0/0/2\n  address-family"),
        ("   address-family ipv4\n    203.0.113.0/32 2048 range 8", "   address-family ipv4"),
    ],
)
def test_xr_scope_and_label_collisions_are_rejected(before, after):
    assert before in XR
    with pytest.raises(ConfigError):
        parse("iosxr", XR.replace(before, after))


def test_xr_references_dont_silently_supply_missing_physical_or_mapping_state():
    no_physical = (
        "router isis " + XR.split("router isis ")[1].split("\nsegment-routing\n")[0] + "\n"
    )
    model = parse("iosxr", no_physical)
    assert {i.code for i in check_references(model)} >= {
        "xr-prefix-sid-interface-address",
        "xr-adjacency-sid-interface-address",
        "xr-local-prefix-sid-map",
    }
    assert parse("iosxr", translate("iosxr", model)) == model


def test_xr_model_cannot_reassign_a_sid_to_a_different_unconfigured_link():
    model = parse("iosxr", XR)
    model[ROOT]["xr-segment"]["sid"]["adjacency-sid"][0]["interface"] = "TenGigE0/0/0/2"
    with pytest.raises(ConfigError):
        validate(model)


def test_xr_research_fragment_lacks_explicit_point_to_point():
    row = next(
        r
        for r in json.loads((BASE / "research/iosxr.json").read_text())
        if r["id"] == "iosxr-sr-mpls-isis-adjacency-sid"
    )
    assert "point-to-point" not in row["native"]
    with pytest.raises(ConfigError, match="point-to-point"):
        parse("iosxr", row["native"])


LOCAL = "segment-routing local-block 15000 15999\n"


@pytest.mark.parametrize("value", ["index 101", "index 999", "absolute 15101", "absolute 15999"])
def test_xr_local_and_global_blocks_use_independent_offsets(value):
    original = LOCAL + XR.replace("adjacency-sid index 32", "adjacency-sid " + value)
    model = parse("iosxr", original)
    assert model[ROOT]["xr-segment"]["srlb"] == {"first": 15000, "last": 15999}
    assert parse("iosxr", translate("iosxr", model)) == model
    assert (
        "iosxr-srlb-active-pending-and-label-conflict-review-required"
        in check_device("iosxr", original).candidate.issues
    )


@pytest.mark.parametrize(
    "bad",
    [
        "segment-routing local-block 14999 15999",
        "segment-routing local-block 15000 16000",
        "segment-routing local-block 15002 15000",
        "segment-routing local-block 35000 297143",
        "segment-routing local-block 1048000 1048575",
        "segment-routing local-block " + "9" * 5000 + " 15999",
        LOCAL + LOCAL,
    ],
)
def test_local_block_range_global_overlap_and_duplicate_are_rejected(bad):
    with pytest.raises(ConfigError):
        parse("iosxr", bad + "\n" + XR)


@pytest.mark.parametrize(
    "bad",
    [
        LOCAL + XR.replace("adjacency-sid index 32", "adjacency-sid index 1000"),
        LOCAL + XR.replace("adjacency-sid index 32", "adjacency-sid absolute 14999"),
        XR.replace("adjacency-sid index 32", "adjacency-sid absolute 18048"),
        XR.split("\n", 1)[1].replace("prefix-sid index 101", "prefix-sid index 2048"),
        LOCAL + XR.split("\n", 1)[1].replace("prefix-sid index 101", "prefix-sid absolute 15040"),
    ],
)
def test_adj_sid_and_mapping_label_allocations_cannot_overlap(bad):
    with pytest.raises(ConfigError):
        parse("iosxr", bad)


@pytest.mark.parametrize(
    "key,bad",
    [
        ("isis", None),
        ("isis", [{"instance": "CORE", "family": [], "sr-mpls": True}]),
        ("locator", [{"name": 1, "prefix": "2001:db8::/48"}]),
        ("segment-list", [{"name": None, "segment": []}]),
        (
            "policy",
            [
                {
                    "name": "TE",
                    "color": 12,
                    "endpoint": "192.0.2.4",
                    "path-kind": [],
                    "preference": 50,
                }
            ],
        ),
        (
            "policy",
            [
                {
                    "name": "TE",
                    "color": 12,
                    "endpoint": "192.0.2.4",
                    "path-kind": "explicit",
                    "preference": 50,
                }
            ],
        ),
        ("srlb", {"first": True, "last": 16000}),
    ],
)
def test_invalid_segment_lists_have_consistent_validation_errors(key, bad):
    from opennv_rosetta import xr_segment

    model = {
        "profile": "iosxr",
        "isis": [],
        "srgb": [],
        "locator": [],
        "segment-list": [],
        "policy": [],
        key: bad,
    }
    with pytest.raises(ConfigError):
        xr_segment.validate(model)
