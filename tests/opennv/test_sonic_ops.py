import json

import pytest

from opennv_rosetta.device_check import check_device
from opennv_rosetta.model import ROOT, ConfigError
from opennv_rosetta.parsers import parse
from opennv_rosetta.render import translate

COPP_CAPTURE = {
    "COPP_GROUP": {
        "LAB_COPP": {
            "cbs": "100",
            "cir": "1000",
            "meter_type": "packets",
            "mode": "sr_tcm",
            "queue": "4",
            "red_action": "drop",
            "trap_action": "trap",
            "trap_priority": "1",
        }
    }
}
CRM_CAPTURE = {
    "CRM": {
        "Config": {
            "ipv4_route_threshold_type": "percentage",
            "ipv4_route_high_threshold": "85",
            "ipv4_route_low_threshold": "70",
        }
    }
}
WARM_CAPTURE = {"WARM_RESTART": {"bgp": {"bgp_timer": "90", "bgp_eoiu": "true"}}}
ZTP_CAPTURE = {
    "ZTP": {"mode": {"inband": "true", "ipv4": "true", "ipv6": "false", "out-of-band": "false"}}
}
ZTP_LEGACY = {"ZTP": {"mode": {"profile": "LAB-BASE"}}}
SRV6_CAPTURE = {
    "SRV6_MY_LOCATORS": {
        "LABLOC": {
            "prefix": "2001:db8:11::",
            "block_len": "32",
            "node_len": "16",
            "func_len": "16",
            "arg_len": "0",
        }
    }
}


@pytest.mark.parametrize(
    "config", [COPP_CAPTURE, CRM_CAPTURE, WARM_CAPTURE, ZTP_CAPTURE, ZTP_LEGACY, SRV6_CAPTURE]
)
def test_captured_operational_tables_round_trip(config):
    text = json.dumps(config)
    candidate = parse("sonic", text)
    assert json.loads(translate("sonic", candidate)) == config


def test_copp_capture_preserves_schema_violation_and_flags_review():
    candidate = parse("sonic", json.dumps(COPP_CAPTURE))
    row = candidate[ROOT]["sonic-non-bgp-ops"]["copp-group"][0]
    assert row["legacy-cbs-cir-schema-mismatch"] is True
    checked = check_device("sonic", json.dumps(COPP_CAPTURE))
    assert "sonic-copp-cbs-cir-pinned-yang-mismatch" in checked.candidate.issues
    assert (
        "sonic-copp-policer-hardware-and-trap-mapping-review-required" in checked.candidate.issues
    )


def test_ztp_legacy_profile_is_preserved_and_flagged():
    candidate = parse("sonic", json.dumps(ZTP_LEGACY))
    ztp = candidate[ROOT]["sonic-non-bgp-ops"]["ztp-mode"]
    assert ztp["legacy-profile-value"] == "LAB-BASE"
    checked = check_device("sonic", json.dumps(ZTP_LEGACY))
    assert "sonic-ztp-profile-pinned-yang-mismatch" in checked.candidate.issues


@pytest.mark.parametrize(
    ("config", "issue"),
    [
        (CRM_CAPTURE, "sonic-crm-resource-capacity-review-required"),
        (WARM_CAPTURE, "sonic-warm-restart-recovery-review-required"),
        (ZTP_CAPTURE, "sonic-ztp-external-discovery-and-server-review-required"),
        (SRV6_CAPTURE, "sonic-srv6-platform-and-routing-review-required"),
    ],
)
def test_non_bgp_controls_emit_device_review_flags(config, issue):
    assert issue in check_device("sonic", json.dumps(config)).candidate.issues


