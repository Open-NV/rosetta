"""SONiC PORTCHANNEL LACP and static aggregation fields."""

import json

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate


def native(fields):
    return json.dumps({"PORTCHANNEL": {"PortChannel10": {"admin_status": "up", **fields}}})


@pytest.mark.parametrize("fast_rate", ["true", "false"])
def test_lacp_lag_type_and_fast_rate_round_trip(fast_rate):
    candidate = parse(
        "sonic",
        native({"lag_type": "LACP", "fast_rate": fast_rate, "lacp_key": "auto"}),
    )
    settings = candidate[ROOT]["interfaces"]["interface"][0]["config"]["sonic-portchannel"]
    assert settings == {
        "profile": "sonic",
        "lag-type": "LACP",
        "fast-rate": fast_rate == "true",
        "lacp-key": "auto",
    }
    rendered = json.loads(translate("sonic", candidate))
    assert rendered["PORTCHANNEL"]["PortChannel10"] == {
        "admin_status": "up",
        "lag_type": "LACP",
        "fast_rate": fast_rate,
        "lacp_key": "auto",
    }
    assert parse("sonic", json.dumps(rendered)) == candidate


def test_omitted_fast_rate_stays_omitted():
    candidate = parse("sonic", native({"lag_type": "LACP"}))
    settings = candidate[ROOT]["interfaces"]["interface"][0]["config"]["sonic-portchannel"]
    assert settings == {"profile": "sonic", "lag-type": "LACP"}
    assert (
        "fast_rate" not in json.loads(translate("sonic", candidate))["PORTCHANNEL"]["PortChannel10"]
    )


def test_static_lag_type_round_trip():
    candidate = parse("sonic", native({"lag_type": "STATIC"}))
    settings = candidate[ROOT]["interfaces"]["interface"][0]["config"]["sonic-portchannel"]
    assert settings == {"profile": "sonic", "lag-type": "STATIC"}
    assert (
        json.loads(translate("sonic", candidate))["PORTCHANNEL"]["PortChannel10"]["lag_type"]
        == "STATIC"
    )


@pytest.mark.parametrize(
    "fields",
    [
        {"lag_type": "static"},
        {"lag_type": "LACP", "fast_rate": True},
        {"lag_type": "LACP", "fast_rate": "TRUE"},
        {"lag_type": "LACP", "fast_rate": "0"},
        {"lag_type": 1},
        {"fast_rate": False},
    ],
)
def test_malformed_lag_fields_are_rejected_without_echoing_native_input(fields):
    secret = json.dumps({"PORTCHANNEL": {"PortChannel10": {"admin_status": "up", **fields}}})
    with pytest.raises(ConfigError) as exc:
        parse("sonic", secret)
    assert secret not in str(exc.value)


@pytest.mark.parametrize(
    "fields",
    [
        {"lag_type": "STATIC", "fast_rate": "true"},
        {"lag_type": "STATIC", "fast_rate": "false"},
        {"lag_type": "STATIC", "lacp_key": "auto"},
        {"lag_type": "STATIC", "lacp_key": "100"},
    ],
)
def test_static_rejects_any_lacp_field(fields):
    with pytest.raises(ConfigError):
        parse("sonic", native(fields))


@pytest.mark.parametrize(
    "settings",
    [
        {"profile": "sonic", "lag-type": "STATIC", "fast-rate": False},
        {"profile": "sonic", "lag-type": "STATIC", "lacp-key": "auto"},
        {"profile": "sonic", "lag-type": "LACP", "fast-rate": "false"},
        {"profile": "sonic", "lag-type": "OTHER"},
    ],
)
def test_invalid_model_lag_fields_are_rejected_on_translation(settings):
    candidate = parse("sonic", native({"lag_type": "LACP"}))
    candidate[ROOT]["interfaces"]["interface"][0]["config"]["sonic-portchannel"] = settings
    with pytest.raises(ConfigError):
        translate("sonic", candidate)
