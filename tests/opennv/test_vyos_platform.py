"""Strict synthetic coverage for small, secret-free VyOS platform settings."""

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.vyos_platform import Projection, render, validate


def project(text):
    projection = Projection("vyos")
    for stmt in inspect("vyos", text).statements:
        assert projection.consume(stmt)
    return projection.data()


def test_update_check_https_rest_strict_and_container_log_driver_round_trip():
    native = "\n".join(
        [
            "set system update-check auto-check",
            "set system update-check url https://updates.example.net/vyos/version.json",
            "set service https api rest",
            "set service https api rest strict",
            "set container name telemetry-1 log-driver journald",
            "set container name probe log-driver none",
        ]
    )
    data = project(native)
    assert data == {
        "profile": "vyos",
        "update-check": {
            "auto-check": True,
            "url": "https://updates.example.net/vyos/version.json",
        },
        "https-api": {"rest": True, "strict": True},
        "container": [
            {"name": "probe", "log-driver": "none"},
            {"name": "telemetry-1", "log-driver": "journald"},
        ],
    }
    assert render("vyos", data) == "\n".join(
        [
            "set system update-check auto-check",
            "set system update-check url https://updates.example.net/vyos/version.json",
            "set service https api rest",
            "set service https api rest strict",
            "set container name probe log-driver none",
            "set container name telemetry-1 log-driver journald",
            "",
        ]
    )


@pytest.mark.parametrize(
    "command",
    [
        "set system update-check auto-check yes",
        "set system update-check url http://updates.example.net/version.json",
        "set system update-check url https://bad_host.example/version.json",
        "set system update-check url https://updates.example.net:70000/version.json",
        "set system update-check url https://user:password@updates.example.net/version.json",
        "set system update-check url https://updates.example.net/version.json?token=secret",
        "set system update-check url https://updates.example.net/version.json#fragment",
        "set service https api keys id example key SuperSecret",
        "set service https api graphql introspection",
        "set service https api rest debug",
        "set container name telemetry_1 log-driver journald",
        "set container name telemetry log-driver json-file",
        "set container name telemetry image example/telemetry:latest",
        "set container name telemetry environment API_KEY value SuperSecret",
    ],
)
def test_unsupported_or_secret_paths_fail_closed_without_echoing_values(command):
    with pytest.raises(ConfigError) as error:
        project(command)
    assert "SuperSecret" not in str(error.value)
    assert "password" not in str(error.value)


def test_rest_strict_child_preserves_implicit_parent_and_only_vyos_profile_is_accepted():
    command = "set service https api rest strict\n"
    assert render("vyos", project(command)) == command
    with pytest.raises(ConfigError):
        validate({"profile": "vyos", "https-api": {"strict": False}})
    with pytest.raises(ConfigError):
        Projection("iosxe")
    with pytest.raises(ConfigError):
        render("iosxe", {"profile": "vyos", "https-api": {"rest": True}})


def test_repeated_container_names_and_duplicate_commands_are_rejected():
    with pytest.raises(ConfigError):
        project(
            "\n".join(
                [
                    "set container name exporter log-driver journald",
                    "set container name exporter log-driver none",
                ]
            )
        )
    with pytest.raises(ConfigError):
        project(
            "\n".join(
                [
                    "set service https api rest",
                    "set service https api rest",
                ]
            )
        )


def test_container_setting_does_not_define_an_image_or_start_action():
    native = "set container name logger log-driver k8s-file"
    data = project(native)
    assert set(data["container"][0]) == {"name", "log-driver"}
    assert render("vyos", data) == native + "\n"


@pytest.mark.parametrize(
    "url",
    [
        "https://[2001:db8::1]trailing/updates.json",
        "https://[::1]:0/updates.json",
        "https://example.invalid:/version.json",
        "https://example.invalid/../version.json",
        "https://example.invalid/./version.json",
        "https://api.example.invalid/path%20with%20spaces",
        "https://example.invalid/version?channel=rolling",
        "https://example.invalid/#secret",
        "https://example.invalid//../",
    ],
)
def test_update_source_rejects_invalid_or_ambiguous_destinations(url):
    with pytest.raises(ConfigError):
        validate({"profile": "vyos", "update-check": {"url": url}})


def test_combined_vyos_platform_config_still_requires_prerequisites():
    from opennv_rosetta import check_device, parse, translate

    source = (
        "set system update-check auto-check\n"
        "set service https api rest strict\n"
        "set container name lab-placeholder log-driver none\n"
    )
    obj = parse("vyos", source)
    result = check_device("vyos", source)
    assert translate("vyos", obj) == source
    assert result.candidate.round_trip
    assert {
        "vyos-api-access-and-credentials-review-required",
        "vyos-container-image-and-runtime-review-required",
        "vyos-update-source-and-egress-review-required",
    } <= set(result.candidate.issues)
