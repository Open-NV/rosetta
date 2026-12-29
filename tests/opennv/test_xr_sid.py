"""IOS XR SR-MPLS IS-IS SID and mapping-server projection checks."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.xr_sid import Projection, render, scoped_commands, validate, validate_bindings


def project(native):
    projection = Projection("iosxr")
    statements = inspect("iosxr", native).statements
    remaining = [s for s in statements if not projection.consume(s)]
    return projection.data(), remaining


def test_fixture_enable_prefix_and_mapping_examples_are_typed():
    path = Path(__file__).parents[2] / "fixtures/research/iosxr.json"
    rows = json.loads(path.read_text())
    enable = next(r for r in rows if r["id"] == "iosxr-sr-mpls-isis-enable")
    mapping = next(r for r in rows if r["id"] == "iosxr-sr-mapping-server-prefix-sid")
    data, _ = project(enable["native"])
    assert data["enablement"] == [{"instance": "LAB-CORE", "family": "ipv4", "sr-prefer": False}]
    data, _ = project(
        "router isis LAB-CORE\n address-family ipv4 unicast\n  segment-routing mpls\n"
        " interface Loopback0\n  address-family ipv4 unicast\n   prefix-sid index 101\n"
    )
    assert data["xr-prefix-sid"][0]["value"] == 101
    data, _ = project(mapping["native"])
    assert data["mapping-server"] == [
        {"family": "ipv4", "prefix": "192.0.2.0/24", "first-sid": 16000, "range": 32}
    ]


def test_adjacency_fixture_without_required_p2p_is_rejected():
    rows = json.loads((Path(__file__).parents[2] / "fixtures/research/iosxr.json").read_text())
    native = next(r["native"] for r in rows if r["id"] == "iosxr-sr-mpls-isis-adjacency-sid")
    enabled = "router isis LAB-CORE\n address-family ipv4 unicast\n  segment-routing mpls\n!\n"
    with pytest.raises(ConfigError, match="point-to-point"):
        project(enabled + native)


def test_adj_sid_absolute_protected_and_mapping_advertisement_round_trip():
    native = (
        "router isis CORE\n address-family ipv4 unicast\n  segment-routing mpls sr-prefer\n"
        " interface TenGigE0/0/0/1\n  point-to-point\n"
        "  address-family ipv4 unicast\n   adjacency-sid absolute 17001 protected\n"
        " address-family ipv4 unicast\n  segment-routing prefix-sid-map advertise-local domain-wide\n"
        "  segment-routing prefix-sid-map receive disable\n"
        "segment-routing\n mapping-server\n  prefix-sid-map\n   address-family ipv6\n"
        "    2001:db8:42::/48 16300 range 16\n"
    )
    data, _ = project(native)
    assert data["adjacency-sid"][0]["protected"] is True
    assert data["mapping-advertisement"][0]["receive"] is False
    rendered = render("iosxr", data)
    again, _ = project(rendered)
    assert again == data


def test_prefix_sid_options_and_explicit_mapping_receive_disable():
    native = (
        "router isis EDGE\n address-family ipv6 unicast\n  segment-routing mpls\n"
        " interface Loopback42\n  address-family ipv6 unicast\n"
        "   prefix-sid algorithm 0 absolute 16142 n-flag-clear php-disable\n"
        " address-family ipv6 unicast\n  segment-routing prefix-sid-map receive disable\n"
    )
    data, _ = project(native)
    assert data["xr-prefix-sid"][0]["n-flag-clear"] is True
    assert data["mapping-advertisement"][0]["receive"] is False
    output = render("iosxr", data)
    assert output.endswith("segment-routing prefix-sid-map receive disable\n")
    again, _ = project(output)
    assert again == data


@pytest.mark.parametrize(
    "native",
    [
        "router isis C\n interface Loopback0\n  address-family ipv4 unicast\n   prefix-sid index 10\n",
        "router isis C\n address-family ipv4 unicast\n  segment-routing mpls\n interface Loopback0\n  address-family ipv4 unicast\n   prefix-sid absolute 15\n",
        "router isis C\n address-family ipv4 unicast\n  segment-routing mpls\n interface Loopback0\n  address-family ipv4 unicast\n   prefix-sid index 10 explicit-null php-disable\n",
        "router isis C\n address-family ipv4 unicast\n  segment-routing mpls\n interface TenGigE0/0/0/1\n  address-family ipv4 unicast\n   adjacency-sid index 2\n",
        "segment-routing\n mapping-server\n  prefix-sid-map\n   address-family ipv4\n    192.0.2.1/24 16000 range 8\n",
        "segment-routing\n mapping-server\n  prefix-sid-map\n   address-family ipv4\n    192.0.2.0/24 1048570 range 10\n",
        "router isis C\n address-family ipv4 unicast\n  segment-routing prefix-sid-map advertise-local domain-wide\n",
    ],
)
def test_dangling_or_invalid_sid_scopes_reject(native):
    with pytest.raises(ConfigError):
        project(native)


def test_empty_projection_returns_none():
    data, _ = project("router isis CORE\n address-family ipv4 unicast\n metric-style wide\n")
    assert data is None


@pytest.mark.parametrize("bad", [-1, None, True, 10**100])
def test_typed_sid_values_reject_malformed_or_unbounded_integers(bad):
    data, _ = project(
        "router isis C\n address-family ipv4 unicast\n  segment-routing mpls\n"
        " interface Loopback0\n  address-family ipv4 unicast\n   prefix-sid index 10\n"
    )
    data["xr-prefix-sid"][0]["value"] = bad
    with pytest.raises(ConfigError):
        validate(data)


@pytest.mark.parametrize("interface", ["TenGigE0/0/0/", "TenGigE0/0/0/1garbage", "Bundle-Ether"])
def test_bad_manual_adjacency_interface_name_is_rejected(interface):
    native = (
        "router isis C\n address-family ipv4 unicast\n  segment-routing mpls\n"
        f" interface {interface}\n  point-to-point\n  address-family ipv4 unicast\n"
        "   adjacency-sid index 7\n"
    )
    with pytest.raises(ConfigError):
        project(native)


def test_scoped_and_standalone_renderers_share_interface_sid_leaf_syntax():
    native = (
        "router isis C\n address-family ipv4 unicast\n  segment-routing mpls\n"
        " interface Loopback4\n  address-family ipv4 unicast\n"
        "   prefix-sid algorithm 2 index 42 n-flag-clear\n"
    )
    data, _ = project(native)
    segment = {
        "isis": data["enablement"],
        "sid": {
            "xr-prefix-sid": data["xr-prefix-sid"],
            "adjacency-sid": [],
            "mapping-server": [],
            "mapping-advertisement": [],
        },
    }
    scoped = scoped_commands(segment)
    assert scoped[("C", "Loopback4", "ipv4-unicast")] == [
        "prefix-sid algorithm 2 index 42 n-flag-clear"
    ]
    standalone = render("iosxr", data)
    assert "   prefix-sid algorithm 2 index 42 n-flag-clear\n" in standalone


def test_srgb_validation_detects_resolved_mapping_and_prefix_overlap():
    data, _ = project(
        "router isis C\n address-family ipv4 unicast\n  segment-routing mpls\n"
        " interface Loopback0\n  address-family ipv4 unicast\n   prefix-sid index 12\n"
        "segment-routing\n mapping-server\n  prefix-sid-map\n   address-family ipv4\n"
        "    192.0.2.0/24 10 range 8\n"
    )
    segment = {
        "sid": {
            key: data[key]
            for key in ("xr-prefix-sid", "adjacency-sid", "mapping-server", "mapping-advertisement")
        },
        "srgb": [{"first": 16000, "last": 16100}],
    }
    processes = [
        {
            "id": "C",
            "profile": "iosxr",
            "interface": [
                {"name": "Loopback0", "enabled": True, "address-family": ["ipv4-unicast"]}
            ],
        }
    ]
    with pytest.raises(ConfigError, match="Mapping range conflicts"):
        validate_bindings(segment, processes)


def test_scope_ambiguity_in_duplicate_interface_family_is_rejected():
    segment = {
        "sid": {
            "xr-prefix-sid": [],
            "adjacency-sid": [],
            "mapping-server": [],
            "mapping-advertisement": [],
        },
        "srgb": [],
    }
    processes = [
        {
            "id": "C",
            "profile": "iosxr",
            "interface": [
                {"name": "TenGigE0/0/0/1", "address-family": ["ipv4-unicast"]},
                {"name": "TenGigE0/0/0/1", "address-family": ["ipv4-unicast"]},
            ],
        }
    ]
    with pytest.raises(ConfigError, match="Ambiguous duplicate"):
        validate_bindings(segment, processes)


@pytest.mark.parametrize(
    "attributes",
    [
        {},
        {"enabled": False},
        {"enabled": 1},
        {"enabled": "false"},
        {"enabled": True, "address-family": [{}]},
    ],
)
def test_sid_attachment_requires_an_explicit_boolean_enabled_interface(attributes):
    data, _ = project(
        "router isis C\n address-family ipv4 unicast\n  segment-routing mpls\n"
        " interface Loopback0\n  address-family ipv4 unicast\n   prefix-sid index 12\n"
    )
    segment = {
        "sid": {
            key: data[key]
            for key in ("xr-prefix-sid", "adjacency-sid", "mapping-server", "mapping-advertisement")
        }
    }
    link = {"name": "Loopback0", "address-family": ["ipv4-unicast"], **attributes}
    processes = [{"id": "C", "profile": "iosxr", "interface": [link]}]
    with pytest.raises(ConfigError, match="IS-IS interface"):
        validate_bindings(segment, processes)
    link.update(enabled=True, **{"address-family": ["ipv4-unicast"]})
    validate_bindings(segment, processes)
