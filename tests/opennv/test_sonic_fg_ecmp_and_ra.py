import json

import pytest

from opennv_rosetta.device_check import check_device
from opennv_rosetta.model import ROOT, ConfigError
from opennv_rosetta.parsers import parse
from opennv_rosetta.profiles import render as render_profiles
from opennv_rosetta.render import translate
from opennv_rosetta.sonic_fine_grained_ecmp import Projection

FG = {
    "FG_NHG": {"LAB-GROUP": {"bucket_size": "128", "match_mode": "prefix-based"}},
    "FG_NHG_PREFIX": {"198.51.100.0/24": {"FG_NHG": "LAB-GROUP"}},
    "FG_NHG_MEMBER": {
        "192.0.2.1": {"FG_NHG": "LAB-GROUP", "bank": "0"},
        "192.0.2.2": {"FG_NHG": "LAB-GROUP", "bank": "1"},
    },
}


def test_observed_fg_ecmp_readback_round_trip_and_schema_review():
    candidate = parse("sonic", json.dumps(FG))
    fg = candidate[ROOT]["sonic-fg-ecmp"]
    assert fg["group"][0]["legacy-missing-max-next-hops"] is True
    rendered = render_profiles("sonic", candidate[ROOT], "{}")
    assert parse("sonic", rendered) == candidate
    assert json.loads(rendered) == FG
    checked = check_device("sonic", json.dumps(FG))
    assert "sonic-fg-ecmp-pinned-yang-max-next-hops-required" in checked.candidate.issues
    assert "sonic-fg-ecmp-platform-capability-review-required" in checked.candidate.issues


def test_current_prefix_based_shape_and_member_link_round_trip():
    config = {
        "FG_NHG": {"g": {"bucket_size": "120", "match_mode": "prefix-based", "max_next_hops": "6"}},
        "FG_NHG_PREFIX": {"2001:db8::/32": {"FG_NHG": "g"}},
        "FG_NHG_MEMBER": {"2001:db8::1": {"FG_NHG": "g", "bank": "0", "link": "Ethernet8"}},
    }
    candidate = parse("sonic", json.dumps(config))
    rendered = render_profiles("sonic", candidate[ROOT], "{}")
    assert parse("sonic", rendered) == candidate
    assert json.loads(rendered) == config
    from opennv_rosetta.references import check_references

    unresolved = check_references(candidate)
    assert any(issue.code == "sonic-fg-ecmp-link" for issue in unresolved)


@pytest.mark.parametrize(
    "patch",
    [
        {"FG_NHG_PREFIX": {"198.51.100.0/24": {"FG_NHG": "missing"}}},
        {"FG_NHG_MEMBER": {"192.0.2.1": {"FG_NHG": "missing", "bank": "0"}}},
        {"FG_NHG": {"g": {"bucket_size": "0", "match_mode": "prefix-based", "max_next_hops": "0"}}},
        {
            "FG_NHG": {
                "g": {"bucket_size": "1", "match_mode": "prefix-based", "max_next_hops": "129"}
            }
        },
        {"FG_NHG_PREFIX": {"198.51.100.1/24": {"FG_NHG": "LAB-GROUP"}}},
        {"FG_NHG_MEMBER": {"192.0.2.3": {"FG_NHG": "LAB-GROUP", "bank": "65536"}}},
        {
            "FG_NHG_MEMBER": {
                "192.0.2.3": {"FG_NHG": "LAB-GROUP", "bank": "0", "link": "Ethernetbad"}
            }
        },
    ],
)
def test_invalid_fg_ecmp_rows_fail_closed(patch):
    config = json.loads(json.dumps(FG))
    config.update(patch)
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(config))


def test_fg_model_rejects_duplicate_keys_and_missing_legacy_exception():
    candidate = parse("sonic", json.dumps(FG))
    group = candidate[ROOT]["sonic-fg-ecmp"]["group"][0]
    del group["legacy-missing-max-next-hops"]
    with pytest.raises(ConfigError):
        translate("sonic", candidate)

    for table, key, fields in (
        ("FG_NHG", "g", {"bucket_size": "1", "match_mode": "nexthop-based"}),
        ("FG_NHG_PREFIX", "192.0.2.0/24", {"FG_NHG": "g"}),
        ("FG_NHG_MEMBER", "192.0.2.1", {"FG_NHG": "g", "bank": "0"}),
    ):
        statement = type("Statement", (), {"parents": (table,), "command": key, "fields": fields})()
        projection = Projection("sonic")
        assert projection.consume(statement)
        with pytest.raises(ConfigError, match="Duplicate"):
            projection.consume(statement)


