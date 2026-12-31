"""Round trip SONiC routing mode and FRR management metadata."""

import json

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate

MODES = ("separated", "split", "unified", "split-unified")


def native_metadata(**metadata):
    local = {"hostname": "lab-switch", "timezone": "Etc/UTC", **metadata}
    return json.dumps({"DEVICE_METADATA": {"localhost": local}})


@pytest.mark.parametrize("mode", MODES)
@pytest.mark.parametrize("framework", ["true", "false"])
def test_routing_metadata_round_trips_with_existing_localhost_fields(mode, framework):
    native = native_metadata(docker_routing_config_mode=mode, frr_mgmt_framework_config=framework)
    candidate = parse("sonic", native)[ROOT]
    services = candidate["sonic-services"]
    assert services["docker-routing-config-mode"] == mode
    assert services["frr-mgmt-framework-config"] is (framework == "true")
    translated = json.loads(translate("sonic", {ROOT: candidate}))
    assert translated["DEVICE_METADATA"]["localhost"] == {
        "hostname": "lab-switch",
        "timezone": "Etc/UTC",
        "docker_routing_config_mode": mode,
        "frr_mgmt_framework_config": framework,
    }


@pytest.mark.parametrize(
    "metadata,expected",
    [
        ({"docker_routing_config_mode": "split"}, {"docker-routing-config-mode": "split"}),
        (
            {"frr_mgmt_framework_config": "true"},
            {"frr-mgmt-framework-config": True},
        ),
    ],
)
def test_each_routing_field_is_optional_independently(metadata, expected):
    candidate = parse("sonic", native_metadata(**metadata))[ROOT]
    services = candidate["sonic-services"]
    assert {key: services[key] for key in expected} == expected
    translated = json.loads(translate("sonic", {ROOT: candidate}))
    local = translated["DEVICE_METADATA"]["localhost"]
    assert "hostname" in local and "timezone" in local
    assert ("docker_routing_config_mode" in local) == ("docker_routing_config_mode" in metadata)
    assert ("frr_mgmt_framework_config" in local) == ("frr_mgmt_framework_config" in metadata)


@pytest.mark.parametrize(
    "metadata",
    [
        {"docker_routing_config_mode": "Split"},
        {"docker_routing_config_mode": "legacy"},
        {"docker_routing_config_mode": True},
        {"frr_mgmt_framework_config": "True"},
        {"frr_mgmt_framework_config": True},
        {"unexpected_routing_setting": "x"},
    ],
)
def test_invalid_or_unknown_localhost_routing_metadata_is_rejected(metadata):
    with pytest.raises(ConfigError):
        parse("sonic", native_metadata(**metadata))


def test_routing_mode_drift_is_reported_by_device_check():
    desired = native_metadata(docker_routing_config_mode="split")
    observed = native_metadata(docker_routing_config_mode="unified")
    result = check_device("sonic", desired, readback=observed)
    assert result.comparison == "different"
    assert not result.passed_offline_checks
    assert result.changed_fields == ("sonic-services/docker-routing-config-mode",)


def test_sonic_routing_metadata_candidate_is_rejected_by_other_platform():
    candidate = parse(
        "sonic",
        native_metadata(docker_routing_config_mode="split", frr_mgmt_framework_config="true"),
    )
    with pytest.raises(ConfigError):
        translate("eos", candidate)


@pytest.mark.parametrize("mode", [None, *MODES])
@pytest.mark.parametrize("key", ["198.51.100.128/25", "VrfBlue|198.51.100.128/25"])
def test_combined_frr_file_needs_a_separate_forwarding_check(mode, key):
    db = json.loads(native_metadata(**({"docker_routing_config_mode": mode} if mode else {})))
    issue = "sonic-integrated-frr-loader-and-fpm-review-required"
    assert issue not in check_device("sonic", json.dumps(db)).candidate.issues
    db["STATIC_ROUTE"] = {key: {"nexthop": "203.0.113.2", "ifname": "Ethernet4"}}
    candidate = check_device("sonic", json.dumps(db)).candidate
    assert candidate.round_trip
    assert (issue in candidate.issues) == (mode == "split-unified")
