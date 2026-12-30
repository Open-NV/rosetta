"""Round-trip tests for VyOS static routes with an outgoing interface."""

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.parsers import parse
from opennv_rosetta.render import translate
from opennv_rosetta.vyos_interface_route import Projection, lines, validate
from opennv_rosetta.vyos_paths import require_valid

ROOT = "opennv-rosetta:device"


def project(text):
    projection = Projection()
    for statement in inspect("vyos", text).statements:
        # The native parser and parent integration dispatch the four route
        # path components to this deliberately narrow projection.
        fields = statement.fields
        if fields[:3] == ("set", "protocols", "static"):
            route = fields[3]
            if route in {"route", "route6"} and len(fields) >= 7 and fields[5] == "interface":
                assert projection.consume(None, route, fields[4], fields[6], fields[7:])
    return projection.rows


def test_projection_canonical_roundtrip_for_global_v4_v6_and_vrf_routes():
    rows = [
        {"table": "default", "prefix": "192.0.2.0/24", "interface": "eth0.10", "disabled": True},
        {
            "table": "BLUE",
            "prefix": "2001:db8:1::/48",
            "interface": "wg0",
            "distance": 17,
            "next-hop-vrf": "default",
        },
    ]
    rendered = lines(rows)
    assert rendered == [
        "set protocols static route 192.0.2.0/24 interface eth0.10 disable",
        "set vrf name BLUE protocols static route6 2001:db8:1::/48 interface wg0 distance 17",
        "set vrf name BLUE protocols static route6 2001:db8:1::/48 interface wg0 vrf default",
    ]
    validate(rows)
    assert project("\n".join(rendered[:1])) == [rows[0]]
    require_valid("\n".join(rendered))


def test_public_parse_translate_roundtrip_keeps_interface_routes_separate():
    source = (
        "set protocols static route 0.0.0.0/0 interface eth0 distance 10\n"
        "set vrf name BLUE protocols static route6 ::/0 interface br0 disable\n"
    )
    candidate = parse("vyos", source)
    device = candidate[ROOT]
    assert device["routing"]["vyos-interface-route"] == [
        {"table": "default", "prefix": "0.0.0.0/0", "interface": "eth0", "distance": 10},
        {"table": "BLUE", "prefix": "::/0", "interface": "br0", "disabled": True},
    ]
    require_valid(source)
    assert parse("vyos", translate("vyos", candidate)) == candidate


@pytest.mark.parametrize(
    "source",
    [
        "set protocols static route 192.0.2.1/24 interface eth0",
        "set protocols static route6 192.0.2.0/24 interface eth0",
        "set protocols static route 192.0.2.0/24 interface serial0",
        "set protocols static route 192.0.2.0/24 interface eth0 distance 0",
        "set protocols static route 192.0.2.0/24 interface eth0 distance 01",
        "set protocols static route 192.0.2.0/24 interface eth0 distance 256",
        "set protocols static route 192.0.2.0/24 interface eth0 disable disable",
        "set vrf name default protocols static route 192.0.2.0/24 interface eth0",
    ],
)
def test_bad_or_out_of_scope_route_forms_are_rejected_by_public_parser(source):
    with pytest.raises(ConfigError):
        parse("vyos", source)


def test_cross_profile_translation_is_rejected():
    candidate = parse("vyos", "set protocols static route 192.0.2.0/24 interface eth0")
    with pytest.raises(ConfigError):
        translate("eos", candidate)


@pytest.mark.parametrize(
    "row",
    [
        {"table": "default", "prefix": "192.0.2.1/24", "interface": "eth0"},
        {"table": "default", "prefix": "192.0.2.0/24", "interface": "serial0"},
        {"table": "default", "prefix": "192.0.2.0/24", "interface": "eth0", "distance": True},
        {"table": "default", "prefix": "192.0.2.0/24", "interface": "eth0", "disabled": False},
    ],
)
def test_model_validation_rejects_noncanonical_values(row):
    with pytest.raises(ConfigError):
        validate([row])


def test_next_hop_interface_route_is_not_misclassified_as_interface_only():
    candidate = parse(
        "vyos",
        "set protocols static route 192.0.2.0/24 next-hop 192.0.2.1 interface eth0",
    )
    assert "vyos-interface-route" not in candidate[ROOT]["routing"]
