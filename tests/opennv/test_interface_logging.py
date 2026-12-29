"""Focused, offline tests for interface link-status logging variants."""

import pytest

from opennv_rosetta import ConfigError, check_device, parse, translate
from opennv_rosetta.interface_logging import (
    Projection,
    interface_lines,
    interface_names,
    project,
    render,
    render_definitions,
    validate,
)


def test_ios_interface_enable_and_no_forms_are_scoped_and_round_trip():
    source = (
        "interface GigabitEthernet0/0\n"
        " logging event link-status\n"
        "!\n"
        "interface GigabitEthernet0/1\n"
        " no logging event link-status\n"
    )
    data = project("ios", source)
    assert data == {
        "profile": "ios",
        "global-event": [],
        "interface": [
            {"name": "GigabitEthernet0/0", "link-status": "enabled"},
            {"name": "GigabitEthernet0/1", "link-status": "disabled"},
        ],
    }
    assert project("ios", render("ios", data)) == data


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_ios_global_boot_and_default_are_distinct_and_negatable(profile):
    source = "logging event link-status default\nno logging event link-status boot\n"
    data = project(profile, source)
    assert data == {
        "profile": profile,
        "global-event": [
            {"mode": "default", "state": "enabled"},
            {"mode": "boot", "state": "disabled"},
        ],
        "interface": [],
    }
    assert project(profile, render(profile, data)) == data


def test_eos_global_enable_no_and_default_forms_are_distinct():
    enabled = project("eos", "logging event link-status global\n")
    disabled = project("eos", "no logging event link-status global\n")
    defaulted = project("eos", "default logging event link-status global\n")
    assert enabled["global-event"] == [{"mode": "global", "state": "enabled"}]
    assert disabled["global-event"] == [{"mode": "global", "state": "disabled"}]
    assert defaulted["global-event"] == [{"mode": "global", "state": "default"}]
    for data in (enabled, disabled, defaulted):
        assert project("eos", render("eos", data)) == data


def test_eos_interface_enable_and_no_forms_are_separate_from_global_control():
    source = (
        "no logging event link-status global\n"
        "interface Ethernet7\n"
        " logging event link-status\n"
        "!\n"
        "interface Ethernet8\n"
        " no logging event link-status\n"
    )
    data = project("eos", source)
    assert data["global-event"] == [{"mode": "global", "state": "disabled"}]
    assert data["interface"] == [
        {"name": "Ethernet7", "link-status": "enabled"},
        {"name": "Ethernet8", "link-status": "disabled"},
    ]
    assert project("eos", render("eos", data)) == data


def test_nxos_interface_default_is_preserved_separately_from_enabled_and_disabled():
    source = (
        "interface Ethernet1/1\n"
        " logging event port link-status\n"
        "!\n"
        "interface Ethernet1/2\n"
        " logging event port link-status default\n"
        "!\n"
        "interface Ethernet1/3\n"
        " no logging event port link-status\n"
    )
    data = project("nxos", source)
    assert [row["link-status"] for row in data["interface"]] == [
        "enabled",
        "default",
        "disabled",
    ]
    assert project("nxos", render("nxos", data)) == data


def test_nxos_global_enable_and_default_variants_keep_separate_modes():
    data = project("nxos", "logging event link-status enable\nlogging event link-status default\n")
    assert data["global-event"] == [
        {"mode": "enable", "state": "enabled"},
        {"mode": "default", "state": "enabled"},
    ]
    assert project("nxos", render("nxos", data)) == data


def test_embedded_helpers_separate_global_and_interface_commands():
    data = project(
        "eos",
        "logging event link-status global\ninterface Ethernet7\n logging event link-status\n",
    )
    assert render_definitions("eos", data) == "logging event link-status global\n"
    assert interface_names(data) == ["Ethernet7"]
    assert interface_lines("eos", "Ethernet7", data) == ["logging event link-status"]
    assert interface_lines("eos", "Ethernet8", data) == []


@pytest.mark.parametrize("profile", ["ios", "iosxe", "eos", "nxos"])
def test_public_parse_translate_round_trip_combines_global_and_interface(profile):
    if profile in {"ios", "iosxe"}:
        global_line = "logging event link-status boot"
        interface_line = "no logging event link-status"
        interface_name = "GigabitEthernet1/0/1"
    elif profile == "eos":
        global_line = "logging event link-status global"
        interface_line = "logging event link-status"
        interface_name = "Ethernet7"
    else:
        global_line = "logging event link-status enable"
        interface_line = "logging event port link-status default"
        interface_name = "Ethernet1/1"
    source = (
        f"{global_line}\n"
        f"interface {interface_name}\n"
        " description monitored uplink\n"
        f" {interface_line}\n"
    )

    model = parse(profile, source)
    typed = model["opennv-rosetta:device"]["interface-logging"]
    assert typed["profile"] == profile
    assert len(typed["global-event"]) == 1
    assert typed["interface"] == [
        {
            "name": interface_name,
            "link-status": "disabled"
            if profile in {"ios", "iosxe"}
            else ("default" if profile == "nxos" else "enabled"),
        }
    ]

    rendered = translate(profile, model)
    assert rendered.count(f"interface {interface_name}\n") == 1
    assert " description monitored uplink\n" in rendered
    assert f" {interface_line}\n" in rendered
    assert parse(profile, rendered) == model

    result = check_device(profile, source, readback=rendered)
    assert result.comparison == "equivalent-model"
    assert result.candidate.round_trip
    assert "link-status-defaults-and-event-delivery-review-required" in result.candidate.issues