@pytest.mark.parametrize(
    "config",
    [
        {
            "COPP_GROUP": {
                "g": {
                    "meter_type": "packets",
                    "mode": "sr_tcm",
                    "trap_action": "trap",
                    "cir": "0",
                    "cbs": "1",
                }
            }
        },
        {
            "COPP_GROUP": {
                "g": {
                    "meter_type": "bytes",
                    "mode": "storm",
                    "trap_action": "drop",
                    "cir": "0",
                    "cbs": "4",
                }
            }
        },
        {"COPP_GROUP": {"g": {"meter_type": "packets", "mode": "bad", "trap_action": "trap"}}},
        {
            "CRM": {
                "Config": {
                    "ipv4_route_threshold_type": "percentage",
                    "ipv4_route_high_threshold": "100",
                    "ipv4_route_low_threshold": "70",
                }
            }
        },
        {"CRM": {"Config": {"ipv4_route_threshold_type": "percentage"}}},
        {
            "CRM": {
                "Config": {
                    "ipv4_route_threshold_type": "used",
                    "ipv4_route_high_threshold": "70",
                    "ipv4_route_low_threshold": "70",
                }
            }
        },
        {"WARM_RESTART": {"bgp": {"bgp_timer": "0"}}},
        {"WARM_RESTART": {"bgp": {"teamsyncd_timer": "10"}}},
        {"ZTP": {"mode": {"ipv4": "yes"}}},
        {"SRV6_MY_LOCATORS": {"bad": {"prefix": "192.0.2.1", "block_len": "32"}}},
        {
            "SRV6_MY_LOCATORS": {
                "bad": {"prefix": "2001:db8::", "block_len": "128", "node_len": "1"}
            }
        },
    ],
)
def test_invalid_operational_config_rejected(config):
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(config))


@pytest.mark.parametrize(
    ("feature", "mutation"),
    [
        ("copp-group", lambda rows: rows[0].update({"cbs": "11", "cir": "10"})),
        ("crm-route", lambda row: row.update({"high-threshold": 70, "low-threshold": 70})),
        ("warm-restart-module", lambda row: row[0].update({"timer": 3601})),
        ("ztp-mode", lambda row: row.update({"ipv4": "true"})),
        ("srv6-locator", lambda row: row[0].update({"argument-length": 65})),
    ],
)
def test_edited_model_fails_before_render(feature, mutation):
    source = {
        "copp-group": COPP_CAPTURE,
        "crm-route": CRM_CAPTURE,
        "warm-restart-module": WARM_CAPTURE,
        "ztp-mode": ZTP_CAPTURE,
        "srv6-locator": SRV6_CAPTURE,
    }[feature]
    candidate = parse("sonic", json.dumps(source))
    data = candidate[ROOT]["sonic-non-bgp-ops"]
    mutation(data[feature])
    with pytest.raises(ConfigError):
        translate("sonic", candidate)


def test_duplicate_keyed_rows_fail_before_render():
    candidate = parse("sonic", json.dumps(SRV6_CAPTURE))
    locator = candidate[ROOT]["sonic-non-bgp-ops"]["srv6-locator"][0]
    candidate[ROOT]["sonic-non-bgp-ops"]["srv6-locator"].append(dict(locator))
    with pytest.raises(ConfigError):
        translate("sonic", candidate)


@pytest.mark.parametrize(
    "native",
    [
        {
            "CRM": {
                "Config": {
                    "acl_entry_threshold_type": "PERCENTAGE",
                    "acl_entry_high_threshold": "80",
                    "acl_entry_low_threshold": "70",
                    "acl_table_threshold_type": "used",
                    "acl_table_high_threshold": "500",
                    "acl_table_low_threshold": "100",
                }
            }
        },
        {
            "CRM": {
                "Config": {
                    "ipv4_route_threshold_type": "percentage",
                    "ipv4_route_high_threshold": "85",
                    "ipv4_route_low_threshold": "70",
                    "ipv6_route_threshold_type": "free",
                    "ipv6_route_high_threshold": "900",
                    "ipv6_route_low_threshold": "400",
                }
            }
        },
    ],
)
def test_crm_resource_triplets_round_trip(native):
    candidate = parse("sonic", json.dumps(native))
    ops = candidate[ROOT]["sonic-non-bgp-ops"]
    assert ops["crm-threshold"]
    assert json.loads(translate("sonic", candidate)) == native
    assert (
        "sonic-crm-resource-capacity-review-required"
        in check_device("sonic", json.dumps(native)).candidate.issues
    )


@pytest.mark.parametrize(
    "fields",
    [
        {
            "acl_entry_threshold_type": "percentage",
            "acl_entry_high_threshold": "100",
            "acl_entry_low_threshold": "70",
        },
        {"acl_table_threshold_type": "percentage", "acl_table_high_threshold": "80"},
        {
            "ipv4_neighbor_threshold_type": "used",
            "ipv4_neighbor_high_threshold": "5",
            "ipv4_neighbor_low_threshold": "5",
        },
        {
            "ipv6_route_threshold_type": "bytes",
            "ipv6_route_high_threshold": "90",
            "ipv6_route_low_threshold": "80",
        },
        {"acl_entry_high_threshold": "65536", "acl_entry_low_threshold": "10"},
    ],
)
def test_invalid_crm_resource_triplets_rejected(fields):
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps({"CRM": {"Config": fields}}))


