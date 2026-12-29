"""Compare native MED edits on the eight separate BGP export examples."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate
from opennv_rosetta.references import check_references

BASE = Path(__file__).resolve().parents[2] / "fixtures"
ISSUE = "route-map-metric-and-attachment-review-required"
CHECKS = {
    "ios": ("bgp-neighbor-route-map", ISSUE),
    "iosxe": ("bgp-route-map", ISSUE),
    "iosxe_sdwan": ("bgp-route-map", "sdwan-route-map-manager-delivery-review-required"),
    "iosxr": ("bgp-route-policy", "iosxr-bgp-med-and-attachment-review-required"),
    "nxos": ("bgp-route-map", ISSUE),
    "eos": ("bgp-neighbor-route-map", ISSUE),
    "vyos": ("vyos-bgp-route-map", ISSUE),
    "sonic": (
        "sonic-bgp-route-map-out",
        "sonic-route-map-attachment-and-advertisement-review-required",
    ),
}


def fixture(profile):
    ext = {"sonic": "json", "vyos": "set"}.get(profile, "cfg")
    return (BASE / "devices/route-metrics" / f"{profile}.{ext}").read_text()


def variant(profile, metric):
    native = fixture(profile)
    if profile == "sonic":
        return native.replace('"set_med": "75"', f'"set_med": "{metric}"')
    if profile == "iosxr":
        return native.replace("set med 75", f"set med {metric}")
    return native.replace("set metric 75", f"set metric {metric}")


def target(profile, native):
    if profile == "sonic":
        db = json.loads(native)
        db["BGP_NEIGHBOR_AF"]["default|192.0.2.2|ipv4_unicast"]["route_map_out"] = ["MISSING"]
        return json.dumps(db)
    if profile == "vyos":
        return native.replace("export LAB-EXPORT", "export MISSING")
    return native.replace("LAB-EXPORT out", "MISSING out")


@pytest.mark.parametrize("profile", CHECKS)
@pytest.mark.parametrize("metric", (1, 75, 65535, 65536, 1000000))
def test_metric_change_is_attached_and_drift_is_visible(profile, metric):
    missing, review = CHECKS[profile]
    text = variant(profile, metric)
    data = parse(profile, text)
    assert not check_references(data)
    assert parse(profile, translate(profile, data)) == data
    if profile == "sonic":
        rule = data[ROOT]["sonic-redistribution"]["route-map-statement"][0]
        assert rule["sonic-actions"] == {"profile": "sonic", "med": metric}
    elif profile == "iosxr":
        action = data[ROOT]["routing-policy"]["route-policy"][0]
        assert action["set-med"] == {"value": metric}
        assert action["prefix-set-ref"] == "LAB-EXPORT"
    else:
        row = data[ROOT]["routing-policy"]["route-map"][0]["statement"][0]
        assert row["set-metric"] == {"profile": profile, "operation": "replace", "value": metric}
        assert row["match-ipv4-prefix-list"] == "LAB-EXPORT"
    report = check_device(profile, text, readback=variant(profile, metric + 1))
    assert report.comparison == "different"
    assert review in report.candidate.issues
    broken = target(profile, text)
    assert [issue.code for issue in check_references(parse(profile, broken))] == [missing]
    assert check_device(profile, text, readback=broken).comparison == "different"


@pytest.mark.parametrize("suffix", ("75", "zero", "upper", "preference", "community", "ebgp"))
def test_declared_sonic_policy_works_in_either_table_order(suffix):
    rows = json.loads((BASE / "research/sonic.json").read_text())
    db = json.loads(next(r["native"] for r in rows if r["id"] == "sonic-declared-med-" + suffix))
    model = parse("sonic", json.dumps(db))
    assert not check_references(model)
    assert parse("sonic", json.dumps(dict(reversed(db.items())))) == model
    assert json.loads(translate("sonic", model)) == db
    assert "routing-policy" not in model[ROOT]
    if suffix in {"community", "ebgp"}:
        statement = model[ROOT]["sonic-redistribution"]["route-map-statement"][0]
        assert statement["sonic-actions"]["community-inline"] == ["64512:1", "64512:2"]
        db["ROUTE_MAP"]["LAB-EXPORT|10"]["set_community_inline"].reverse()
        assert parse("sonic", json.dumps(db)) != model


@pytest.mark.parametrize(
    "edit",
    [
        {"set_med": 75},
        {"set_med": "0075"},
        {"set_med": "4294967296"},
        {"set_med": "-1"},
        {"set_local_pref": True},
        {"set_local_pref": "-1"},
        {"set_local_pref": "4294967296"},
        {"set_community_inline": []},
        {"set_community_inline": ["64512:65536"]},
        {"set_community_inline": ["64512:1", "64512:1"]},
        {"set_community_inline": "64512:1"},
        {"route_operation": "deny"},
        {"unsupported": "1"},
    ],
)
def test_declared_set_rejects_unrepresentable_actions(edit):
    db = json.loads(fixture("sonic"))
    db["ROUTE_MAP"]["LAB-EXPORT|10"].update(edit)
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(db))


@pytest.mark.parametrize(
    "edit",
    [
        {"profile": "iosxe"},
        {"med": -1},
        {"med": False},
        {"med": "75"},
        {"med": 4294967296},
        {"community-inline": ["64512:2", "64512:2"]},
        {"community-inline": []},
    ],
)
def test_declared_policy_does_not_escape_native_profile_validation(edit):
    model = parse("sonic", fixture("sonic"))
    statement = model[ROOT]["sonic-redistribution"]["route-map-statement"][0]
    statement["sonic-actions"].update(edit)
    with pytest.raises(ConfigError):
        validate(model)


def test_sonic_declaration_statement_and_protocol_match_remain_distinct():
    db = json.loads(fixture("sonic"))
    db["ROUTE_MAP"]["LAB-EXPORT|10"]["match_protocol"] = "static"
    db["ROUTE_MAP"]["LAB-EXPORT|20"] = {"route_operation": "deny"}
    db["ROUTE_MAP"]["OTHER|15"] = {"route_operation": "permit", "set_med": "76"}
    model = parse("sonic", json.dumps(db))
    assert json.loads(translate("sonic", model)) == db
    assert len(model[ROOT]["sonic-redistribution"]["route-map-statement"]) == 2
    assert [item["name"] for item in model[ROOT]["routing-policy"]["route-map"]] == ["OTHER"]
    del db["ROUTE_MAP"]["LAB-EXPORT|10"]
    del db["ROUTE_MAP"]["LAB-EXPORT|20"]
    assert [issue.code for issue in check_references(parse("sonic", json.dumps(db)))] == [
        "sonic-bgp-route-map-out"
    ]


@pytest.mark.parametrize("profile", CHECKS)
def test_export_swaps_remain_visible_with_valid_references(profile):
    from tools.metric_neighbors import verify

    result = verify(profile, count=8)
    assert result["neighbors"] == result["policies"] == 8
    assert result["detected"] == 3
    assert set(result["sha256"]) == {"base", "swap", "unresolved", "med"}


@pytest.mark.parametrize("count", [1, 254, True, 8.0])
def test_neighbor_sweep_needs_two_distinct_usable_peer_addresses(count):
    from tools.metric_neighbors import input_for

    with pytest.raises(ValueError, match="IPv4 neighbors"):
        input_for("ios", count)
