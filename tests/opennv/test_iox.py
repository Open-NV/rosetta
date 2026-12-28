"""Tests for the declarative Cisco IOx service prerequisite."""

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.iox import Projection, parse, render, review, validate
from opennv_rosetta.native import inspect


@pytest.mark.parametrize("profile", ["iosxe", "iosxe_sdwan"])
def test_global_iox_enablement_round_trips_for_both_profiles(profile):
    data = parse(profile, "iox\n")
    assert data == {"profile": profile, "enabled": True}
    assert render(profile, data) == "iox\n"
    assert review(data) == {"cisco-iox-platform-support-and-capacity-review-required"}


def test_projection_follows_the_profiles_consume_data_api():
    projection = Projection("iosxe")
    statement = inspect("iosxe", "iox\n").statements[0]
    assert projection.consume(statement) is True
    assert projection.data() == {"profile": "iosxe", "enabled": True}
    assert projection.data() == {"profile": "iosxe", "enabled": True}


@pytest.mark.parametrize(
    ("profile", "native"),
    [
        ("ios", "iox\n"),
        ("nxos", "iox\n"),
        ("iosxr", "iox\n"),
        ("iosxe", "no iox\n"),
        ("iosxe", "iox extra\n"),
        ("iosxe", "router bgp 65000\n iox\n"),
        ("iosxe", "app-hosting appid LAB-APP\n"),
        ("iosxe_sdwan", ""),
    ],
)
def test_unsupported_profiles_forms_and_application_operations_fail_closed(profile, native):
    with pytest.raises(ConfigError):
        parse(profile, native)


def test_duplicate_or_nested_iox_is_rejected_by_projection():
    projection = Projection("iosxe_sdwan")
    statements = inspect("iosxe_sdwan", "iox\niox\n").statements
    assert projection.consume(statements[0])
    with pytest.raises(ConfigError):
        projection.consume(statements[1])
    nested = inspect("iosxe", "router bgp 65000\n iox\n").statements[1]
    with pytest.raises(ConfigError):
        Projection("iosxe").consume(nested)


@pytest.mark.parametrize(
    "bad",
    [
        {},
        {"profile": [], "enabled": True},
        {"profile": "ios", "enabled": True},
        {"profile": "iosxe", "enabled": False},
        {"profile": "iosxe", "enabled": 1},
        {"profile": "iosxe", "enabled": True, "app": "LAB-APP"},
    ],
)
def test_invalid_intent_fails_closed(bad):
    with pytest.raises(ConfigError):
        validate(bad)


def test_render_rejects_profile_mismatch():
    with pytest.raises(ConfigError):
        render("iosxe_sdwan", {"profile": "iosxe", "enabled": True})


@pytest.mark.parametrize("profile", ["iosxe", "iosxe_sdwan"])
def test_public_enablement_remains_review_only(profile):
    from opennv_rosetta import check_device, translate
    from opennv_rosetta import parse as read

    native = "iox\n"
    obj = read(profile, native)
    assert translate(profile, obj) == native
    issues = check_device(profile, native).candidate.issues
    assert "cisco-iox-platform-support-and-capacity-review-required" in issues
    assert ("managed-release-template-ownership-and-rollback-review-required" in issues) == (
        profile == "iosxe_sdwan"
    )
    with pytest.raises(ConfigError):
        translate("iosxe" if profile == "iosxe_sdwan" else "iosxe_sdwan", obj)
