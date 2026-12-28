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
