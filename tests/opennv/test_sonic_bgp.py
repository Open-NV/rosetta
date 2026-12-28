"""Reproduce scoped BGP readbacks, preserve intent and catch unsafe edits."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate

BASE = Path(__file__).resolve().parents[2]
PLAN = json.loads((BASE / "lab/sonic/campaign-routing-18.json").read_text())
CASES = {
    r["id"]: r["native"] for r in json.loads((BASE / "fixtures/research/sonic.json").read_text())
}
CAPTURES = BASE / "fixtures/captures/sonic/campaigns" / PLAN["campaign_id"]


def example(name):
    return json.loads(CASES["sonic-bgp-" + name])


def candidate(db):
    return parse("sonic", json.dumps(db))


def missing(db):
    return {i.code for i in check_device("sonic", json.dumps(db)).candidate.unresolved}


@pytest.mark.parametrize("key", PLAN["source_fixture_ids"])
def test_typed_model_and_comparison_match_each_exported_readback(key):
    report = json.loads((CAPTURES / (key + ".json")).read_text())
    observed = report["sanitized_readback_config"]
    native = CASES[key]
    intent = parse("sonic", native)
    assert "sonic-bgp" in intent[ROOT]
    assert intent == candidate(observed)
    assert json.loads(translate("sonic", intent)) == json.loads(native) == observed
    assert intent == candidate(dict(reversed(list(observed.items()))))
    check = check_device("sonic", native, readback=json.dumps(observed))
    assert check.candidate.round_trip
    expected = {
        "sonic-bgp-vrf-import-map": {"sonic-bgp-import-route-map"},
        "sonic-bgp-family-apply-map": {"sonic-bgp-route-map-in", "sonic-bgp-route-map-out"},
        "sonic-bgp-family-default-map": {"sonic-bgp-default-route-map"},
        "sonic-bgp-network-policy": {"sonic-bgp-route-map"},
        "sonic-bgp-family-prefix-in": {"sonic-bgp-prefix-list-in"},
    }
    assert {r.code for r in check.candidate.unresolved} == expected.get(key, set())
    assert check.comparison == "equivalent-model"
    assert "sonic-bgp-daemon-and-routing-state-unverified" in check.candidate.issues
    assert not check.passed_offline_checks


def test_group_dependency_checks_without_flattening_inheritance():
    db = example("group-member")
    row = candidate(db)[ROOT]["sonic-bgp"]["scoped-session"][0]
    assert "remote-as" not in row and "hold-time" not in row
    assert row["group-name"] == "EDGE"
    group = db["BGP_PEER_GROUP"].pop("default|EDGE")
    db["BGP_PEER_GROUP"]["VrfBLUE|EDGE"] = group
    assert {"sonic-bgp-peer-group", "sonic-bgp-vrf", "sonic-bgp-instance"} <= missing(db)
    db["BGP_PEER_GROUP"] = {"default|EDGE": {"admin_status": "up"}}
    assert "sonic-bgp-peer-as" in missing(db)


def test_session_keyed_by_vrf_includes_both_generic_and_native_instances():
    db = example("dual-vrf-peer")
    model = candidate(db)
    scope = model[ROOT]["sonic-bgp"]
    assert scope["scoped-session"][0]["remote-as"] == 64515
    assert model[ROOT]["routing"]["bgp"]["neighbor"][0]["config"]["remote-as"] == 64513
    for field in ["scoped-session", "session-family"]:
        scope[field][0]["vrf"] = "default"
    with pytest.raises(ConfigError):
        translate("sonic", model)


def test_native_scalar_policy_serialization_and_list_are_distinct():
    db = example("family-outbound")
    field = next(iter(db["BGP_NEIGHBOR_AF"].values()))
    scalar = candidate(db)
    assert json.loads(translate("sonic", scalar)) == db
    assert missing(db) == {"sonic-bgp-route-map-out"}
    assert (
        "sonic-bgp-scalar-policy-schema-review-required"
        in check_device("sonic", json.dumps(db)).candidate.issues
    )
    field["route_map_out"] = [field["route_map_out"]]
    assert scalar != candidate(db)
    assert json.loads(translate("sonic", candidate(db))) == db


def test_unresolved_map_prefix_set_and_instance_are_not_inferred():
    db = example("family-apply-map-sets")
    db["ROUTE_MAP"].pop("LAB-OUT|20")
    assert missing(db) == {"sonic-bgp-route-map-out"}
    db = example("family-prefix-in")
    db["PREFIX_LIST"] = {
        "LAB-V6|203.0.113.0/24": {"seq": "10", "family": "IPv4", "action": "permit"}
    }
    assert missing(db) == {"sonic-bgp-prefix-list-in"}
    db = example("network-policy")
    del db["ROUTE_MAP"], db["BGP_GLOBALS"]
    assert missing(db) == {"sonic-bgp-route-map", "sonic-bgp-instance"}


def test_real_policy_direction_drift_and_explicit_false():
    db = example("family-apply-map")
    af = next(iter(db["BGP_NEIGHBOR_AF"].values()))
    af["route_map_in"], af["route_map_out"] = af["route_map_out"], af["route_map_in"]
    assert (
        check_device(
            "sonic", CASES["sonic-bgp-family-apply-map"], readback=json.dumps(db)
        ).comparison
        == "different"
    )
    db = example("family-multipath")
    del db["BGP_GLOBALS_AF"]["default|ipv6_unicast"]["ibgp_equal_cluster_length"]
    assert (
        check_device(
            "sonic", CASES["sonic-bgp-family-multipath"], readback=json.dumps(db)
        ).comparison
        == "different"
    )


@pytest.mark.parametrize(
    "attrs",
    [
        {"route_map_in": []},
        {"route_map_in": ["A", "B"]},
        {"route_map_in": [False]},
        {"route_map_in": "A|B"},
        {"route_map_out": [["nested"]]},
        {"weight": "65536"},
        {"weight": "01"},
        {"weight": True},
        {"rrclient": "true"},
        {"admin_status": False},
        {"max_prefix_warning_threshold": "90"},
        {"max_prefix_limit": "0"},
        {
            "max_prefix_limit": "1",
            "max_prefix_warning_only": "true",
            "max_prefix_restart_interval": "300",
        },
        {"nexthop_self_force": "true"},
        {"default_rmap": "UNBOUND"},
        {"no_such_field": "true"},
    ],
)
def test_bad_neighbor_afs_fail_closed(attrs):
    db = example("family-apply-map")
    next(iter(db["BGP_NEIGHBOR_AF"].values())).update(attrs)
    with pytest.raises(ConfigError):
        candidate(db)


@pytest.mark.parametrize(
    "attrs",
    [
        {"local_addr": "2001:db8::9"},
        {"asn": "64515"},
        {"local_asn": "4294967296"},
        {"ttl_security_hops": "2"},
        {"ebgp_multihop_ttl": "256"},
        {"holdtime": "2"},
        {"holdtime": "15", "keepalive": "15"},
        {"bfd_check_ctrl_plane_failure": "true"},
        {"password": "UNSUPPORTED"},
        {"asn": 64513},
        {"admin_status": "UP"},
    ],
)
def test_group_and_member_conflicts_or_unsupported_attributes_reject(attrs):
    db = example("group-multihop")
    next(iter(db["BGP_NEIGHBOR"].values())).update(attrs)
    with pytest.raises(ConfigError):
        candidate(db)


@pytest.mark.parametrize(
    "key",
    [
        "default|ipv6_unicast|198.51.100.0/24",
        "default|ipv4_unicast|198.51.100.1/24",
        "default|ipv4_unicast|198.51.100.0/33",
        "default|ipv4_multicast|198.51.100.0/24",
        "default|ipv4_unicast",
        "default|ipv4_unicast|198.51.100.0/24|extra",
    ],
)
def test_prefix_matches_scope_and_address_family(key):
    db = example("network-policy")
    db["BGP_GLOBALS_AF_NETWORK"] = {key: {"backdoor": "false"}}
    with pytest.raises(ConfigError):
        candidate(db)


@pytest.mark.parametrize(
    "name,table", [("family-apply-map", "BGP_NEIGHBOR"), ("group-families", "BGP_PEER_GROUP")]
)
def test_orphan_family_is_an_error(name, table):
    db = example(name)
    del db[table]
    with pytest.raises(ConfigError):
        candidate(db)


def test_unknown_typed_fields_duplicate_rows_and_cross_platform_reject():
    model = candidate(example("group-member"))
    with pytest.raises(ConfigError):
        translate("iosxe", model)
    groups = model[ROOT]["sonic-bgp"]["session-group"]
    groups.append(groups[0].copy())
    with pytest.raises(ConfigError):
        validate(model)
    groups.pop()
    groups[0]["unknown"] = 1
    with pytest.raises(ConfigError):
        translate("sonic", model)
