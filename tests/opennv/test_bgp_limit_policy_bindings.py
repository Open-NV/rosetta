"""Keep inbound prefix caps bound to the intended peer and export policy."""

import copy
import json
import re
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, check_device, parse, translate
from opennv_rosetta.references import check_references

BASE = Path(__file__).resolve().parents[2] / "fixtures/devices/prefix-limits"
PROFILES = (
    "ios",
    "iosxe",
    "iosxe_sdwan",
    "iosxr",
    "nxos",
    "eos",
    "sonic",
    "vyos",
)
PEER = "192.0.2.2"
EXPORT = "LAB-EXPORT"
REFERENCE_ISSUES = {
    "ios": "bgp-neighbor-route-map",
    "iosxe": "bgp-route-map",
    "iosxe_sdwan": "bgp-route-map",
    "iosxr": "bgp-route-policy",
    "nxos": "bgp-route-map",
    "eos": "bgp-neighbor-route-map",
    "sonic": "sonic-bgp-route-map-out",
    "vyos": "vyos-bgp-route-map",
}


def native(profile):
    extension = {"sonic": "json", "vyos": "set"}.get(profile, "cfg")
    return (BASE / f"{profile}.{extension}").read_text()


def peer_config(model, profile):
    bgp = model[ROOT]["routing"]["bgp"]
    if profile == "iosxe":
        peer = next(
            row
            for af in bgp["afi-safi"]
            if af["name"] == "ipv4-unicast"
            for row in af["peer"]
            if row["address"] == PEER
        )
        return peer["config"], peer["config"]["peer-controls"]
    if profile == "iosxe_sdwan":
        vrf = next(row for row in bgp["vrf-afi-safi"] if row["vrf"] == "10")
        peer = next(row for row in vrf["neighbor"] if row["address"] == PEER)
        return peer["config"], peer["config"]["peer-controls"]
    peer = next(row for row in bgp["neighbor"] if row["address"] == PEER)
    if profile in {"ios", "eos"}:
        config = peer["config"]
        return config, config["peer-controls"]
    af = next(row for row in peer["neighbor-afi-safi"] if row["name"] == "ipv4-unicast")
    assert af["profile"] == profile
    config = af["config"]
    return config, config["peer-controls"]


def limit_record(model, profile):
    if profile == "sonic":
        session = next(
            row
            for row in model[ROOT]["sonic-bgp"]["session-family"]
            if row["address"] == PEER and row["family"] == "ipv4-unicast"
        )
        return session, session
    config, control = peer_config(model, profile)
    return config, control


def change_cap(profile, text, value):
    if profile == "sonic":
        db = json.loads(text)
        db["BGP_NEIGHBOR_AF"]["default|192.0.2.2|ipv4_unicast"]["max_prefix_limit"] = str(value)
        return json.dumps(db)
    if profile == "vyos":
        return re.sub(r"(maximum-prefix )\d+", rf"\g<1>{value}", text, count=1)
    command = "maximum-routes" if profile == "eos" else "maximum-prefix"
    return re.sub(rf"({command} )\d+", rf"\g<1>{value}", text, count=1)


def break_export(profile, text):
    if profile == "sonic":
        db = json.loads(text)
        db["BGP_NEIGHBOR_AF"]["default|192.0.2.2|ipv4_unicast"]["route_map_out"] = ["MISSING"]
        return json.dumps(db)
    if profile == "vyos":
        return text.replace("route-map export LAB-EXPORT", "route-map export MISSING")
    return text.replace("LAB-EXPORT out", "MISSING out")


def expected_policy(profile):
    return "route-policy-out" if profile == "iosxr" else "route-map-out"


