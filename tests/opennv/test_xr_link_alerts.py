"""IOS XR interface link alerts and global SNMP link traps are independent."""

from pathlib import Path

import pytest
from yangson.enumerations import ContentType
from yangson.exceptions import YangsonException

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.device_check import check_device
from opennv_rosetta.model import datamodel
from opennv_rosetta.openconfig import to_openconfig

XR_PORT = "TenGigE0/0/1/0"


@pytest.mark.parametrize(
    "command,state",
    [
        ("notification linkupdown disable", "disabled"),
        ("no notification linkupdown disable", "default"),
    ],
)
def test_xr_physical_interface_override_has_no_ordinary_interface_stub(command, state):
    native = f"snmp-server interface tengige 0/0/1/0\n {command}\n!\n"
    model = parse("iosxr", native)
    assert model[ROOT]["interface-logging"]["interface"] == [
        {"name": XR_PORT, "snmp-link-status": state}
    ]
    assert not model[ROOT].get("interfaces", {}).get("interface")
    output = translate("iosxr", model)
    assert parse("iosxr", output) == model
    assert output == f"snmp-server interface {XR_PORT}\n {command}\n!\n"


@pytest.mark.parametrize("log", [None, "disabled", "enabled"])
def test_xr_snmp_interface_and_bundle_logging_round_trip_independently(log):
    native = "snmp-server interface tengige 0/0/1/0\n notification linkupdown disable\n"
    if log:
        native += "interface Bundle-Ether10\n"
        native += f" {'no ' if log == 'disabled' else ''}logging events link-status\n"
    model = parse("iosxr", native)
    expected = [{"name": XR_PORT, "snmp-link-status": "disabled"}]
    if log:
        expected.insert(0, {"name": "Bundle-Ether10", "link-status": log})
    assert model[ROOT]["interface-logging"]["interface"] == expected
    output = translate("iosxr", model)
    assert parse("iosxr", output) == model
    assert output.count("interface Bundle-Ether10") == (1 if log else 0)


@pytest.mark.parametrize(
    "native,expected",
    [
        (
            "snmp-server traps snmp linkup\n",
            {"family": "snmp", "scope": "selected", "event": ["linkup"]},
        ),
        (
            "no snmp-server traps snmp linkdown\n",
            {"family": "snmp", "scope": "selected", "disabled-event": ["linkdown"]},
        ),
        (
            "snmp-server traps snmp linkup\nno snmp-server traps snmp linkdown\n",
            {
                "family": "snmp",
                "scope": "selected",
                "event": ["linkup"],
                "disabled-event": ["linkdown"],
            },
        ),
        ("snmp-server traps snmp\n", {"family": "snmp", "scope": "all"}),
        ("no snmp-server traps snmp\n", {"family": "snmp", "scope": "none"}),
    ],
)
def test_xr_global_snmp_traps_round_trip(native, expected):
    model = parse("iosxr", native)
    assert model[ROOT]["snmp-notifications"]["notification-group"] == [expected]
    output = translate("iosxr", model)
    assert parse("iosxr", output) == model


@pytest.mark.parametrize(
    "native",
    [
        "interface TenGigE0/0/1/0\n notification linkupdown disable\n",
        "snmp-server interface tengige 0/0/1/0\n notification linkupdown disable extra\n",
        "snmp-server interface tengige 0/0/1/0\n notification linkupdown\n",
        "snmp-server interface tengige 0/0/1/0\n notification linkupdown disable\n notification linkupdown disable\n",
        "snmp-server interface tengige 0/0/1/0\n notification linkupdown disable\nno notification linkupdown disable\n",
        "interface Bundle-Ether10\n logging event link-status\n",
        "interface TenGigE0/0/1/0\n logging events link-status\n",
        "interface Bundle-Ether10\n logging events link-status extra\n",
        "snmp-server traps snmp linkup linkdown\n",
        "snmp-server traps snmp linkup\nno snmp-server traps snmp linkup\n",
        "snmp-server traps snmp linkchange\n",
        "snmp-server interface TenGigE0/0/1/0\n!\n",
        "snmp-server interface subset 5 regular-expression .*\n notification linkupdown disable\n",
        "no snmp-server interface TenGigE0/0/1/0\n",
        "snmp-server interface tengige 0/0/1/0\n notification linkupdown disable\n"
        "snmp-server interface TenGigE0/0/1/0\n no notification linkupdown disable\n",
        "snmp-server traps snmp\nno snmp-server traps snmp linkup\n",
        "snmp-server traps snmp linkup\nno snmp-server traps snmp\n",
        "snmp-server traps snmp\n snmp-server traps snmp linkup\n",
        "snmp-server enable traps snmp linkup\n",
    ],
)
def test_xr_malformed_duplicate_and_wrong_scope_alert_commands_fail_closed(native):
    with pytest.raises(ConfigError):
        parse("iosxr", native)


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "iosxr", "notification-group": [{"family": "snmp", "scope": "selected"}]},
        {
            "profile": "iosxr",
            "notification-group": [{"family": "snmp", "scope": "all", "event": ["linkup"]}],
        },
        {
            "profile": "iosxr",
            "notification-group": [
                {"family": "snmp", "scope": "none", "disabled-event": ["linkdown"]}
            ],
        },
        {
            "profile": "iosxr",
            "notification-group": [
                {"family": "snmp", "scope": "selected", "event": ["linkup", "linkup"]}
            ],
        },
        {
            "profile": "iosxr",
            "notification-group": [{"family": "snmp", "scope": "selected", "event": ["fan"]}],
        },
    ],
)
def test_xr_snmp_alert_typed_schema_rejects_unsafe_rows(data):
    model = {ROOT: {"snmp-notifications": data}}
    with pytest.raises(YangsonException):
        datamodel().from_raw(model).validate(ctype=ContentType.config)
    with pytest.raises(ConfigError):
        translate("iosxr", model)


