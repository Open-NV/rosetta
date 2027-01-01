"""Isolation boundaries for IOS XR E-Tree and ordinary split horizon."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate
from opennv_rosetta.openconfig import to_openconfig
from opennv_rosetta.references import check_references

FIXTURES = Path(__file__).parents[2] / "fixtures"
CASES = {
    case["id"].removeprefix("iosxr-etree-"): case["native"]
    for kind in ("research", "hardware")
    for case in json.loads((FIXTURES / kind / "iosxr.json").read_bytes())
    if case["id"].startswith("iosxr-etree-")
}
EVI = "evpn\n evi 305\n"
BRIDGE = "l2vpn\n bridge group ACCESS\n  bridge-domain RETAIL\n"
PORT = "   interface TenGigE0/0/0/1.305\n"
SHG = "    split-horizon group\n"
FORWARDING = "xr-etree-root-and-leaf-forwarding-review-required"
UNKNOWN = "xr-etree-mixed-ports-unknown-unicast-review-required"
SINGLE = "xr-single-split-horizon-attachment-in-bridge"


def issues(name):
    raw = CASES[name]
    report = check_device("iosxr", raw, readback=raw)
    assert not report.passed_offline_checks
    return set(report.candidate.issues)


@pytest.mark.parametrize("name", sorted(CASES))
def test_synthetic_bindings_resolve_and_round_trip(name):
    model = parse("iosxr", CASES[name])
    assert not check_references(model)
    assert parse("iosxr", translate("iosxr", model)) == model
    assert merge(model, model) == model
    with pytest.raises(ConfigError):
        translate("iosxe", model)
    with pytest.raises(ConfigError):
        to_openconfig(model, platform="iosxr")


@pytest.mark.parametrize("scope", ["domain", "instance"])
def test_compact_and_nested_roles_remain_at_source_scope(scope):
    model = parse("iosxr", CASES[scope + "-compact"])
    assert model == parse("iosxr", CASES[scope + "-nested"])
    evpn = model[ROOT]["xr-evpn"]
    assert ("etree-role" in evpn["evi"][0]) == (scope == "instance")
    assert ("etree-role" in evpn["bridge-association"][0]) == (scope == "domain")
    assert all("etree-role" not in row for row in model[ROOT]["xr-services"]["ethernet-service"])
    assert FORWARDING in issues(scope + "-compact")


def test_mixed_ports_and_unknown_unicast_are_independent():
    model = parse("iosxr", CASES["mixed"])
    ports = model[ROOT]["xr-services"]["ethernet-service"]
    assert [row.get("etree-role") for row in ports] == [None, "leaf", "leaf"]
    assert all("split-horizon" not in row for row in ports)
    assert "etree-role" not in model[ROOT]["xr-evpn"]["bridge-association"][0]
    assert {FORWARDING, UNKNOWN} <= issues("mixed")
    assert UNKNOWN not in issues("mixed-suppressed")
    assert FORWARDING in issues("mixed-suppressed")
    assert FORWARDING not in issues("only-root")
    with pytest.raises(ConfigError):
        merge(parse("iosxr", CASES["access"]), model)


def test_paired_local_members_and_default_uplink_do_not_require_evpn():
    model = parse("iosxr", CASES["pair"])
    assert "xr-evpn" not in model[ROOT]
    ports = model[ROOT]["xr-services"]["ethernet-service"]
    assert [row.get("split-horizon") for row in ports] == [None, True, True]
    assert all("etree-role" not in row for row in ports)
    assert SINGLE in issues("one")
    assert SINGLE in issues("two-bridges")
    for key in ["pair", "removed", "four", "hub-pw", "traffic-hub"]:
        assert SINGLE not in issues(key)
        assert FORWARDING not in issues(key)


def test_route_target_leaf_is_distinct_from_label_leaf():
    model = parse("iosxr", CASES["rt-control-word"])
    row = model[ROOT]["xr-evpn"]["evi"][0]
    assert row["etree-role"] == "rt-leaf"
    assert row["control-word-disable"] is True
    assert row["route-target-import"] == ["64512:305"]
    assert row["route-target-export"] == ["64512:5305"]
    root = parse("iosxr", CASES["rt-root"])[ROOT]["xr-evpn"]["evi"][0]
    assert root["route-target-import"] == row["route-target-export"]
    assert root["route-target-export"] == row["route-target-import"]
    report = issues("rt-control-word")
    assert "xr-evpn-peer-control-word-review-required" in report
    assert "xr-etree-all-active-and-route-target-review-required" in report
    assert "xr-etree-all-active-segment-unresolved" not in report
    assert "xr-etree-route-target-policy-incomplete" not in report
    model[ROOT]["xr-evpn"]["ethernet-segment"][0]["load-balancing-mode"] = "single-active"
    with pytest.raises(ConfigError):
        validate(model)


def test_incomplete_service_needs_instance_and_local_attachment():
    for fragment, missing in [
        (EVI + "  etree leaf\n", "xr-etree-evi-bridge"),
        (BRIDGE + PORT + "    etree leaf\n", "xr-etree-attachment-evi"),
        (BRIDGE + "   etree leaf\n   evi 305\n", "xr-etree-bridge-attachment"),
    ]:
        model = parse("iosxr", fragment)
        assert missing in {issue.code for issue in check_references(model)}
    result = check_device("iosxr", EVI + "  etree rt-leaf\n")
    assert "xr-etree-route-target-policy-incomplete" in result.candidate.issues
    assert "xr-etree-bvi-root-and-irb-review-required" in issues("instance-bvi")


@pytest.mark.parametrize(
    "raw",
    [
        EVI + "  etree\n",
        EVI + "  etree root\n",
        EVI + "  etree\n   bad\n",
        EVI + "  etree leaf\n  etree rt-leaf\n",
        EVI + "  etree\n   leaf\n   leaf\n",
        EVI + "  etree leaf extra\n",
        EVI + "  control-word-disable\n  control-word-disable\n",
        EVI + "  etree\n  advertise-mac\n",
        EVI + "  bgp\n   etree leaf\n",
        BRIDGE + "   etree rt-leaf\n   evi 305\n",
        BRIDGE + "   etree leaf\n",
        BRIDGE + "   etree\n   evi 305\n",
        BRIDGE + PORT + "    etree rt-leaf\n",
        BRIDGE + PORT + "    etree\n",
        BRIDGE + PORT + "    etree\n     root\n",
        BRIDGE + PORT + "    etree leaf\n    etree leaf\n",
        BRIDGE + PORT + SHG + SHG,
        BRIDGE + PORT + "    split-horizon group 2\n",
        BRIDGE + "   neighbor 192.0.2.1 pw-id 1\n    etree leaf\n",
        BRIDGE + "   etree leaf\n   routed interface BVI305\n   evi 305\n",
        EVI + "  etree rt-leaf\n" + BRIDGE + "   etree leaf\n   evi 305\n",
        EVI + "  etree leaf\n" + BRIDGE + PORT + "    etree leaf\n   evi 305\n",
        BRIDGE + "   etree leaf\n" + PORT + "    etree leaf\n   evi 305\n",
    ],
)
def test_conflicting_incomplete_and_misplaced_commands_fail_closed(raw):
    with pytest.raises(ConfigError):
        parse("iosxr", raw)


def test_structured_input_cannot_bypass_leaf_scope():
    model = parse("iosxr", CASES["mixed"])
    for key, value in [("etree-role", "rt-leaf"), ("etree-role", False), ("etree-role", "root")]:
        bad = deepcopy(model)
        bad[ROOT]["xr-services"]["ethernet-service"][1][key] = value
        with pytest.raises(ConfigError):
            validate(bad)
    model[ROOT]["xr-evpn"]["evi"][0]["control-word-disable"] = False
    with pytest.raises(ConfigError):
        validate(model)
