"""OpenConfig BGP filter conversion through SONiC CONFIG_DB."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.bgp_filter_check import check_filters
from opennv_rosetta.device_check import check_device
from opennv_rosetta.openconfig import INSTANCES, from_openconfig, to_openconfig
from opennv_rosetta.openconfig_policy import ROOT as POLICY_ROOT
from opennv_rosetta.references import check_references

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


def source(version):
    family = "ipv6-" if version == 6 else ""
    return (EXAMPLES / f"iosxe-bgp-{family}filters.cfg").read_text()


def route_cases(version):
    return json.loads((EXAMPLES / f"bgp-routes-ipv{version}.json").read_text())


def _native_for(version):
    data = to_openconfig(parse("iosxe", source(version)), platform="iosxe")
    return data, json.loads(translate("sonic", from_openconfig(data, platform="sonic")))


@pytest.mark.parametrize("version", [4, 6])
def test_sonic_bgp_filters_keep_prefix_and_route_map_rows_and_route_decisions(version):
    data, native = _native_for(version)
    peer = "192.0.2.102" if version == 4 else "2001:db8:1::2"
    family = f"ipv{version}_unicast"
    suffix = "" if version == 4 else "-V6"
    in_map, out_map = f"FROM-PARTNER{suffix}", f"TO-PARTNER{suffix}"

    assert native["BGP_GLOBALS"]["default"] == {"local_asn": "64512", "router_id": "192.0.2.101"}
    af = native["BGP_NEIGHBOR_AF"][f"default|{peer}|{family}"]
    assert af["admin_status"] == "up"
    assert af["route_map_in"] == [in_map]
    assert af["route_map_out"] == [out_map]

    prefix_set = native["PREFIX_SET"]
    prefix_rows = native["PREFIX"]
    blocked, partner, local = (f"BLOCKED{suffix}", f"PARTNER{suffix}", f"LOCAL{suffix}")
    assert (
        prefix_set[blocked]["mode"]
        == prefix_set[partner]["mode"]
        == prefix_set[local]["mode"]
        == ("IPv4" if version == 4 else "IPv6")
    )
    assert prefix_rows[
        f"{blocked}|10|{'203.0.113.128/25' if version == 4 else '2001:db8:111::/48'}|{'25..32' if version == 4 else '48..128'}"
    ] == {"action": "permit"}
    assert prefix_rows[
        f"{partner}|10|{'203.0.113.0/24' if version == 4 else '2001:db8:110::/47'}|{'25..26' if version == 4 else '64..72'}"
    ] == {"action": "permit"}
    assert prefix_rows[
        f"{local}|10|{'198.51.100.0/25' if version == 4 else '2001:db8:210::/64'}|exact"
    ] == {"action": "permit"}

    for name, expected in (
        (in_map, [(10, "deny", blocked), (20, "permit", partner)]),
        (out_map, [(10, "permit", local)]),
    ):
        assert native["ROUTE_MAP_SET"][name] == {"name": name}
        statements = sorted(
            (int(key.rsplit("|", 1)[1]), row)
            for key, row in native["ROUTE_MAP"].items()
            if key.rpartition("|")[0] == name
        )
        assert [sequence for sequence, _ in statements] == [row[0] for row in expected]
        for (_, row), (_, action, prefix_name) in zip(statements, expected, strict=True):
            assert row["route_operation"] == action
            assert row["match_prefix_set"] == prefix_name

    model = parse("sonic", json.dumps(native))
    assert not check_references(model)
    assert to_openconfig(model, platform="sonic") == data
    report = check_filters("sonic", model, route_cases(version))
    assert report["passed"] is True
    assert [row["actual"] for row in report["routes"]] == [
        row["expect"] for row in route_cases(version)
    ]


@pytest.mark.parametrize("version", [4, 6])
def test_sonic_filter_rows_are_independent_of_config_db_table_and_row_order(version):
    data, native = _native_for(version)
    reordered = {
        table: dict(reversed(list(rows.items()))) for table, rows in reversed(list(native.items()))
    }
    model = parse("sonic", json.dumps(reordered))
    assert not check_references(model)

    # The declaration tables are keyed by name. Statement order within a
    # policy must still be numeric, even when CONFIG_DB returns reversed rows.
    def ordered(oc):
        result = deepcopy(oc)
        policy = result[POLICY_ROOT]
        policy["defined-sets"]["prefix-sets"]["prefix-set"].sort(key=lambda row: row["name"])
        policy["policy-definitions"]["policy-definition"].sort(key=lambda row: row["name"])
        return result

    assert ordered(to_openconfig(model, platform="sonic")) == ordered(data)
    returned = parse("sonic", translate("sonic", model))
    assert ordered(to_openconfig(returned, platform="sonic")) == ordered(data)
    assert check_filters("sonic", returned, route_cases(version))["passed"]


@pytest.mark.parametrize("version", [4, 6])
@pytest.mark.parametrize("bad", ["bad-action", "bad-sequence"])
def test_invalid_sonic_filter_links_or_rows_cannot_become_openconfig(version, bad):
    _, native = _native_for(version)
    candidate = deepcopy(native)
    suffix = "" if version == 4 else "-V6"
    if bad == "bad-action":
        candidate["ROUTE_MAP"][f"FROM-PARTNER{suffix}|10"]["route_operation"] = "accept"
    else:
        candidate["ROUTE_MAP"][f"FROM-PARTNER{suffix}|020"] = {
            "route_operation": "permit",
            "match_prefix_set": f"PARTNER{suffix}",
        }
    with pytest.raises(ConfigError):
        model = parse("sonic", json.dumps(candidate))
        to_openconfig(model, platform="sonic")


@pytest.mark.parametrize("version", [4, 6])
def test_missing_sonic_filter_leaf_references_are_reported(version):
    _, native = _native_for(version)
    candidate = deepcopy(native)
    suffix = "" if version == 4 else "-V6"
    candidate["ROUTE_MAP"][f"FROM-PARTNER{suffix}|20"]["match_prefix_set"] = "MISSING"
    issues = check_references(parse("sonic", json.dumps(candidate)))
    assert issues


@pytest.mark.parametrize("version", [4, 6])
@pytest.mark.parametrize(
    "edit", ["remove-import", "remove-export", "unknown-policy", "unsupported-action"]
)
def test_openconfig_filter_edits_that_lose_or_change_meaning_are_rejected(version, edit):
    data, _ = _native_for(version)
    broken = deepcopy(data)
    (instance,) = broken[INSTANCES]["network-instance"]
    protocol = next(row for row in instance["protocols"]["protocol"] if row["name"] == "BGP")
    neighbor = protocol["bgp"]["neighbors"]["neighbor"][0]
    af = neighbor["afi-safis"]["afi-safi"][0]
    config = af["apply-policy"]["config"]
    if edit == "remove-import":
        config.pop("import-policy")
    elif edit == "remove-export":
        config.pop("export-policy")
    elif edit == "unknown-policy":
        config["import-policy"] = ["UNDEFINED"]
    else:
        policy = next(
            row
            for row in broken[POLICY_ROOT]["policy-definitions"]["policy-definition"]
            if row["name"] == config["import-policy"][0]
        )
        policy["statements"]["statement"][0]["actions"]["config"]["policy-result"] = (
            "NOT_A_POLICY_RESULT"
        )
    before = deepcopy(broken)
    with pytest.raises(ConfigError):
        from_openconfig(broken, platform="sonic")
    assert broken == before


def test_separate_ipv6_match_is_native_only_and_requires_renderer_review():
    _, native = _native_for(6)
    row = native["ROUTE_MAP"]["FROM-PARTNER-V6|10"]
    row["match_ipv6_prefix_set"] = row.pop("match_prefix_set")
    raw = json.dumps(native)
    device = parse("sonic", raw)
    assert json.loads(translate("sonic", device)) == native
    assert (
        "sonic-ipv6-prefix-field-renderer-support-unverified"
        in check_device("sonic", raw).candidate.issues
    )
    with pytest.raises(ConfigError):
        to_openconfig(device, platform="sonic")
    row["match_prefix_set"] = "BLOCKED-V6"
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(native))


@pytest.mark.parametrize("edit", ["wrong-family", "scalar", "absent-declarations", "missing-out"])
def test_partial_or_ambiguous_sonic_bindings_do_not_export(edit):
    native = json.loads((EXAMPLES / "sonic-bgp-filters.json").read_bytes())
    family = native["BGP_NEIGHBOR_AF"]["default|192.0.2.102|ipv4_unicast"]
    if edit == "wrong-family":
        family["route_map_in"] = ["FROM-PARTNER-V6"]
    elif edit == "scalar":
        family["route_map_in"] = "FROM-PARTNER"
    elif edit == "absent-declarations":
        del native["ROUTE_MAP_SET"]
    else:
        del family["route_map_out"]
    with pytest.raises(ConfigError):
        to_openconfig(parse("sonic", json.dumps(native)), platform="sonic")
