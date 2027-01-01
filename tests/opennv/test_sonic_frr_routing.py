"""YANG-backed JSON coverage for standalone SONiC FRR routing profiles."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta import sonic_frr_routing as routing

ROOT = "opennv-sonic-frr-routing:routing-config"
LAB = Path(__file__).resolve().parents[2] / "lab/sonic/split"


@pytest.mark.parametrize(
    "path", sorted((LAB / "interior").glob("*.cfg")) + [LAB / "pbr/policy.cfg"]
)
def test_lab_profiles_round_trip(path):
    native = path.read_text()
    data = routing.parse(native)
    assert routing.validate(data) is None
    assert routing.parse(routing.render(data)) == data


def test_isis_flags_and_pbr_policy_are_preserved():
    data = routing.parse((LAB / "interior/isis-blue.cfg").read_text())
    root = data[ROOT]
    assert "segment-routing" not in root["isis-router"]
    assert "prefix-sid" not in root["isis-router"]
    assert root["isis-interface"][0]["ipv4"] is True
    pbr = routing.parse((LAB / "pbr/policy.cfg").read_text())[ROOT]
    assert pbr["nexthop-group"][0]["nexthop"] == [
        {"address": "203.0.113.6", "interface": "Ethernet8"}
    ]
    assert pbr["pbr-map"][0]["target"] == "LAB-B"
    assert pbr["pbr-attachment"] == [{"interface": "Ethernet0", "policy": "LAB-IN"}]


def test_all_captured_positive_split_cases_round_trip():
    cases = json.loads((LAB / "cases.json").read_text())
    for case in cases:
        if case["expect_syntax"]:
            data = routing.parse(case["native"])
            assert routing.parse(routing.render(data)) == data


def test_segment_routing_global_local_blocks_and_prefix_sids_round_trip():
    native = (
        "interface Ethernet0\n ip router isis LAB\n!\n"
        "router isis LAB\n net 49.0001.0000.0000.0001.00\n segment-routing on\n"
        " segment-routing global-block 16000 23999 local-block 15000 15999\n"
        " segment-routing node-msd 8\n"
        " segment-routing prefix 192.0.2.0/24 index 10 no-php-flag\n!\n"
    )
    data = routing.parse(native)
    router = data[ROOT]["isis-router"]
    assert router["prefix-sid"] == [
        {"prefix": "192.0.2.0/24", "kind": "index", "value": 10, "flag": "no-php-flag"}
    ]
    assert routing.parse(routing.render(data)) == data


@pytest.mark.parametrize(
    "kind", ["unknown", "wrong-type", "bad-router-id", "missing-policy", "unknown-leaf"]
)
def test_mutated_or_unrecognized_json_fails_closed(kind):
    if kind == "bad-router-id":
        data = routing.parse((LAB / "interior/ospf6-red.cfg").read_text())
        data[ROOT]["ospf6-router"]["router-id"] = "192.0.2.999"
    else:
        data = routing.parse((LAB / "pbr/policy.cfg").read_text())
        if kind == "unknown":
            data[ROOT]["unexpected"] = True
        elif kind == "wrong-type":
            data[ROOT]["nexthop-group"][0]["nexthop"][0]["address"] = True
        elif kind == "missing-policy":
            data[ROOT]["pbr-map"][0]["target"] = "MISSING"
        else:
            data[ROOT]["pbr-map"][0]["unknown"] = "lost"
    with pytest.raises(ConfigError):
        routing.validate(deepcopy(data))


@pytest.mark.parametrize(
    "native",
    [
        "interface Ethernet0\n ipv6 ospf6 area 0.0.0.0\n!\n",
        "router isis LAB\n net 49.0001.0000.0000.0001.00\n segment-routing on\n segment-routing global-block 16000 23999 local-block 15000 15999\n!\n",
        "pbr-map LAB seq 10\n match src-ip 198.51.100.0/24\n set nexthop 192.0.2.1 Ethernet0\n!\n",
    ],
)
def test_malformed_and_unbound_native_config_is_rejected(native):
    with pytest.raises(ConfigError):
        routing.parse(native)
