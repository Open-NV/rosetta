"""IOS XR ASR 9000 NAT44 CGN firewall and TCP sequence checks."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, merge, parse, translate, validate
from opennv_rosetta.device_check import check_device
from opennv_rosetta.references import check_references

BASE = Path(__file__).resolve().parents[2]
SERVICE = "service cgn EDGE"
NAT = "service-type nat44 NAT"


def test_guide_example_and_os_table_only_claim_nat44_settings():
    guide = (BASE / "docs/iosxr-cgn-firewall.md").read_text()
    source = guide.split("```text\n")[1].split("```")[0]
    expected = json.loads(guide.split("```json\n")[1].split("```")[0])
    service = parse("iosxr", source)[ROOT]["nat44"]["cgn-service"][0]
    assert service["vrf-map"] == [expected]
    page = (BASE / "README.md").read_text()
    xr = page.split("<strong>Cisco IOS XR</strong>")[1].split("</details>")[0]
    assert "NAT44 TCP sequence checks and return filters](docs/iosxr-cgn-firewall.md)" in xr
    assert " · Firewall · " not in xr


def test_two_vrfs_roundtrip_with_maps_and_firewall_options():
    native = (
        f"{SERVICE}\n {NAT}\n"
        "  inside-vrf GREEN\n"
        "   map outside-vrf PUBLIC address-pool 198.51.100.0/24\n"
        "   firewall protocol tcp\n"
        "    sequence-check 10\n"
        "  inside-vrf BLUE\n"
        "   map outside-vrf EXT address-pool 203.0.113.0/24\n"
        "   filter-policy ignore-port\n"
    )
    expected = {
        "profile": "iosxr",
        "cgn-service": [
            {
                "name": "EDGE",
                "service-type-name": "NAT",
                "vrf-map": [
                    {
                        "inside-vrf": "GREEN",
                        "outside-vrf": "PUBLIC",
                        "address-pool": "198.51.100.0/24",
                        "tcp-sequence-check": {"difference-window": 10},
                    },
                    {
                        "inside-vrf": "BLUE",
                        "outside-vrf": "EXT",
                        "address-pool": "203.0.113.0/24",
                        "filter-policy": "address-only",
                    },
                ],
            }
        ],
    }
    model = parse("iosxr", native)
    assert model[ROOT]["nat44"] == expected
    assert merge(model, model) == model
    rendered = translate("iosxr", model)
    assert parse("iosxr", rendered) == model


@pytest.mark.parametrize(
    ("tail", "expected"),
    [
        ("firewall protocol tcp\n    sequence-check", {"tcp-sequence-check": {}}),
        (
            "firewall protocol tcp\n    sequence-check 0",
            {"tcp-sequence-check": {"difference-window": 0}},
        ),
        (
            "firewall protocol tcp\n    sequence-check 1073725440",
            {"tcp-sequence-check": {"difference-window": 1073725440}},
        ),
        ("filter-policy", {"filter-policy": "address-and-port"}),
        (
            "filter-policy ignore-port",
            {"filter-policy": "address-only"},
        ),
    ],
)
def test_firewall_options_parse_validate_and_render(tail, expected):
    native = f"{SERVICE}\n {NAT}\n  inside-vrf GREEN\n   {tail}\n"
    model = parse("iosxr", native)
    assert model[ROOT]["nat44"]["cgn-service"][0]["vrf-map"][0] == {
        "inside-vrf": "GREEN",
        **expected,
    }
    assert parse("iosxr", translate("iosxr", model)) == model


@pytest.mark.parametrize(
    "native",
    [
        f"{SERVICE}\n {NAT}\n  inside-vrf GREEN\n",
        f"{SERVICE}\n {NAT}\n  inside-vrf GREEN\n   map outside-vrf PUBLIC address-pool 198.51.100.0/24\n   filter-policy\n   filter-policy ignore-port\n",
        f"{SERVICE}\n {NAT}\n  inside-vrf GREEN\n   map outside-vrf PUBLIC\n",
        f"{SERVICE}\n {NAT}\n  inside-vrf GREEN\n   map address-pool 198.51.100.0/24\n",
        f"{SERVICE}\n {NAT}\n  inside-vrf GREEN\n   firewall protocl tcp\n    sequence-check\n",
        f"{SERVICE}\n {NAT}\n  inside-vrf GREEN\n   firewall protocol udp\n    sequence-check\n",
        f"{SERVICE}\n {NAT}\n  inside-vrf GREEN\n   firewall protocol tcp\n    sequence-check 1073725441\n",
        f"{SERVICE}\n {NAT}\n  inside-vrf GREEN\n   filter-policy permit-all\n",
        f"{SERVICE}\n {NAT}\n  inside-vrf GREEN\n   firewall protocol tcp\n    sequence-check\n    sequence-check 10\n",
        f"{SERVICE}\n {NAT}\n  filter-policy\n",
        f"{SERVICE}\n {NAT}\n  inside-vrf GREEN\n   sequence-check 10\n",
        f"{SERVICE}\n {NAT}\n  inside-vrf GREEN\n   firewall protocol tcp\n",
        f"{SERVICE}\n {NAT}\n  inside-vrf GREEN\n   firewall protocol tcp\n    sequence-check\n   firewall protocol tcp\n    sequence-check\n",
        f"{SERVICE}\n {NAT}\n  inside-vrf GREEN\n   firewall protocol tcp\n    filter-policy\n",
        f"{SERVICE}\n {NAT}\n  inside-vrf GREEN\n   firewall protocol tcp\n    option timestamp\n",
    ],
)
def test_rejects_incomplete_wrong_scope_or_unsupported_firewall_config(native):
    with pytest.raises(ConfigError):
        parse("iosxr", native)


def test_rejects_firewall_mutations_and_wrong_platform_translation():
    native = (
        f"{SERVICE}\n {NAT}\n  inside-vrf GREEN\n   firewall protocol tcp\n    sequence-check 10\n"
    )
    model = parse("iosxr", native)
    changed = parse("iosxr", native.replace("10", "11"))
    with pytest.raises(ConfigError):
        merge(model, changed)
    model[ROOT]["nat44"]["cgn-service"][0]["vrf-map"][0]["tcp-sequence-check"][
        "difference-window"
    ] = 1073725441
    with pytest.raises(ConfigError):
        translate("iosxr", model)
    with pytest.raises(ConfigError):
        translate("iosxe", parse("iosxr", native))


def test_fragment_has_no_invented_mapping_and_warns_on_reduced_filtering():
    native = (
        f"{SERVICE}\n {NAT}\n  inside-vrf GREEN\n"
        "   filter-policy ignore-port\n   firewall protocol tcp\n    sequence-check 0\n"
    )
    model = parse("iosxr", native)
    assert {ref.code for ref in check_references(model)} == {"nat-inside-vrf"}
    assert not check_references(model, implicit_vrfs=("GREEN",))
    assert "map outside-vrf" not in translate("iosxr", model)
    report = check_device("iosxr", native)
    assert report.candidate.round_trip
    assert {
        "iosxr-cgn-firewall-vsm-and-session-review-required",
        "iosxr-cgn-firewall-return-port-not-checked",
        "iosxr-cgn-firewall-explicit-tcp-window",
        "iosxr-cgn-firewall-vrf-map-missing",
    } <= set(report.candidate.issues)


def test_mapped_vrf_preserves_service_app_and_bare_options():
    native = (
        f"{SERVICE}\n {NAT}\n  inside-vrf GREEN\n"
        "   map outside-vrf EXT outsideServiceApp ServiceApp2 address-pool 203.0.113.0/24\n"
        "   firewall protocol tcp\n    sequence-check\n   filter-policy\n"
    )
    model = parse("iosxr", native)
    assert parse("iosxr", translate("iosxr", model)) == model
    report = check_device("iosxr", native)
    assert {i for i in report.candidate.issues if i.startswith("iosxr-cgn-firewall")} == {
        "iosxr-cgn-firewall-vsm-and-session-review-required"
    }


@pytest.mark.parametrize(
    "invalid",
    [
        {},
        {"outside-vrf": "BLUE"},
        {"address-pool": "198.51.100.0/24"},
        {"outside-service-app": "ServiceApp2"},
        {"filter-policy": "any"},
        {"tcp-sequence-check": None},
        {"tcp-sequence-check": {"difference-window": -1}},
        {"tcp-sequence-check": {"difference-window": True}},
        {"tcp-sequence-check": {"difference-window": "10"}},
    ],
)
def test_cannot_supply_incomplete_mapping_or_malformed_policy(invalid):
    native = f"{SERVICE}\n {NAT}\n  inside-vrf GREEN\n   filter-policy\n"
    model = parse("iosxr", native)
    entry = {"inside-vrf": "GREEN", "filter-policy": "address-only", **invalid}
    if not invalid:
        del entry["filter-policy"]
    model[ROOT]["nat44"]["cgn-service"][0]["vrf-map"][0] = entry
    with pytest.raises(ConfigError):
        validate(model)