def test_xr_global_event_drift_is_reported():
    desired = "snmp-server traps snmp linkup\nno snmp-server traps snmp linkdown\n"
    observed = "snmp-server traps snmp linkup\n"
    comparison = check_device("iosxr", desired, readback=observed)
    assert comparison.comparison == "different"
    # The model keeps notification groups ordered, so drift is reported on the list.
    assert comparison.changed_fields == ("snmp-notifications/notification-group",)


@pytest.mark.parametrize(
    "command,leaf", [("no logging", "link-status"), ("no notification", "snmp-link-status")]
)
def test_xr_bundle_can_change_one_setting_without_changing_the_other(command, leaf):
    native = (Path(__file__).parents[2] / "examples/iosxr-link-alerts.cfg").read_text()
    model = parse("iosxr", native)
    assert model[ROOT]["interface-logging"]["interface"] == [
        {"name": "Bundle-Ether10", "snmp-link-status": "default", "link-status": "disabled"},
        {"name": XR_PORT, "snmp-link-status": "disabled"},
    ]
    rendered = translate("iosxr", model)
    assert rendered.splitlines().count("interface Bundle-Ether10") == 1
    assert parse("iosxr", rendered) == model
    result = check_device("iosxr", native, readback=native.replace(command, command[3:]))
    assert result.changed_fields == (f"interface-logging/interface/{leaf}",)
    with pytest.raises(ConfigError):
        to_openconfig(model, platform="iosxr")


def test_xr_does_not_invent_an_explicit_enable_or_a_global_default():
    native = f"snmp-server interface {XR_PORT}\n notification linkupdown disable\n"
    model = parse("iosxr", native)
    model[ROOT]["interface-logging"]["interface"][0]["snmp-link-status"] = "enabled"
    with pytest.raises(YangsonException):
        datamodel().from_raw(model).validate(ctype=ContentType.config)
    with pytest.raises(ConfigError):
        translate("iosxr", model)


def test_xr_remaining_global_events_render_one_event_per_line():
    raw = "".join(
        f"snmp-server traps snmp {event}\n"
        for event in ("authentication", "coldstart", "warmstart")
    )
    assert translate("iosxr", parse("iosxr", raw)) == raw


def test_xr_global_event_order_is_independent_but_polarity_matters():
    lines = [
        "snmp-server traps snmp linkup",
        "snmp-server traps snmp linkdown",
        "no snmp-server traps snmp warmstart",
        "no snmp-server traps snmp coldstart",
    ]
    raw = "\n".join(lines) + "\n"
    reversed_events = "\n".join(reversed(lines)) + "\n"
    assert translate("iosxr", parse("iosxr", raw)) == raw
    assert check_device("iosxr", raw, readback=reversed_events).comparison == "equivalent-model"
    changed = reversed_events.replace("no snmp-server", "snmp-server", 1)
    assert check_device("iosxr", raw, readback=changed).comparison == "different"


def test_xr_ordinary_interface_is_preserved_alongside_snmp_section():
    raw = (
        f"interface {XR_PORT}\n description PARTNER\n!\n"
        "snmp-server interface tengige 0/0/1/0\n notification linkupdown disable\n!\n"
    )
    model = parse("iosxr", raw)
    rendered = translate("iosxr", model)
    assert rendered.splitlines().count(f"interface {XR_PORT}") == 1
    assert f"interface {XR_PORT}\n description PARTNER\n" in rendered
    assert f"snmp-server interface {XR_PORT}\n notification linkupdown disable\n" in rendered
    assert parse("iosxr", rendered) == model
