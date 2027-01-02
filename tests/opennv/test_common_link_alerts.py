"""Port trap and logging overrides must survive independently and stay on their port."""

import json
from itertools import product
from pathlib import Path

import pytest
from yangson.enumerations import ContentType
from yangson.exceptions import YangsonException

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.device_check import check_device
from opennv_rosetta.model import datamodel
from opennv_rosetta.openconfig import to_openconfig

BASE = Path(__file__).parents[2]
PORTS = {
    "ios": "GigabitEthernet0/0",
    "iosxe": "GigabitEthernet0/0/0",
    "iosxe_sdwan": "GigabitEthernet0/0/0",
    "nxos": "Ethernet1/2",
    "eos": "Ethernet2",
}
PREFIX = {"enabled": "", "disabled": "no ", "default": "default "}


@pytest.mark.parametrize("profile,port", PORTS.items())
@pytest.mark.parametrize("snmp,log", tuple(product([None, "disabled", "enabled"], repeat=2)))
def test_each_override_can_be_omitted_or_set_independently(profile, port, snmp, log):
    trap = "snmp trap link-change" if profile == "eos" else "snmp trap link-status"
    event = "logging event port link-status" if profile == "nxos" else "logging event link-status"
    text = f"interface {port}\n description LINK-ALERTS\n"
    row = {"name": port}
    if snmp:
        text += f" {PREFIX[snmp]}{trap}\n"
        row["snmp-link-status"] = snmp
    if log:
        text += f" {PREFIX[log]}{event}\n"
        row["link-status"] = log
    model = parse(profile, text)
    if snmp or log:
        assert model[ROOT]["interface-logging"]["interface"] == [row]
        with pytest.raises(ConfigError):
            to_openconfig(model, platform=profile)
    else:
        assert "interface-logging" not in model[ROOT]
    native = translate(profile, model)
    assert native.splitlines().count(f"interface {port}") == 1
    assert parse(profile, native) == model
    assert sorted(line.strip() for line in native.splitlines() if "link-" in line) == sorted(
        line.strip() for line in text.splitlines() if "link-" in line
    )


@pytest.mark.parametrize("profile,port", PORTS.items())
@pytest.mark.parametrize("kind", ["snmp-link-status", "link-status"])
def test_losing_one_override_in_a_combined_config_is_a_real_difference(profile, port, kind):
    raw = (BASE / f"fixtures/common/{profile}.cfg").read_text()
    model = parse(profile, raw)
    assert model[ROOT]["interface-logging"]["interface"] == [
        {"name": port, "snmp-link-status": "disabled", "link-status": "disabled"}
    ]
    prefix = " no snmp trap " if kind == "snmp-link-status" else " no logging event "
    changed = "".join(line for line in raw.splitlines(True) if not line.startswith(prefix))
    comparison = check_device(profile, raw, readback=changed)
    assert comparison.comparison == "different"
    assert comparison.changed_fields == (f"interface-logging/interface/{kind}",)


def test_ceos_returned_the_requested_commands_for_each_port():
    report = json.loads((BASE / "fixtures/captures/eos/interface-events/trial-1.json").read_bytes())
    assert report["network_mode"] == "none" and report["raw_cli_output_retained"] is False
    assert report["overall_status"] == "passed"
    states = [
        {"snmp-link-status": "disabled", "link-status": "disabled"},
        {"snmp-link-status": "disabled"},
        {"link-status": "disabled"},
    ]
    for i, (case, expected) in enumerate(zip(report["cases"], states, strict=True), 1):
        header, *children = case["readback"]
        assert header == f"interface Ethernet{i}" and case["status"] == "passed"
        raw = header + "\n" + "".join(f" {child}\n" for child in children)
        model = parse("eos", raw)
        assert model[ROOT]["interface-logging"]["interface"] == [
            {"name": f"Ethernet{i}", **expected}
        ]
        assert parse("eos", translate("eos", model)) == model


def test_xr_bundle_override_uses_the_plural_keyword():
    raw = "interface Bundle-Ether10\n no logging events link-status\n"
    model = parse("iosxr", raw)
    assert model[ROOT]["interface-logging"]["interface"] == [
        {"name": "Bundle-Ether10", "link-status": "disabled"}
    ]
    assert " no logging events link-status\n" in translate("iosxr", model)


def test_eos_reset_and_earlier_keyword_are_explicit():
    raw = "interface Ethernet5\n default snmp trap link-status\n no logging event link-status\n"
    model = parse("eos", raw)
    assert model[ROOT]["interface-logging"]["interface"][0] == {
        "name": "Ethernet5",
        "snmp-link-status": "default",
        "eos-trap-keyword": "link-status",
        "link-status": "disabled",
    }
    assert " default snmp trap link-status\n" in translate("eos", model)


@pytest.mark.parametrize(
    "profile,raw",
    [
        ("ios", "no snmp trap link-status"),
        ("ios", "interface GigabitEthernet0/0\n snmp trap link-status\n no snmp trap link-status"),
        ("iosxe", "interface GigabitEthernet1\n no snmp trap link-status permit duplicates"),
        ("nxos", "interface Ethernet1/1\n no snmp trap link-change"),
        ("iosxe_sdwan", "interface GigabitEthernet1\n default snmp trap link-status"),
        ("iosxr", "interface Bundle-Ether1\n no snmp trap link-status"),
        ("eos", "interface Ethernet1\n snmp trap link-status\n no snmp trap link-change"),
        ("eos", "interface Ethernet1\n no snmp trap link-change extra"),
    ],
)
def test_reject_ambiguous_or_unsupported_alerts(profile, raw):
    with pytest.raises(ConfigError):
        parse(profile, raw + "\n")


@pytest.mark.parametrize(
    "fields",
    [
        {},
        {"snmp-link-status": "default"},
        {"snmp-link-status": "disabled", "eos-trap-keyword": "link-status"},
    ],
)
def test_yang_and_renderer_reject_unsafe_edits(fields):
    raw = "interface GigabitEthernet1\n no snmp trap link-status\n"
    model = parse("iosxe", raw)
    model[ROOT]["interface-logging"]["interface"] = [{"name": "GigabitEthernet1", **fields}]
    with pytest.raises(YangsonException):
        datamodel().from_raw(model).validate(ctype=ContentType.config)
    with pytest.raises(ConfigError):
        translate("iosxe", model)
