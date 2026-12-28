import json

import pytest

from opennv_rosetta import ConfigError, parse, translate, validate
from opennv_rosetta.model import ROOT


def candidate():
    return {
        "BUFFER_POOL": {
            "LAB_EGRESS": {"type": "egress", "mode": "dynamic", "size": "1048576"},
            "LAB_INGRESS": {"type": "ingress", "mode": "static", "size": "1048576", "xoff": "0"},
        },
        "BUFFER_PROFILE": {
            "LAB_OUT": {"pool": "LAB_EGRESS", "size": "4096", "dynamic_th": "3"},
            "LAB_HEADROOM": {
                "pool": "LAB_INGRESS",
                "size": "65536",
                "xon": "2048",
                "xoff": "32768",
                "headroom_type": "static",
            },
        },
        "BUFFER_PG": {"Ethernet0|3": {"profile": "LAB_HEADROOM"}},
        "BUFFER_QUEUE": {"Ethernet0|0-3": {"profile": "LAB_OUT"}},
        "SCHEDULER": {
            "LAB_SCHED": {
                "type": "WRR",
                "weight": "10",
                "meter_type": "bytes",
                "cir": "1000000",
                "pir": "2000000",
                "cbs": "64000",
                "pbs": "128000",
            }
        },
        "WRED_PROFILE": {
            "LAB_WRED": {
                "green_min_threshold": "8192",
                "green_max_threshold": "65536",
                "green_drop_probability": "25",
                "wred_green_enable": "true",
                "ecn": "ecn_green",
            }
        },
        "QUEUE": {"Ethernet0|3": {"wred_profile": "LAB_WRED", "scheduler": "LAB_SCHED"}},
    }


def test_buffer_and_wred_rows_roundtrip_without_field_loss():
    config = candidate()
    model = parse("sonic", json.dumps(config))
    feature = model[ROOT]["sonic-buffers"]
    assert feature["profile"] == "sonic"
    assert {row["kind"] for row in feature["entry"]} == {
        "buffer-pool",
        "buffer-profile",
        "ingress-pg",
        "buffer-queue",
        "scheduler",
        "wred-profile",
        "queue",
    }
    assert json.loads(translate("sonic", model)) == config


@pytest.mark.parametrize(
    "patch",
    [
        {
            "BUFFER_POOL": {
                "P": {"type": "ingress", "mode": "static", "size": "20", "percentage": "20"}
            }
        },
        {"BUFFER_POOL": {"P": {"mode": "static", "size": "10"}}},
        {"BUFFER_PROFILE": {"P": {"pool": "MISSING", "size": "100"}}},
        {"BUFFER_PG": {"Ethernet0|8": {"profile": "P"}}},
        {"BUFFER_QUEUE": {"Ethernet0|4-2": {"profile": "P"}}},
        {"WRED_PROFILE": {"W": {"green_min_threshold": "200", "green_max_threshold": "100"}}},
        {"WRED_PROFILE": {"W": {"green_max_threshold": "100"}}},
        {"WRED_PROFILE": {"W": {"red_drop_probability": "101"}}},
        {"WRED_PROFILE": {"W": {"wred_green_enable": "yes"}}},
        {"QUEUE": {"Ethernet0|0": {"wred_profile": "MISSING"}}},
        {"QUEUE": {"Ethernet0|0": {"unknown": "x"}}},
        {"SCHEDULER": {"S": {"cbs": "10"}}},
        {"SCHEDULER": {"S": {"cir": "10", "pir": "9"}}},
    ],
)
def test_invalid_ranges_shapes_and_unresolved_references_fail_closed(patch):
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(patch))


def test_direct_model_mutation_is_validated_before_render():
    model = parse("sonic", json.dumps(candidate()))
    model[ROOT]["sonic-buffers"]["entry"][0]["fields"]["type"] = "bogus"
    with pytest.raises(ConfigError):
        validate(model)


def test_duplicate_source_key_and_non_string_native_values_are_rejected():
    with pytest.raises(ConfigError):
        parse(
            "sonic",
            json.dumps({"BUFFER_POOL": {"P": {"type": "ingress", "mode": "static", "size": 100}}}),
        )

    model = parse("sonic", json.dumps(candidate()))
    model[ROOT]["sonic-buffers"]["entry"].append(model[ROOT]["sonic-buffers"]["entry"][0])
    with pytest.raises(ConfigError):
        validate(model)


def test_other_profiles_reject_sonic_buffer_data():
    model = parse("sonic", json.dumps(candidate()))
    with pytest.raises(ConfigError):
        translate("eos", model)


@pytest.mark.parametrize(
    ("table", "key", "fields"),
    [
        ("BUFFER_QUEUE", "Ethernet4|4", {"profile": "LAB_HEADROOM"}),
        ("BUFFER_QUEUE", "Ethernet4|4", {"profile": "NULL"}),
        ("BUFFER_QUEUE", "Ethernet0|3-5", {"profile": "LAB_OUT"}),
        ("BUFFER_PG", "Ethernet4|2", {"profile": "LAB_OUT"}),
        ("BUFFER_PG", "Ethernet0|1-4", {"profile": "LAB_HEADROOM"}),
        ("QUEUE", "Ethernet0|2-7", {"scheduler": "LAB_SCHED"}),
        ("BUFFER_POOL", "EXCESS", {"mode": "dynamic", "type": "both", "percentage": "101"}),
        (
            "BUFFER_PROFILE",
            "DUAL",
            {"pool": "LAB_EGRESS", "size": "0", "static_th": "8", "dynamic_th": "-2"},
        ),
    ],
)
def test_conflicting_pool_and_binding_variations(table, key, fields):
    values = candidate()
    values[table][key] = fields
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(values))


def test_dynamic_pg_is_distinct_from_pool_threshold_mode_and_requires_asic_review():
    from opennv_rosetta import check_device

    values = candidate()
    values["BUFFER_PG"]["Ethernet0|4-6"] = {"profile": "NULL"}
    values["BUFFER_POOL"]["LAB_EGRESS"] = {"type": "egress", "mode": "static", "percentage": "30"}
    text = json.dumps(values)
    model = parse("sonic", text)
    assert json.loads(translate("sonic", model)) == values
    issues = check_device("sonic", text).candidate.issues
    assert "sonic-buffer-asic-capacity-and-queue-review-required" in issues
    assert "sonic-dynamic-buffer-model-review-required" in issues


def test_large_port_set_with_separate_queue_ranges_and_overlapping_index_spaces():
    values = candidate()
    for i in range(1, 129):
        port = f"Ethernet{i * 4}"
        for bounds in ("0-3", "4-7"):
            key = port + "|" + bounds
            values["QUEUE"][key] = {"wred_profile": "LAB_WRED"}
            values["BUFFER_QUEUE"][key] = {"profile": "LAB_OUT"}
            values["BUFFER_PG"][key] = {"profile": "LAB_HEADROOM"}
    model = parse("sonic", json.dumps(values))
    assert json.loads(translate("sonic", model)) == values
