"""Focused tests for the Cisco 8000 IOS XR standalone MAB projection."""

import copy

import pytest

from opennv_rosetta import parse, translate
from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.xr_mab import Projection, render, validate

SOURCE = "https://www.cisco.com/c/en/us/td/docs/iosxr/cisco8000/system-security/configuration-guide/system-security-config-cisco8000/802-1x-and-mac-based-port-authentication/port-based-authentication-methods.html"
SYNTHETIC_CASE = (
    "aaa authentication dot1x default group radius\n"
    "dot1x profile LAB-MAB\n"
    " mab\n"
    " authenticator\n"
    "  timer reauth-time 3600\n"
    "  timer mab-retry-time 60\n"
    "  host-mode single-host\n"
    "  server dead action auth-retry\n"
    "!\n"
    "interface HundredGigE0/0/0/2\n"
    " dot1x profile LAB-MAB\n"
)


def project(text):
    view = Projection("iosxr")
    for statement in inspect("iosxr", text).statements:
        view.consume(statement)
    return view.data()


def test_documented_synthetic_mab_case_projects_without_radius_secrets():
    assert SOURCE.startswith("https://www.cisco.com/")
    data = project(SYNTHETIC_CASE)
    assert data == {
        "profile": "iosxr",
        "aaa-method": "radius",
        "dot1x-profile": [
            {
                "name": "LAB-MAB",
                "mab": True,
                "authenticator": {
                    "reauth-time": 3600,
                    "mab-retry-time": 60,
                    "host-mode": "single-host",
                    "server-dead-action": "auth-retry",
                },
                "interface": ["HundredGigE0/0/0/2"],
            }
        ],
    }
    output = render("iosxr", data)
    assert project(output) == data
    assert "radius-server" not in output
    assert "key " not in output


def test_profile_and_interface_commands_keep_separate_native_scopes():
    data = project(
        "aaa authentication dot1x default group radius\n"
        "dot1x profile EDGE-MAB\n mab\n authenticator\n"
        "  timer reauth-time 60\n  timer mab-retry-time 300\n"
        "  host-mode multi-auth\n  server dead action auth-retry\n"
        "interface GigabitEthernet 0/0/0/1\n dot1x profile EDGE-MAB\n"
    )
    assert data["dot1x-profile"][0]["interface"] == ["GigabitEthernet0/0/0/1"]
    assert project(render("iosxr", data)) == data


def test_shared_parser_and_renderer_preserve_typed_mab_subtree():
    candidate = parse("iosxr", SYNTHETIC_CASE)
    assert "xr-mab" in candidate["opennv-rosetta:device"]
    rendered = translate("iosxr", candidate)
    assert "aaa authentication dot1x default group radius" in rendered
    assert "interface HundredGigE0/0/0/2\n dot1x profile LAB-MAB" in rendered
    assert parse("iosxr", rendered) == candidate


@pytest.mark.parametrize(
    "text",
    [
        "aaa authentication dot1x default group local\n",
        "aaa authentication dot1x test group radius\n",
        "dot1x profile EDGE\n mab\n",
        "dot1x profile EDGE\n authenticator\n  timer mab-retry-time 30\n",
        "dot1x profile EDGE\n authenticator\n  timer reauth-time 59\n",
        "dot1x profile EDGE\n authenticator\n  host-mode multi-host\n",
        "dot1x profile EDGE\n authenticator\n  server dead action auth-fail\n",
        "aaa authentication dot1x default group radius\n"
        "dot1x profile EDGE\n mab\n authenticator\n"
        "  timer reauth-time 3600\n  timer mab-retry-time 60\n"
        "  host-mode single-host\n  server dead action auth-retry\n"
        "interface Bundle-Ether1\n dot1x profile EDGE\n",
    ],
)
def test_unsupported_or_incomplete_native_fails_closed(text):
    with pytest.raises(ConfigError):
        project(text)


def test_duplicate_declarations_and_settings_fail_closed():
    with pytest.raises(ConfigError):
        project("aaa authentication dot1x default group radius\n" * 2)
    with pytest.raises(ConfigError):
        project("dot1x profile EDGE\n dot1x profile EDGE\n")
    with pytest.raises(ConfigError):
        project("dot1x profile EDGE\n mab\n mab\n")


def test_authentication_default_is_required_and_cross_profile_render_is_rejected():
    with pytest.raises(ConfigError):
        project(
            "dot1x profile EDGE\n mab\n authenticator\n"
            "  timer reauth-time 60\n  timer mab-retry-time 60\n"
            "  host-mode single-host\n  server dead action auth-retry\n"
            "interface GigabitEthernet0/0/0/1\n dot1x profile EDGE\n"
        )
    data = project(SYNTHETIC_CASE)
    with pytest.raises(ConfigError):
        render("iosxe", data)


def test_typed_validation_rejects_bad_models_and_duplicate_bindings():
    data = project(SYNTHETIC_CASE)
    bad = copy.deepcopy(data)
    bad["dot1x-profile"][0]["authenticator"]["mab-retry-time"] = True
    with pytest.raises(ConfigError):
        validate(bad)
    bad = copy.deepcopy(data)
    bad["dot1x-profile"].append(bad["dot1x-profile"][0])
    with pytest.raises(ConfigError):
        validate(bad)
    bad = copy.deepcopy(data)
    bad["dot1x-profile"].append(
        {
            "name": "SECOND",
            "mab": True,
            "authenticator": {
                "reauth-time": 3600,
                "mab-retry-time": 60,
                "host-mode": "single-host",
                "server-dead-action": "auth-retry",
            },
            "interface": ["HundredGigE0/0/0/2"],
        }
    )
    with pytest.raises(ConfigError):
        validate(bad)