@pytest.mark.parametrize("profile", PROFILES)
def test_fixture_round_trip_binds_typed_limit_and_export(profile):
    text = native(profile)
    model = parse(profile, text)
    assert not check_references(model)
    assert model[ROOT]["routing"]["bgp"]["config"]["local-as"] == 64512
    rendered = translate(profile, model)
    assert parse(profile, rendered) == model

    if profile == "sonic":
        record, limit = limit_record(model, profile)
        session = next(
            row for row in model[ROOT]["sonic-bgp"]["scoped-session"] if row["address"] == PEER
        )
        assert (session["vrf"], session["address"], session["remote-as"]) == (
            "default",
            PEER,
            64513,
        )
        assert (record["vrf"], record["address"], record["family"]) == (
            "default",
            PEER,
            "ipv4-unicast",
        )
        assert record[expected_policy(profile)] == EXPORT
        assert limit == {
            "address": PEER,
            "admin-status": "up",
            "family": "ipv4-unicast",
            "maximum-prefix": 200,
            "restart-seconds": 300,
            "route-map-out": EXPORT,
            "threshold-percent": 90,
            "vrf": "default",
            "warning-only": False,
        }
        return

    config, limit = limit_record(model, profile)
    bgp = model[ROOT]["routing"]["bgp"]
    if profile == "iosxe_sdwan":
        vrf = next(row for row in bgp["vrf-afi-safi"] if row["vrf"] == "10")
        neighbor = next(row for row in vrf["neighbor"] if row["address"] == PEER)
    else:
        neighbor = next(row for row in bgp["neighbor"] if row["address"] == PEER)
    assert neighbor["config"]["remote-as"] == 64513
    if profile in {"ios", "eos"}:
        expected = {"profile": profile, "maximum-prefix": 200}
        if profile == "ios":
            expected.update(
                {"threshold-percent": 90, "restart-minutes": 5, "route-map-out": EXPORT}
            )
        else:
            expected.update(
                {"threshold-percent": 90, "warning-only": True, "route-map-out": EXPORT}
            )
        assert limit == expected
        assert config["peer-controls"]["route-map-out"] == EXPORT
    elif profile == "iosxe_sdwan":
        assert limit == {
            "profile": profile,
            "maximum-prefix": 200,
            "threshold-percent": 90,
            "restart-minutes": 5,
        }
        assert vrf["name"] == "ipv4-unicast"
        assert config["route-map-out"] == EXPORT
    elif profile == "iosxe":
        assert limit == {
            "profile": profile,
            "maximum-prefix": 200,
            "threshold-percent": 90,
            "discard-excess": True,
        }
        assert config["activate"] is True and config["route-map-out"] == EXPORT
    elif profile == "vyos":
        assert limit == {"profile": "vyos", "maximum-prefix": 200, "maximum-prefix-out": 40}
        assert config["activate"] is True
        attachment = model[ROOT]["vyos-bgp-policy"]["neighbor"]
        policy = next(row for row in attachment if row["address"] == PEER)["vyos-af-policy"]
        assert policy == [
            {
                "direction": "export",
                "family": "ipv4-unicast",
                "kind": "route-map",
                "name": EXPORT,
            }
        ]
    else:
        action = {
            "profile": profile,
            "maximum-prefix": 200,
            "threshold-percent": 90,
            "discard-excess": True,
        }
        assert limit == action
        assert config[expected_policy(profile)] == EXPORT
        assert config["activate"] is True
    assert not check_references(model)


@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize("cap", [1, 199, 200, 201, 5000])
def test_inbound_cap_edits_are_typed_and_single_field_drift(profile, cap):
    text = change_cap(profile, native(profile), cap)
    model = parse(profile, text)
    _, record = limit_record(model, profile)
    assert record["maximum-prefix"] == cap
    assert not check_references(model)

    readback = change_cap(profile, text, cap + 1)
    report = check_device(profile, text, readback=readback)
    assert report.comparison == "different"
    candidate_model = parse(profile, text)
    readback_model = parse(profile, readback)
    expected = copy.deepcopy(candidate_model)
    _, expected_record = limit_record(expected, profile)
    expected_record["maximum-prefix"] = cap + 1
    assert readback_model == expected
    assert not check_references(readback_model)


@pytest.mark.parametrize("profile", PROFILES)
def test_broken_outbound_policy_attachment_is_reported(profile):
    text = native(profile)
    broken = break_export(profile, text)
    issues = check_references(parse(profile, broken))
    assert [issue.code for issue in issues] == [REFERENCE_ISSUES[profile]]
    assert check_device(profile, text, readback=broken).comparison == "different"


@pytest.mark.parametrize("profile", PROFILES)
def test_peer_budget_swaps_survive_syntax_and_reference_checks_but_change_intent(profile):
    from tools.metric_neighbors import verify_limits

    row = verify_limits(profile, count=8)
    assert row["neighbors"] == row["policies"] == row["limits"] == 8
    assert row["detected"] == 3
    assert set(row["sha256"]) == {"base", "cap", "swap-caps", "swap"}
    assert len(set(row["sha256"].values())) == 4