def test_public_translate_rejects_cross_profile_interface_logging():
    model = parse("eos", "interface Ethernet7\n logging event link-status\n")
    with pytest.raises(ConfigError, match="cannot change platforms"):
        translate("ios", model)


@pytest.mark.parametrize(
    ("profile", "data"),
    [
        (
            "ios",
            {
                "profile": "ios",
                "global-event": [{"mode": "global", "state": "enabled"}],
                "interface": [],
            },
        ),
        (
            "ios",
            {
                "profile": "ios",
                "global-event": [],
                "interface": [{"name": "Ethernet1", "link-status": "default"}],
            },
        ),
        (
            "nxos",
            {
                "profile": "nxos",
                "global-event": [{"mode": "boot", "state": "enabled"}],
                "interface": [],
            },
        ),
        (
            "eos",
            {
                "profile": "eos",
                "global-event": [{"mode": "boot", "state": "enabled"}],
                "interface": [],
            },
        ),
        (
            "nxos",
            {
                "profile": "nxos",
                "global-event": [],
                "interface": [
                    {"name": "Ethernet1/1", "link-status": "enabled"},
                    {"name": "Ethernet1/1", "link-status": "disabled"},
                ],
            },
        ),
    ],
)
def test_typed_profile_modes_and_duplicate_interface_rows_fail(profile, data):
    with pytest.raises(ConfigError):
        validate(data)


def test_nxos_port_command_is_rejected_under_other_profiles():
    for profile in ("ios", "iosxe", "eos"):
        with pytest.raises(ConfigError, match="NX-OS port"):
            project(profile, "interface Ethernet1/1\n logging event port link-status\n")


@pytest.mark.parametrize(
    ("profile", "source"),
    [
        ("ios", "interface Loopback0\n logging event link-status\n"),
        ("ios", "interface GigabitEthernet0/0\n logging event link-status extra\n"),
        (
            "ios",
            "interface GigabitEthernet0/0\n logging event link-status\n no logging event link-status\n",
        ),
        ("iosxe", "interface GigabitEthernet0/0\n logging event link-status global\n"),
        ("eos", "interface Ethernet1\n logging event link-status global\n"),
        ("eos", "logging event link-status\n"),
        ("nxos", "interface Ethernet1/1\n no logging event port link-status default\n"),
        ("nxos", "interface Ethernet1/1\n logging event link-status enable\n"),
        ("nxos", "logging event port link-status\n"),
    ],
)
def test_unsupported_scope_syntax_and_conflicts_fail_closed(profile, source):
    with pytest.raises(ConfigError):
        project(profile, source)


@pytest.mark.parametrize(
    "data",
    [
        {
            "profile": "ios",
            "global-event": [{"mode": "global", "state": "enabled"}],
            "interface": [],
        },
        {
            "profile": "nxos",
            "global-event": [],
            "interface": [{"name": "Ethernet1/1", "link-status": "unknown"}],
        },
        {
            "profile": "ios",
            "global-event": [],
            "interface": [{"name": "Loopback0", "link-status": "enabled"}],
        },
        {"profile": "ios", "global-event": [{"mode": "default", "state": True}], "interface": []},
        {"profile": "ios", "global-event": [], "interface": []},
    ],
)
def test_malformed_or_cross_profile_data_is_rejected(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_unrelated_commands_are_not_projected():
    projection = Projection("ios")
    assert project("ios", "hostname lab\nlogging buffered 10000\n") is None
    assert projection.data() is None


def test_eos_explicit_interface_reset_appears_in_the_trial_three_plan():
    from lab.eos.fdb import probe

    path = probe.PHASES["ordinary"][1]
    assert path == ("interface Ethernet7", "default logging event link-status")
    source = f"{path[0]}\n {path[1]}\n"
    model = parse("eos", source)
    rendered = translate("eos", model)
    assert path[1] in rendered
    assert parse("eos", rendered) == model
    for other in ("ios", "iosxe", "nxos"):
        with pytest.raises(ConfigError):
            parse(other, source)
