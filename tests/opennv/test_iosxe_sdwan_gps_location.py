"""Typed managed cEdge GPS coordinates preserve signed decimal precision."""

import pytest

from opennv_rosetta import ConfigError, check_device, parse, translate
from opennv_rosetta.model import ROOT

EDGE = "iosxe_sdwan"


@pytest.mark.parametrize(
    "line,latitude,longitude",
    [
        ("gps-location latitude 0.125000 longitude -0.125000", "0.125", "-0.125"),
        ("gps-location latitude -37.317342 longitude -122.218170", "-37.317342", "-122.21817"),
        ("gps-location latitude -90 longitude -180", "-90.0", "-180.0"),
        ("gps-location latitude 90.000000 longitude 180.000000", "90.0", "180.0"),
        ("gps-location longitude -0.000001 latitude -0.000001", "-0.000001", "-0.000001"),
    ],
)
def test_managed_gps_coordinates_are_typed_and_roundtrip(line, latitude, longitude):
    model = parse(EDGE, "system\n " + line + "\n")
    location = model[ROOT]["sd-wan"]["config"]["gps-location"]
    assert location == {
        "latitude": latitude,
        "longitude": longitude,
    }
    rendered = translate(EDGE, model)
    assert "gps-location latitude " + latitude + " longitude " + longitude in rendered
    assert parse(EDGE, rendered) == model


def test_managed_gps_reordered_input_renders_canonically():
    model = parse(
        EDGE,
        "system\n gps-location longitude -122.218170 latitude 37.317342\n",
    )
    rendered = translate(EDGE, model)
    assert "gps-location latitude 37.317342 longitude -122.21817" in rendered
    assert parse(EDGE, rendered) == model


@pytest.mark.parametrize(
    "line",
    [
        "gps-location latitude -90.000001 longitude 0",
        "gps-location latitude 90.000001 longitude 0",
        "gps-location latitude 0 longitude -180.000001",
        "gps-location latitude 0 longitude 180.000001",
        "gps-location latitude 0.0000001 longitude 0",
        "gps-location latitude 0 longitude -0.0000001",
        "gps-location latitude -90.000000 longitude",
        "gps-location latitude 0 longitude 0 latitude 1",
    ],
)
def test_managed_gps_rejects_out_of_range_or_unqualified_precision(line):
    with pytest.raises(ConfigError):
        parse(EDGE, "system\n " + line + "\n")


def test_managed_gps_coordinates_are_pair_scoped_and_unique():
    with pytest.raises(ConfigError):
        parse(
            EDGE,
            "system\n gps-location latitude 1 longitude 2\n gps-location latitude 3 longitude 4\n",
        )
    with pytest.raises(ConfigError):
        parse(EDGE, "system\n gps-location latitude 1\n")


@pytest.mark.parametrize("platform", ["ios", "iosxe", "nxos", "iosxr", "eos", "sonic", "vyos"])
def test_managed_gps_command_is_rejected_outside_controller_managed_xe(platform):
    with pytest.raises(ConfigError):
        parse(platform, "system\n gps-location latitude -12.345678 longitude -98.765432\n")
    candidate = parse(EDGE, "system\n gps-location latitude -12.345678 longitude -98.765432\n")
    with pytest.raises(ConfigError):
        translate(platform, candidate)


def test_split_coordinates_keep_exact_sign_and_require_preview():
    native = "system\n gps-location longitude -0.000001\n gps-location latitude 0.000001\n"
    combined = "system\n gps-location latitude 0.000001 longitude -0.000001\n"
    check = check_device(EDGE, native, readback=combined)
    assert check.comparison == "equivalent-model"
    assert "sdwan-location-privacy-and-manager-preview-review-required" in check.candidate.issues
    assert not check.passed_offline_checks
    assert (
        check_device(EDGE, native, readback=combined.replace("-0.", "0.")).comparison == "different"
    )


@pytest.mark.parametrize(
    "commands",
    [
        "gps-location longitude 1",
        "gps-location longitude 1 latitude 1\n gps-location longitude 1",
        "gps-location latitude 0 latitude 1",
        "gps-location latitude 1 longitude 2 geo-fencing-enable",
        "gps-location auto-detect-geofencing-location",
        "gps-location longitude 1e-5 latitude 0",
    ],
)
def test_incomplete_or_unsupported_location_scope(commands):
    with pytest.raises(ConfigError):
        parse(EDGE, "system\n " + commands + "\n")


@pytest.mark.parametrize("value", ["NaN", "sNaN", "Infinity", "-Infinity", "0.0000007", 1.0, None])
def test_unrepresentable_coordinate_in_a_yang_candidate_is_a_sanitized_error(value):
    model = parse(EDGE, "system\n gps-location latitude 0 longitude 1\n")
    model[ROOT]["sd-wan"]["config"]["gps-location"]["latitude"] = value
    with pytest.raises(ConfigError) as error:
        translate(EDGE, model)
    assert str(value) not in str(error.value)
