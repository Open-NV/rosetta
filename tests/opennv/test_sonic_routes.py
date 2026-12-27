"""SONiC row cardinality, VRF identity and the boundary between route and path fields."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, merge, parse, translate, validate

PREFIX = "198.51.100.0/24"
NH = "192.0.2.17"
TWO = "192.0.2.9,192.0.2.17"
PORTS = "Ethernet8,Ethernet16"
FIXTURES = json.loads((Path(__file__).parents[2] / "fixtures/research/sonic.json").read_text())


def candidate(fields, key=PREFIX):
    return parse("sonic", json.dumps({"STATIC_ROUTE": {key: fields}}))


@pytest.mark.parametrize(
    "case",
    [
        pytest.param(c, id=c["id"])
        for c in FIXTURES
        if c["id"].startswith("sonic-static-") and "STATIC_ROUTE" in c["native"]
    ],
)
def test_source_fragments_are_semantically_and_positionally_exact(case):
    model = parse("sonic", case["native"])
    assert json.loads(translate("sonic", model)) == json.loads(case["native"])


def test_path_identity_survives_reordering_and_merge():
    data = candidate(
        {
            "nexthop": TWO,
            "ifname": PORTS,
            "distance": "20,90",
            "nexthop-vrf": "VrfRED,VrfBLUE",
            "tag": "0,4321",
            "bfd": "true",
            "advertise": "false",
        }
    )
    rows = data[ROOT]["routing"]["static-route"]
    assert rows[1] == {
        "prefix": PREFIX,
        "next-hop": NH,
        "outgoing-interface": "Ethernet16",
        "sonic-options": {
            "distance": 90,
            "next-hop-vrf": "VrfBLUE",
            "tag": 4321,
            "bfd": True,
            "advertise": False,
        },
    }
    rows.reverse()
    edit = candidate({"nexthop": NH, "tag": "65534"})
    merged = merge(edit, data)
    expected = {
        "nexthop": "192.0.2.17,192.0.2.9",
        "ifname": "Ethernet16,Ethernet8",
        "distance": "90,20",
        "tag": "65534,0",
        "nexthop-vrf": "VrfBLUE,VrfRED",
        "bfd": "true",
        "advertise": "false",
    }
    assert json.loads(translate("sonic", merged))["STATIC_ROUTE"][PREFIX] == expected
    assert rows[0]["sonic-options"]["tag"] == 4321
    with pytest.raises(ConfigError):
        merge(candidate({"nexthop": NH, "advertise": "true"}), data)


@pytest.mark.parametrize(
    "field,value",
    [
        ("distance", "01"),
        ("distance", "256"),
        ("tag", "-1"),
        ("tag", "4294967296"),
        ("ifname", "Null0"),
        ("ifname", "Ethernet1.4095"),
        ("ifname", "Vlan1"),
        ("nexthop-vrf", "LAB"),
        ("bfd", True),
        ("bfd", "true"),
        ("advertise", "yes"),
        ("blackhole", "true"),
        ("blackhole", False),
        ("advertise", "true,true"),
        ("nexthop", "0.0.0.0"),
        ("nexthop", "2001:db8::1"),
        ("nexthop", NH + "," + NH),
        ("nexthop", NH + ","),
        ("nexthop", []),
        ("metric", "2"),
        ("tag", None),
    ],
)
def test_unsupported_values_fail_without_coercion(field, value):
    with pytest.raises(ConfigError):
        candidate({"nexthop": NH, field: value})


@pytest.mark.parametrize("field", ["ifname", "nexthop-vrf", "tag", "distance", "blackhole"])
def test_per_hop_columns_must_be_aligned(field):
    value = {
        "ifname": "Ethernet8",
        "nexthop-vrf": "VrfLAB",
        "tag": "10",
        "distance": "1",
        "blackhole": "false",
    }[field]
    for bad in (value, value + ",", "," + value, ",".join([value] * 3)):
        with pytest.raises(ConfigError):
            candidate({"nexthop": TWO, field: bad})


def test_explicit_default_and_bare_cannot_overlap():
    key = "default|" + PREFIX
    with pytest.raises(ConfigError):
        parse(
            "sonic",
            json.dumps({"STATIC_ROUTE": {key: {"nexthop": NH}, PREFIX: {"nexthop": "192.0.2.2"}}}),
        )
    with pytest.raises(ConfigError):
        candidate({"nexthop": NH, "bfd": "false"}, key)
    with pytest.raises(ConfigError):
        candidate({"nexthop": NH}, "|" + PREFIX)


@pytest.mark.parametrize("key", ["mgmt|" + PREFIX, "default|" + PREFIX, "VrfRED|" + PREFIX])
def test_vrf_name_and_keys(key):
    data = candidate({"nexthop": NH, "distance": "255"}, key)
    row = data[ROOT]["routing"]["vrf-static-route"][0]
    assert row["vrf"] == key.split("|")[0]
    assert row["sonic-options"]["distance"] == 255
    assert key in json.loads(translate("sonic", data))["STATIC_ROUTE"]


def test_no_dropped_fields_on_unsupported_target_or_invalid_candidate():
    data = candidate({"nexthop": TWO, "ifname": PORTS, "bfd": "true"})
    with pytest.raises(ConfigError):
        translate("iosxe", data)
    rows = data[ROOT]["routing"]["static-route"]
    rows[1]["sonic-options"]["bfd"] = False
    with pytest.raises(ConfigError):
        validate(data)
    rows[1]["sonic-options"]["bfd"] = True
    del rows[1]["outgoing-interface"]
    with pytest.raises(ConfigError):
        validate(data)


def test_bfd_and_discard_do_not_mix():
    for attrs in ({"bfd": "true"}, {"ifname": "Ethernet0"}, {"nexthop-vrf": "VrfDROP"}):
        with pytest.raises(ConfigError):
            candidate({"nexthop": "0.0.0.0", "blackhole": "true", **attrs})
    model = candidate({"nexthop": "::", "blackhole": "true"}, "2001:db8::/32")
    assert parse("sonic", translate("sonic", model)) == model