def test_edited_crm_thresholds_fail_before_render():
    candidate = parse(
        "sonic",
        json.dumps(
            {
                "CRM": {
                    "Config": {
                        "acl_table_threshold_type": "used",
                        "acl_table_high_threshold": "100",
                        "acl_table_low_threshold": "20",
                    }
                }
            }
        ),
    )
    candidate[ROOT]["sonic-non-bgp-ops"]["crm-threshold"][0]["high-threshold"] = 20
    with pytest.raises(ConfigError):
        translate("sonic", candidate)


@pytest.mark.parametrize(
    "row",
    [
        {},
        {"resource": [], "threshold-type": "used"},
        {"resource": "acl_table", "threshold-type": []},
        {"resource": "acl_table", "high-threshold": 1},
    ],
)
def test_malformed_direct_crm_model_fails_with_config_error(row):
    candidate = {
        ROOT: {
            "sonic-non-bgp-ops": {
                "profile": "sonic",
                "crm-threshold": [row],
            }
        }
    }
    with pytest.raises(ConfigError):
        translate("sonic", candidate)


def test_uppercase_crm_type_values_are_preserved_by_the_pinned_schema_round_trip():
    from pathlib import Path

    examples = json.loads(Path("fixtures/hardware/sonic.json").read_text())
    entry = next(row for row in examples if row["id"] == "sonic-hw-crm-ipv4-route-scale-thresholds")
    native = json.loads(entry["native"])
    assert native["CRM"]["Config"]["ipv4_route_threshold_type"] == "PERCENTAGE"
    assert json.loads(translate("sonic", parse("sonic", json.dumps(native)))) == native


def test_resource_campaign_covers_all_non_dpu_resource_types_and_preserves_ipv4_model():
    from pathlib import Path

    from opennv_rosetta import sonic_ops

    base = Path(__file__).resolve().parents[2]
    fields = json.loads((base / "opennv_rosetta/yang/sonic-paths.json").read_text())["tables"][
        "CRM"
    ]["fields"]
    required = {
        k.removesuffix("_threshold_type")
        for k in fields
        if k.endswith("_threshold_type") and not k.startswith("dash_")
    }
    assert required == sonic_ops.CRM_RESOURCES
    ids = json.loads((base / "lab/sonic/campaign-resources-8.json").read_text())[
        "source_fixture_ids"
    ]
    covered = set()
    for case in json.loads((base / "fixtures/research/sonic.json").read_text()):
        if case["id"] not in ids:
            continue
        native = case["native"]
        candidate = parse("sonic", native)
        assert json.loads(translate("sonic", candidate)) == json.loads(native)
        checked = check_device("sonic", native).candidate
        assert checked.round_trip and not checked.unresolved
        ops = candidate[ROOT].get("sonic-non-bgp-ops", {})
        if "crm-polling-interval" not in ops:
            continue
        assert ops["crm-polling-interval"] == 15
        group = {r["resource"] for r in ops.get("crm-threshold", [])}
        assert "ipv4_route" not in group
        if "crm-route" in ops:
            group.add("ipv4_route")
        covered.update(group)
    assert covered == required


@pytest.mark.parametrize("value", ["0", "1", "65535"])
def test_crm_polling_seconds_and_canonical_type(value):
    text = json.dumps({"CRM": {"Config": {"polling_interval": value}}})
    model = parse("sonic", text)
    assert model[ROOT]["sonic-non-bgp-ops"]["crm-polling-interval"] == int(value)
    assert json.loads(translate("sonic", model)) == json.loads(text)


@pytest.mark.parametrize("value", ["-1", "65536", True, 1, None, "01", "1.5"])
def test_crm_reject_noncanonical_or_out_of_range_polling_interval(value):
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps({"CRM": {"Config": {"polling_interval": value}}}))


def test_crm_reject_dpu_specific_fields_on_switch_profile():
    with pytest.raises(ConfigError):
        parse(
            "sonic",
            json.dumps(
                {
                    "CRM": {
                        "Config": {
                            "dash_vnet_threshold_type": "used",
                            "dash_vnet_low_threshold": "100",
                            "dash_vnet_high_threshold": "200",
                        }
                    }
                }
            ),
        )
