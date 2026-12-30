"""Model and release prerequisite checks for managed Cyber Vision monitoring."""

import copy

import pytest

from opennv_rosetta.cybervision_context import validate
from opennv_rosetta.model import ConfigError


def context(**changes):
    value = {
        "model": "IR1101",
        "control-components": "20.15.1",
        "center": "5.0.0",
        "monitoring": "layer-3",
    }
    value.update(changes)
    return value


@pytest.mark.parametrize(
    "model,release,monitoring",
    [
        ("IR1101", "20.15.1", "layer-3"),
        ("IR1101", "20.18.2", "layer-3"),
        ("IR1835", "20.16.1", "layer-3"),
        ("IR1831", "26.1.1", "layer-3"),
        ("IR8340", "26.1.1.1", "layer-2"),
        ("IR8340", "26.2.1", "both"),
    ],
)
def test_documented_models_floors_and_layer_bounds(model, release, monitoring):
    result = validate(
        context(model=model, **{"control-components": release}, monitoring=monitoring)
    )
    assert result["model"] == model
    assert result["monitoring"] == monitoring
    assert result["layer-2-supported"] is (model == "IR8340")
    assert result["prerequisites-only"] is True
    assert result["controller-ready"] is False
    assert result["checks"] == [
        "verify-manager-device-model-and-release",
        "verify-center-reachability-and-feature-profile-preview",
        "verify-deployed-monitoring-session-and-captured-traffic",
    ]


@pytest.mark.parametrize(
    "model,release",
    [
        ("IR1101", "20.15.0"),
        ("IR1831", "20.15.99"),
        ("IR1833", "20.16.0"),
        ("IR8340", "26.1.1.0"),
    ],
)
def test_model_specific_release_floor_is_enforced(model, release):
    with pytest.raises(ConfigError):
        validate(context(model=model, **{"control-components": release}))


@pytest.mark.parametrize(
    "release",
    [
        "20.17.1",
        "26.3.1",
        "20.15",
        "20.15.1a",
        "020.15.1",
        "20..15.1",
        "20.15.01",
        "20.15.1.1.1",
        "9" * 5000 + ".15.1",
        20.15,
        None,
    ],
)
def test_unknown_trains_and_non_numeric_or_malformed_components_fail(release):
    with pytest.raises(ConfigError):
        validate(context(**{"control-components": release}))


@pytest.mark.parametrize("model", ["IR1100", "IR1800", "ir8340", "C8500", ""])
def test_unknown_or_ambiguous_models_fail(model):
    with pytest.raises(ConfigError):
        validate(context(model=model))


@pytest.mark.parametrize("monitoring", ["layer-2", "both"])
def test_layer_2_is_ir8340_only(monitoring):
    with pytest.raises(ConfigError):
        validate(context(monitoring=monitoring))


@pytest.mark.parametrize("monitoring", ["Layer-2", "layer-4", [], None, 1])
def test_unknown_monitoring_modes_fail(monitoring):
    with pytest.raises(ConfigError):
        validate(context(monitoring=monitoring))


@pytest.mark.parametrize("center", ["4.9.99", "6.0.0", "5.0", "5.0.0a", "05.0.0", None])
def test_center_release_is_numeric_and_at_least_supported_floor(center):
    with pytest.raises(ConfigError):
        validate(context(center=center))


@pytest.mark.parametrize(
    "value",
    [
        None,
        [],
        {"model": "IR1101"},
        {
            "model": "IR1101",
            "control-components": "20.15.1",
            "center": "5.0.0",
            "monitoring": "layer-3",
            "extra": True,
        },
    ],
)
def test_context_shape_is_exact(value):
    with pytest.raises(ConfigError):
        validate(value)


def test_input_is_not_modified_and_result_contains_only_bounded_facts():
    value = context()
    original = copy.deepcopy(value)
    result = validate(value)
    assert value == original
    assert set(result) == {
        "model",
        "control-components-floor",
        "control-components-train",
        "center-floor",
        "monitoring",
        "layer-2-supported",
        "prerequisites-only",
        "controller-ready",
        "checks",
    }