RA = {
    "VLAN": {"Vlan214": {"vlanid": "214"}},
    "VLAN_INTERFACE": {
        "Vlan214": {"nd_ra_interval": "60", "nd_other_config_flag": "true"},
        "Vlan214|2001:db8:214::1/64": {},
    },
}


def test_vlan_interface_ra_fields_round_trip_with_ipv6_address():
    candidate = parse("sonic", json.dumps(RA))
    interface = next(
        row for row in candidate[ROOT]["interfaces"]["interface"] if row["name"] == "Vlan214"
    )
    assert interface["config"]["sonic-ra"] == {
        "profile": "sonic",
        "interval-s": 60,
        "other-configuration": True,
    }
    assert json.loads(translate("sonic", candidate)) == RA


@pytest.mark.parametrize("interval", ["0", "1801", "01", 60])
def test_invalid_vlan_ra_interval_rejected(interval):
    config = json.loads(json.dumps(RA))
    config["VLAN_INTERFACE"]["Vlan214"]["nd_ra_interval"] = interval
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(config))


def test_invalid_or_wrong_interface_ra_model_rejected():
    candidate = parse("sonic", json.dumps(RA))
    vlan = next(
        row for row in candidate[ROOT]["interfaces"]["interface"] if row["name"] == "Vlan214"
    )
    vlan["config"]["sonic-ra"]["interval-s"] = 1801
    with pytest.raises(ConfigError):
        translate("sonic", candidate)


def test_ra_vlan_dependency_is_reported_in_closed_world_check():
    config = {"VLAN_INTERFACE": {"Vlan214": {"nd_ra_interval": "60"}}}
    candidate = parse("sonic", json.dumps(config))
    from opennv_rosetta.references import check_references

    assert any(issue.code == "sonic-ra-vlan" for issue in check_references(candidate))


@pytest.mark.parametrize(
    "mode,maximum", [("prefix-based", "0"), ("route-based", "1"), ("nexthop-based", "128")]
)
def test_ecmp_maximum_respects_mode_and_lower_bound(mode, maximum):
    fields = {"bucket_size": "120", "match_mode": mode, "max_next_hops": maximum}
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps({"FG_NHG": {"group": fields}}))


def test_edited_maximum_cannot_keep_the_omission_marker():
    model = parse("sonic", json.dumps(FG))
    group = model[ROOT]["sonic-fg-ecmp"]["group"][0]
    group["max-next-hops"] = 8
    with pytest.raises(ConfigError):
        translate("sonic", model)
    del group["legacy-missing-max-next-hops"]
    assert parse("sonic", translate("sonic", model)) == model
    group["max-next-hops"] = "8"
    with pytest.raises(ConfigError):
        translate("sonic", model)


def test_vlan_ra_in_vrf_preserves_explicit_false_and_review_flag():
    config = {
        "VLAN_INTERFACE": {
            "Vlan214": {
                "vrf_name": "VrfGREEN",
                "nd_ra_interval": "60",
                "nd_other_config_flag": "false",
            }
        }
    }
    source = json.dumps(config)
    assert json.loads(translate("sonic", parse("sonic", source))) == config
    assert (
        "sonic-vlan-router-advertisement-review-required"
        in check_device("sonic", source).candidate.issues
    )


@pytest.mark.parametrize(
    "value", [{}, {"profile": "sonic"}, {"profile": "sonic", "interval-s": False}]
)
def test_empty_or_invalid_ra_cannot_be_dropped_from_an_edited_candidate(value):
    config = {"VLAN_INTERFACE": {"Vlan214": {"nd_ra_interval": "1"}}}
    model = parse("sonic", json.dumps(config))
    model[ROOT]["interfaces"]["interface"][0]["config"]["sonic-ra"] = value
    with pytest.raises(ConfigError):
        translate("sonic", model)
