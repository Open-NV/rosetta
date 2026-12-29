"""Tests for the offline managed Catalyst SD-WAN upgrade workflow plan."""

import json
from pathlib import Path

import pytest
from yangson.exceptions import YangsonException

from opennv_rosetta.model import ConfigError
from opennv_rosetta.sdwan_upgrade import ROOT as YANG_ROOT
from opennv_rosetta.sdwan_upgrade import (
    _yang_schema,
    model_to_yang,
    parse_plan,
    render_plan,
    yang_to_model,
)

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "fixtures/supplements/iosxe-sdwan-upgrade.json"


def fixture():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def test_documented_managed_workflow_and_yang_round_trip():
    model = fixture()
    assert parse_plan(model).action == "download-and-upgrade"
    assert render_plan(model) == model
    instance = model_to_yang(model)
    assert set(instance) == {"opennv-sdwan-upgrade:sdwan-upgrade"}
    assert yang_to_model(instance) == model


@pytest.mark.parametrize(
    "updates",
    [
        {"device_mode": "autonomous"},
        {"device_mode": "vedge"},
        {"platform_family": "vedge-cloud"},
        {"image_platform_family": "vedge"},
        {"action": "install"},
        {"action": "activate"},
        {"action": "patch"},
        {"manager_release": "20.17.1"},
        {"manager_release": "20.18.0"},
        {"manager_release": "20.19.1"},
        {"manager_release": "20.18.100"},
        {"device_release": "17.8.0"},
        {"device_release": "17.10.0"},
        {"device_release": "17.7.1a"},
        {"device_release": "17.19.1a"},
        {"device_release": "17.18.100a"},
        {"device_release": "17.09.01"},
        {"device_release": "17.９.１a"},
        {"device_release": "17.8.1"},
        {"device_release": "17.9.1"},
        {"device_release": "17.9.1b"},
        {"image_release": "17.7.1a"},
        {"image_release": "17.99.1a"},
        {"image_release": "17.10.0"},
        {"image_release": "17.09.01"},
        {"image_release": "17.９.１a"},
        {"image_release": "17.8.1"},
        {"schedule": "later", "device_release": "17.8.1a"},
        {"image_repository": "remote"},
        {"tloc_extension": True, "image_release": "17.12.3"},
        {"tloc_extension": True, "image_release": "17.15.2"},
        {"unknown": "field"},
    ],
)
def test_unqualified_workflows_fail_closed(updates):
    model = fixture()
    model.update(updates)
    with pytest.raises(ConfigError):
        parse_plan(model)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("device_id", []),
        ("device_mode", ["controller"]),
        ("manager_release", True),
        ("device_release", None),
        ("schedule", {}),
        ("tloc_extension", 1),
    ],
)
def test_wrong_python_types_are_not_coerced(field, value):
    model = fixture()
    model[field] = value
    with pytest.raises(ConfigError):
        parse_plan(model)


def test_scheduled_upgrade_requires_17_9_1a_or_later():
    model = fixture()
    model.update(schedule="later", device_release="17.9.1a")
    assert parse_plan(model).schedule == "later"
    model["device_release"] = "17.8.2a"
    with pytest.raises(ConfigError):
        parse_plan(model)


def test_later_schedule_requires_download_and_upgrade_action():
    model = fixture()
    model.update(schedule="later", device_release="17.9.1a", action="download-only")
    with pytest.raises(ConfigError):
        parse_plan(model)
    model["action"] = "download-and-upgrade"
    assert parse_plan(model).schedule == "later"
    instance = model_to_yang(model)
    instance[YANG_ROOT]["workflow"]["action"] = "download-only"
    with pytest.raises(ConfigError):
        yang_to_model(instance)


@pytest.mark.parametrize("target", ["17.12.1", "17.12.4", "17.15.1", "17.15.2"])
def test_tloc_target_restriction_applies_only_to_upgrade_action(target):
    model = fixture()
    model.update(image_release=target, tloc_extension=True)
    with pytest.raises(ConfigError):
        parse_plan(model)
    model["action"] = "download-only"
    assert parse_plan(model).image_release == target


def test_standalone_yang_enforces_action_schedule_and_tloc_eligibility():
    model = fixture()
    model.update(schedule="later", action="download-only")
    body = {key.replace("_", "-"): value for key, value in model.items()}
    with pytest.raises(YangsonException):
        _yang_schema().from_raw({YANG_ROOT: {"workflow": body}}).validate()

    model = fixture()
    model.update(image_release="17.12.4", tloc_extension=False)
    body = {key.replace("_", "-"): value for key, value in model.items()}
    _yang_schema().from_raw({YANG_ROOT: {"workflow": body}}).validate()

    model = fixture()
    model.update(image_release="17.12.4", tloc_extension=True)
    body = {key.replace("_", "-"): value for key, value in model.items()}
    with pytest.raises(YangsonException):
        _yang_schema().from_raw({YANG_ROOT: {"workflow": body}}).validate()


@pytest.mark.parametrize("image", ["17.9.1a", "17.8.2a"])
def test_upgrade_action_rejects_equal_or_downgrade_but_download_only_keeps_image(image):
    model = fixture()
    model["image_release"] = image
    with pytest.raises(ConfigError):
        parse_plan(model)
    model["action"] = "download-only"
    assert parse_plan(model).image_release == image


def test_yang_instance_rejects_vedge_action_and_unknown_keys():
    instance = model_to_yang(fixture())
    root = "opennv-sdwan-upgrade:sdwan-upgrade"
    instance[root]["workflow"]["action"] = "install"
    with pytest.raises(ConfigError):
        yang_to_model(instance)
    instance = model_to_yang(fixture())
    instance[root]["workflow"]["extra"] = True
    with pytest.raises(ConfigError):
        yang_to_model(instance)


def test_yang_boolean_release_is_rejected_without_string_coercion():
    instance = model_to_yang(fixture())
    instance["opennv-sdwan-upgrade:sdwan-upgrade"]["workflow"]["device-release"] = True
    with pytest.raises(ConfigError):
        yang_to_model(instance)


@pytest.mark.parametrize("target", ["17.9.1a", "17.8.2a"])
def test_yang_rejects_equal_or_older_upgrade_target(target):
    instance = model_to_yang(fixture())
    instance["opennv-sdwan-upgrade:sdwan-upgrade"]["workflow"]["image-release"] = target
    with pytest.raises(ConfigError):
        yang_to_model(instance)
