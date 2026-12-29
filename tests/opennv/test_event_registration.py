"""Offline verification for constrained IOS XR EEM and EOS event declarations."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.event_registration import Projection, render, validate
from opennv_rosetta.native import inspect

ROOT = Path(__file__).parents[2]


def fixture(platform, case_id):
    rows = json.loads((ROOT / f"fixtures/research/{platform}.json").read_text())
    return next(row for row in rows if row["id"] == case_id)


def project(profile, native):
    projection = Projection(profile)
    left = [s for s in inspect(profile, native).statements if not projection.consume(s)]
    return projection.data(), left


@pytest.mark.parametrize(
    ("profile", "case_id"),
    [
        ("iosxr", "iosxr-eem-policy-registration"),
        ("eos", "eos-event-handler-echo-onboot"),
    ],
)
def test_research_registration_examples_project_and_round_trip(profile, case_id):
    sample = fixture(profile, case_id)
    data, residual = project(profile, sample["native"])
    assert residual == []
    rendered = render(profile, data)
    reparsed, residual = project(profile, rendered)
    assert residual == []
    assert reparsed == data
    if profile == "iosxr":
        assert rendered == sample["native"]


def test_xr_user_registration_supports_persist_time_metadata():
    native = "event manager policy link-down.tcl username eem-user persist-time 900 type user\n"
    data, residual = project("iosxr", native)
    assert residual == []
    assert data["eem-policy"] == [
        {"basename": "link-down.tcl", "username": "eem-user", "type": "user", "persist-time": 900}
    ]
    assert render("iosxr", data) == native


def test_xr_user_registration_supports_infinite_authentication_persist_time():
    native = "event manager policy lab.tcl username operator persist-time infinite type user\n"
    data, _ = project("iosxr", native)
    assert data["eem-policy"][0]["persist-time"] == "infinite"
    assert render("iosxr", data) == native


def test_eos_interface_status_trigger_and_delay_round_trip():
    native = (
        "event-handler LINK-ECHO\n"
        " action bash echo LINK_UP\n"
        " trigger on-intf ethernet 4 operstatus\n"
        " delay 60\n"
    )
    data, residual = project("eos", native)
    assert residual == []
    assert data["event-handler"][0]["trigger"] == "interface-operstatus"
    assert data["event-handler"][0]["interface"] == 4
    assert data["event-handler"][0]["delay"] == 60
    assert render("eos", data) == native


def test_multiple_eos_handlers_keep_trigger_and_message_pairings():
    native = (
        "event-handler BOOT-ECHO\n action bash echo BOOTED\n trigger onboot\n"
        "event-handler LINK-ECHO\n action bash echo LINKUP\n"
        " trigger on-intf ethernet 7 operstatus\n delay 12\n"
    )
    data, residual = project("eos", native)
    assert residual == []
    assert [row["name"] for row in data["event-handler"]] == ["BOOT-ECHO", "LINK-ECHO"]
    assert project("eos", render("eos", data))[0] == data


@pytest.mark.parametrize(
    "native",
    [
        "event manager policy ../lab.tcl username operator type user\n",
        "event manager policy dir/lab.tcl username operator type user\n",
        "event manager policy lab.tcl username operator type system\n",
        "event manager policy lab.tcl username operator type user persist-time 60\n",
        "event manager policy lab.tcl username operator persist-time 0 type user\n",
        "event manager policy lab.tcl username operator persist-time 10000000000 type user\n",
        "event manager policy lab.tcl username operator persist-time infinite type user type user\n",
    ],
)
def test_xr_rejects_path_injection_duplicate_or_unsupported_metadata(native):
    with pytest.raises(ConfigError):
        project("iosxr", native)


@pytest.mark.parametrize(
    "action",
    [
        "action bash echo HELLO;reboot",
        "action bash echo HELLO > /mnt/flash/x",
        "action bash echo $(reboot)",
        "action bash echo $USER",
        "action bash echo HELLO WORLD",
        "action bash /mnt/flash/script.sh",
        "action bash python script.py",
        'action bash echo "HELLO"',
        "action bash echo HELLO | mail",
    ],
)
def test_eos_rejects_shell_syntax_scripts_and_extra_arguments(action):
    native = f"event-handler SAFE\n {action}\n trigger onboot\n"
    with pytest.raises(ConfigError):
        project("eos", native)


@pytest.mark.parametrize(
    "native",
    [
        "event-handler ../BAD\n action bash echo SAFE\n trigger onboot\n",
        "event-handler SAFE\n action bash echo SAFE\n trigger on-intf ethernet 0 operstatus\n",
        "event-handler SAFE\n action bash echo SAFE\n trigger on-intf ethernet 10000 operstatus\n",
        "event-handler SAFE\n action bash echo SAFE\n trigger onboot\n delay 86401\n",
        "event-handler SAFE\n action bash echo SAFE\n trigger onboot\n delay 5\n delay 6\n",
        "event-handler SAFE\n action bash echo SAFE\n trigger onboot\n trigger onboot\n",
        "event-handler SAFE\n action bash echo SAFE\n trigger onboot\n action bash echo AGAIN\n",
        "event-handler SAFE\n action bash echo SAFE\n trigger on-startup\n",
        "event-handler SAFE\n action bash echo SAFE\n trigger onboot\n shell /bin/true\n",
    ],
)
def test_eos_rejects_invalid_trigger_duplicate_or_unsupported_settings(native):
    with pytest.raises(ConfigError):
        project("eos", native)


@pytest.mark.parametrize(
    "data",
    [
        {
            "profile": "iosxr",
            "eem-policy": [{"basename": "dir/x.tcl", "username": "user", "type": "user"}],
        },
        {
            "profile": "iosxr",
            "eem-policy": [{"basename": "x.tcl", "username": "user", "type": "system"}],
        },
        {
            "profile": "iosxr",
            "eem-policy": [
                {"basename": "x.tcl", "username": "user", "type": "user", "script": "puts hi"}
            ],
        },
        {
            "profile": "eos",
            "event-handler": [
                {"name": "SAFE", "action": "bash", "message": "$(x)", "trigger": "onboot"}
            ],
        },
        {
            "profile": "eos",
            "event-handler": [
                {
                    "name": "SAFE",
                    "action": "echo",
                    "message": "OK",
                    "trigger": "interface-operstatus",
                }
            ],
        },
        {
            "profile": "eos",
            "event-handler": [
                {
                    "name": "SAFE",
                    "action": "echo",
                    "message": "OK",
                    "trigger": "onboot",
                    "interface": 2,
                }
            ],
        },
        {
            "profile": "eos",
            "event-handler": [
                {
                    "name": "SAFE",
                    "action": "echo",
                    "message": "OK",
                    "trigger": "onboot",
                    "delay": True,
                }
            ],
        },
    ],
)
def test_malformed_injected_models_reject(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_wrong_profile_and_empty_projection_reject_or_return_none():
    assert project("eos", "hostname SWITCH\n")[0] is None
    with pytest.raises(ConfigError):
        Projection("iosxe")
    with pytest.raises(ConfigError):
        render(
            "eos",
            {
                "profile": "iosxr",
                "eem-policy": [{"basename": "x.tcl", "username": "user", "type": "user"}],
            },
        )
