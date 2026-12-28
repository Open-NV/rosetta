"""Keep the database's JSON type differences visible in typed model comparisons."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate

CAPTURES = Path(__file__).parents[2] / "fixtures/captures/sonic/campaigns"


def replay(campaign, case):
    fixture = json.loads((CAPTURES / campaign / (case + ".json")).read_text())
    native = json.dumps(fixture["expected_config"])
    readback = json.dumps(fixture["sanitized_readback_config"])
    for source in (native, readback):
        model = parse("sonic", source)
        rendered = translate("sonic", model)
        assert json.loads(rendered) == json.loads(source)
        assert parse("sonic", rendered) == model
    result = check_device("sonic", native, readback=readback)
    assert not result.passed_offline_checks
    return parse("sonic", native)[ROOT]["sonic-access"], result, fixture["issues"]


@pytest.mark.parametrize("spelling", ["fields", "example"])
@pytest.mark.parametrize("as_string", [False, True])
def test_exact_database_type_is_preserved_for_each_spelling(spelling, as_string):
    case = "sonic-pac-db-" + spelling + ("-strings" if as_string else "")
    access, report, issues = replay("sonic-relay-pac-8", case)
    port = access["pac-port"][0]
    assert access["system-auth-control"] == ("enable" if spelling == "example" else "true")
    assert port["host-control-mode"] == ("multi_auth" if spelling == "example" else "multi-auth")
    assert port["reauth-period"] == 900 and port["max-users-per-port"] == 4
    assert (
        port["reauth-period-encoding"]
        == port["max-users-per-port-encoding"]
        == ("string" if as_string else "number")
    )
    assert report.comparison == ("identical" if as_string else "different")
    assert bool(issues) != as_string
    assert "sonic-pac-release-and-dialect-unverified" in report.candidate.issues


@pytest.mark.parametrize("suffix", ["global", "learn-action", "disabled"])
def test_move_guard(suffix):
    access, report, issues = replay("sonic-access-36", "sonic-more-mac-move-guard-" + suffix)
    assert not issues and report.comparison == "identical"
    assert access["move-guard"]["enabled"] == (suffix != "disabled")
    assert "sonic-mac-move-enforcement-unverified" in report.candidate.issues


@pytest.mark.parametrize(
    "name,value",
    [
        ("method_list", ["mab", "mab"]),
        ("priority_list", "dot1x"),
        ("method_list", ["unsupported"]),
        ("reauth_period", False),
        ("reauth_period", "01"),
        ("max_users_per_port", 100),
        ("reauth_enable", "yes"),
        ("password_hint", "UNEXPECTED"),
    ],
)
def test_pac_unsupported_values_rejected(name, value):
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps({"PAC_PORT_CONFIG": {"Ethernet4": {name: value}}}))


@pytest.mark.parametrize(
    "name,value",
    [
        ("enabled", True),
        ("action", "DROP"),
        ("threshold", "1000001"),
        ("action_interval", "0"),
        ("detect_interval", "3601"),
        ("detect_interval", 1),
    ],
)
def test_move_guard_invalid_fields_rejected(name, value):
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps({"MAC_MOVE_GUARD": {"GLOBAL": {name: value}}}))


def test_wire_types_and_authentication_order_cannot_be_silently_changed():
    def candidate(order):
        source = {
            "PAC_PORT_CONFIG": {
                "Ethernet4": {"method_list": order, "max_users_per_port": 2, "reauth_period": "450"}
            }
        }
        return parse("sonic", json.dumps(source))

    first = candidate(["dot1x", "mab"])
    second = candidate(["mab", "dot1x"])
    with pytest.raises(ConfigError):
        merge(first, second)
    port = first[ROOT]["sonic-access"]["pac-port"][0]
    assert port["max-users-per-port-encoding"] == "number"
    assert port["reauth-period-encoding"] == "string"
    del port["max-users-per-port-encoding"]
    with pytest.raises(ConfigError):
        validate(first)
