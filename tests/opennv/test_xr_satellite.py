"""ASR 9000 host-side nV projections are hardware candidates only."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.model import merge, validate
from opennv_rosetta.xr_satellite import validate as validate_satellite

CASES = {
    row["id"].removeprefix("iosxr-asr9k-nv-8011-"): row["native"]
    for row in json.loads((Path(__file__).parents[2] / "fixtures/hardware/iosxr.json").read_text())
    if row["id"].startswith("iosxr-asr9k-nv-8011-")
}
ONE = CASES["4g24y"]
TWO = CASES["32y"]
DUAL = CASES["dual"]
HOST = "HundredGigE0/0/0/4"
TYPE = "8011-4G24Y4H-I"
SERIAL = "LAB00000001"
LOW_32Y_MODE_ISSUE = "xr-satellite-32y-ports-4-11-require-3x100-40x10-review-required"


@pytest.mark.parametrize("name", ["4g24y", "32y", "dual"])
def test_satellite_host_cases_stay_separate_from_nexus_and_instant_access(name):
    native = CASES[name]
    candidate = parse("iosxr", native)
    model = candidate[ROOT]
    assert set(model) == {"interfaces", "xr-satellite"}
    payload = model["xr-satellite"]
    assert len(payload["satellite"]) == len(payload["fabric-link"]) == (2 if name == "dual" else 1)
    assert payload["profile"] == "iosxr"
    ids = {row["id"] for row in payload["satellite"]}
    assert {link["satellite-id"] for link in payload["fabric-link"]} == ids
    rendered = translate("iosxr", candidate)
    assert parse("iosxr", rendered) == candidate
    report = check_device("iosxr", native, readback=rendered)
    assert report.comparison in {"identical", "equivalent-model"}
    assert not report.passed_offline_checks
    assert (
        "xr-satellite-host-icl-remote-ports-and-recovery-review-required" in report.candidate.issues
    )
    for profile in ("ios", "iosxe", "iosxe_sdwan", "nxos", "eos", "sonic", "vyos"):
        with pytest.raises(ConfigError):
            translate(profile, candidate)
        with pytest.raises(ConfigError):
            parse(profile, native)


def test_reordered_host_sections_and_remote_port_ownership():
    core, ports = DUAL.split("interface ", 1)
    candidate = parse("iosxr", "interface " + ports + core)
    assert candidate == parse("iosxr", DUAL)
    data = candidate[ROOT]["xr-satellite"]
    assert data["satellite"][0] == {"id": 100, "type": TYPE, "serial-number": SERIAL}
    assert data["fabric-link"] == [
        {"name": "HundredGigE0/0/0/0", "satellite-id": 200, "remote-port": "0/0/18"},
        {"name": HOST, "satellite-id": 100, "remote-port": "0/0/6"},
    ]
    same_remote_number = DUAL.replace("TenGigE 0/0/18", "TenGigE 0/0/6")
    assert parse("iosxr", same_remote_number) != candidate
    assert check_device("iosxr", DUAL, readback=same_remote_number).comparison == "different"


@pytest.mark.parametrize(
    "text,original,limit",
    [(ONE, "0/0/6", 4), (ONE, "0/0/6", 27), (TWO, "0/0/18", 4), (TWO, "0/0/18", 43)],
)
def test_numbering_is_only_a_physical_limit(text, original, limit):
    native = text.replace("TenGigE " + original, f"TenGigE 0/0/{limit}")
    model = parse("iosxr", native)
    assert parse("iosxr", translate("iosxr", model)) == model
    assert not check_device("iosxr", native).passed_offline_checks


@pytest.mark.parametrize(
    "native,port,requires_mode_review",
    [
        (TWO, 11, True),
        (TWO, 12, False),
        (ONE, 4, False),
        (ONE, 11, False),
    ],
)
def test_32y_low_tengige_ports_require_port_mode_review(native, port, requires_mode_review):
    original = "0/0/18" if native == TWO else "0/0/6"
    candidate = native.replace(f"TenGigE {original}", f"TenGigE 0/0/{port}")
    report = check_device("iosxr", candidate)
    assert (LOW_32Y_MODE_ISSUE in report.candidate.issues) is requires_mode_review


def test_dual_satellite_low_32y_port_gets_mode_review_only_for_32y_binding():
    report = check_device("iosxr", DUAL)
    assert LOW_32Y_MODE_ISSUE not in report.candidate.issues
    low_32y = DUAL.replace("TenGigE 0/0/18", "TenGigE 0/0/11")
    report = check_device("iosxr", low_32y)
    assert LOW_32Y_MODE_ISSUE in report.candidate.issues


@pytest.mark.parametrize("value", ["100", "65534"])
def test_satellite_id_limits(value):
    text = ONE.replace("satellite 100", f"satellite {value}")
    model = parse("iosxr", text)
    assert model[ROOT]["xr-satellite"]["fabric-link"][0]["satellite-id"] == int(value)


@pytest.mark.parametrize(
    "bad",
    [
        ONE.replace("satellite 100", "satellite 99"),
        ONE.replace("satellite 100", "satellite 65535"),
        ONE.replace("satellite 100", "satellite 0100"),
        ONE.replace("link satellite 100", "link satellite 102"),
        ONE.replace(" satellite 100\n", " satellite 100\n satellite 100\n", 1),
        ONE.replace("  type " + TYPE + "\n", ""),
        ONE.replace("  serial-number " + SERIAL + "\n", ""),
        ONE.replace("  type " + TYPE, "  type " + TYPE + "\n  type " + TYPE),
        ONE.replace(SERIAL, "LAB-001"),
        ONE.replace(TYPE, "8011-unknown"),
        ONE.replace(HOST, "HundredGigE0/0/0/04"),
        ONE.replace(HOST, "GigabitEthernet0/0/0/4"),
        ONE.replace("TenGigE 0/0/6", "TenGigE 0/0/28"),
        TWO.replace("TenGigE 0/0/18", "TenGigE 0/0/44"),
        TWO.replace("TenGigE 0/0/18", "TenGigE 0/0/3"),
        ONE.replace("TenGigE 0/0/6", "TenGigE 0/0/06"),
        ONE.replace("TenGigE 0/0/6", "TenGigE 0/0/6-9"),
        ONE.replace("   remote-ports TenGigE 0/0/6\n", ""),
        ONE.replace("   remote-ports", "  remote-ports"),
        ONE.replace(HOST, HOST + "\n ipv4 address 192.0.2.1 255.255.255.252"),
        ONE.replace(HOST, HOST + "\n bundle id 100 mode active"),
        ONE.split("interface ")[0],
        "interface " + ONE.split("interface ")[1],
        DUAL.replace("LAB00000002", SERIAL),
        DUAL.replace("link satellite 200", "link satellite 100"),
        DUAL.replace(HOST, "HundredGigE0/0/0/0"),
    ],
)
def test_incomplete_mixed_or_duplicate_config_fails_closed(bad):
    with pytest.raises(ConfigError):
        parse("iosxr", bad)


def test_long_decimal_fields_do_not_escape_as_integer_conversion_errors():
    for value in ("link satellite 100", "TenGigE 0/0/6"):
        with pytest.raises(ConfigError):
            parse("iosxr", ONE.replace(value, value + "0" * 5000))


def test_satellite_identifier_or_serial_change_requires_review():
    base = parse("iosxr", ONE)
    update = parse("iosxr", ONE.replace(SERIAL, "LAB00000003"))
    with pytest.raises(ConfigError):
        merge(update, base)
    assert merge(base, base) == base
    update[ROOT]["xr-satellite"]["satellite"][0]["id"] = True
    with pytest.raises(ConfigError):
        validate_satellite(update[ROOT]["xr-satellite"])
    with pytest.raises(ConfigError):
        validate(update)
