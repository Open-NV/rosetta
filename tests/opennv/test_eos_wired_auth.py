"""Replay wired cEOS selected-line trials and distinguish platform-specific access states."""

import json
from pathlib import Path

import pytest

from lab.eos.campaign.run import filter_readback, get_case_set
from lab.eos.campaign.validate_report import validate_report
from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate

REPORT = Path(__file__).parents[2] / "fixtures/captures/eos/wired-auth/trial-1.json"
PLAN, CASES, MARKERS = get_case_set("eos-wired-auth-v1")
OBSERVED = json.loads(REPORT.read_text())
EXPECTED = [
    {"host-mode": "single-host", "quiet-period": 23, "tx-period": 11},
    {"host-mode": "multi-host-authenticated", "idle-host": 300},
    {"authentication-periodic": True, "reauthenticate": 21600},
    {"authentication-periodic": True, "reauthenticate": "server"},
    {"mab": True},
    {"mab": True, "mab-always": True},
]


def test_plan_is_bound_to_isolated_physical_interfaces():
    assert OBSERVED["case_set_id"] == PLAN
    assert OBSERVED["network_mode"] == "none" and not OBSERVED["raw_cli_output_retained"]
    assert len(CASES) == len(validate_report(REPORT)) == len(EXPECTED) == 6
    assert "dot1x system-auth-control" in MARKERS
    for index, case in enumerate(CASES, 2):
        assert case["expected"][1] == f"interface Ethernet{index}"
        assert [step["command"] for step in case["steps"]] == [
            "configure",
            *[s.strip() for s in case["expected"]],
        ]
        assert all(c["status"] == "accepted" for c in OBSERVED["cases"][index - 2]["commands"])


def text(lines):
    return "\n".join(lines) + "\n"


@pytest.mark.parametrize("index", range(6), ids=[c["id"] for c in CASES])
def test_eos_exact_observed_rules_and_field_values(index):
    expected = CASES[index]["expected"]
    observed = OBSERVED["cases"][index]
    assert observed["status"] == "passed" and not observed["missing"]
    native = text(expected)
    captured = text(observed["readback"])
    assert filter_readback(captured, expected) == (observed["readback"], [])
    moved = captured.replace(expected[1], "interface Ethernet99")
    assert filter_readback(moved, expected)[0] == ["dot1x system-auth-control"]
    model = parse("eos", native)
    config = model[ROOT]["interfaces"]["interface"][0]["config"]["dot1x"]
    assert config == {
        "profile": "eos",
        "pae": "authenticator",
        "port-control": "auto",
        **EXPECTED[index],
    }
    assert parse("eos", captured) == model == parse("eos", translate("eos", model))
    result = check_device("eos", native, readback=captured)
    assert result.comparison == "equivalent-model"
    assert not result.passed_offline_checks
    assert {e.code for e in result.candidate.unresolved} == {"dot1x-radius-server"}
    with pytest.raises(ConfigError):
        translate("nxos", model)


BASE = "dot1x system-auth-control\ninterface Ethernet2\n   dot1x pae authenticator\n   dot1x port-control auto\n"


@pytest.mark.parametrize(
    "control,lo,hi",
    [
        ("tx-period", 1, 65535),
        ("quiet-period", 1, 65535),
        ("reauth-period", 1, 65535),
        ("idle-host", 10, 65535),
    ],
)
def test_timer_numeric_ranges_and_spelling(control, lo, hi):
    prefix = BASE + "   dot1x timeout " + control + " "
    suffix = " seconds" if control == "idle-host" else ""
    for value in (lo, hi):
        native = prefix + str(value) + suffix + "\n"
        model = parse("eos", native)
        assert native.splitlines()[-1].strip() in translate("eos", model)
    for value in (lo - 1, hi + 1, "01", "-1", "2s", "3" * 5000):
        with pytest.raises(ConfigError):
            parse("eos", prefix + str(value) + suffix)


@pytest.mark.parametrize(
    "command",
    [
        "dot1x timeout idle-host 20",
        "dot1x timeout tx-period 15 seconds",
        "dot1x timeout reauth-period server extra",
        "dot1x host-mode multi-auth",
        "dot1x host-mode multi-domain",
        "dot1x host-mode multi-host-authenticated",
        "authentication priority mab",
        "dot1x mac based authentication delay 60 seconds",
        "dot1x reauthentication\n   dot1x reauthentication",
        "dot1x mac based authentication always\n   dot1x mac based authentication",
    ],
)
def test_malformed_and_cross_profile_controls_rejected(command):
    with pytest.raises(ConfigError):
        parse("eos", BASE + "   " + command)


def test_concurrent_mac_authentication_requires_both_methods():
    model = parse("eos", BASE + "   dot1x mac based authentication always")
    cfg = model[ROOT]["interfaces"]["interface"][0]["config"]["dot1x"]
    del cfg["mab"]
    with pytest.raises(ConfigError):
        validate(model)
