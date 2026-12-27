import json

import pytest

from opennv_rosetta import parse as public_parse
from opennv_rosetta import translate
from opennv_rosetta.model import ROOT, ConfigError
from opennv_rosetta.sonic_services import (
    Policer,
    SonicServicesConfig,
    from_candidate,
    parse,
    render,
    to_candidate,
    validate,
)


def test_parse_translate_and_render_preserves_unowned_metadata():
    native = {
        "POLICER": {
            "LAB_BYTES": {
                "meter_type": "bytes",
                "mode": "sr_tcm",
                "cir": "1000000",
                "cbs": "1000000",
                "color": "blind",
                "green_packet_action": "forward",
                "yellow_packet_action": "drop",
                "red_packet_action": "drop",
            }
        },
        "REST_SERVER": {"default": {"port": "8443"}},
        "DEVICE_METADATA": {"localhost": {"hostname": "switch-a", "timezone": "Etc/UTC"}},
        "NTP_SERVER": {"192.0.2.10": {"iburst": "true"}},
    }
    config = parse(json.dumps(native))
    assert config == SonicServicesConfig(
        policers=(
            Policer(
                "LAB_BYTES",
                "bytes",
                "sr_tcm",
                1000000,
                1000000,
                color="blind",
                green_packet_action="forward",
                yellow_packet_action="drop",
                red_packet_action="drop",
            ),
        ),
        rest_server_port=8443,
        timezone="Etc/UTC",
    )
    candidate = to_candidate(config)
    assert candidate["policer"][0]["cir"] == "1000000"
    assert from_candidate(candidate) == config
    output = render(config, {"DEVICE_METADATA": {"localhost": {"hostname": "switch-a"}}})
    assert output["DEVICE_METADATA"]["localhost"] == {
        "hostname": "switch-a",
        "timezone": "Etc/UTC",
    }
    assert output["REST_SERVER"]["default"]["port"] == "8443"
    assert output["POLICER"]["LAB_BYTES"]["cir"] == "1000000"


@pytest.mark.parametrize(
    "config",
    [
        SonicServicesConfig(rest_server_port=0),
        SonicServicesConfig(rest_server_port=65536),
        SonicServicesConfig(rest_server_port=True),
        SonicServicesConfig(timezone="../UTC"),
        SonicServicesConfig(timezone="/Etc/UTC"),
        SonicServicesConfig(timezone="Etc//UTC"),
        SonicServicesConfig(policers=(Policer("P", "octets", "sr_tcm"),)),
        SonicServicesConfig(policers=(Policer("P", "bytes", "sr_tcm", 12),)),
        SonicServicesConfig(policers=(Policer("P", "bytes", "sr_tcm", cir=True, cbs=4),)),
        SonicServicesConfig(policers=(Policer("P", "bytes", "sr_tcm", color="secret"),)),
        SonicServicesConfig(
            policers=(Policer("P", "bytes", "sr_tcm", green_packet_action="allow"),)
        ),
    ],
)
def test_validate_rejects_invalid_boundaries_and_values(config):
    with pytest.raises(ConfigError):
        validate(config)


def test_candidate_rejects_unknown_fields_and_bad_types():
    with pytest.raises(ConfigError):
        from_candidate({"unexpected": True})
    with pytest.raises(ConfigError):
        from_candidate(
            {"policer": [{"name": "P", "meter-type": "bytes", "mode": "sr_tcm", "odd": "x"}]}
        )
    with pytest.raises(ConfigError):
        from_candidate({"rest-server-port": "8443"})


def test_parse_rejects_unknown_policer_fields_and_invalid_port():
    with pytest.raises(ConfigError):
        parse('{"POLICER":{"P":{"meter_type":"bytes","mode":"sr_tcm","mystery":"x"}}}')
    with pytest.raises(ConfigError):
        parse('{"REST_SERVER":{"default":{"port":"65536"}}}')
    with pytest.raises(ConfigError):
        parse('{"REST_SERVER":{"default":{"port":"not-a-port"}}}')


def test_parse_allows_hostname_and_timezone_together():
    cfg = parse(
        '{"DEVICE_METADATA":{"localhost":{"hostname":"lab",'
        '"timezone":"America/Chicago"}},"OTHER":{"x":{"a":"b"}}}'
    )
    assert cfg == SonicServicesConfig(timezone="America/Chicago")


@pytest.mark.parametrize(
    "text",
    [
        '{"REST_SERVER":{"default":{"port":"8443","client_auth":"user"}}}',
        '{"REST_SERVER":{"default":{"port":"8443"},"other":{"port":"9443"}}}',
        '{"DEVICE_METADATA":{"localhost":{"timezone":"Etc/UTC","platform":"x"}}}',
        '{"DEVICE_METADATA":{"localhost":{"hostname":"lab"},"other":{}}}',
    ],
)
def test_parse_rejects_unknown_or_extra_service_fields(text):
    with pytest.raises(ConfigError):
        parse(text)


def test_uint64_candidate_uses_rfc7951_string_and_rejects_number():
    config = SonicServicesConfig(
        policers=(Policer("P", "bytes", "sr_tcm", cir=18_446_744_073_709_551_615, cbs=4),)
    )
    candidate = to_candidate(config)
    assert candidate["policer"][0]["cir"] == "18446744073709551615"
    assert from_candidate(candidate) == config
    candidate["policer"][0]["cir"] = 7
    with pytest.raises(ConfigError):
        from_candidate(candidate)


def test_public_sonic_parse_and_translate_services_round_trip():
    native = (
        '{"POLICER":{"LAB":{"meter_type":"bytes","mode":"sr_tcm",'
        '"cir":"18446744073709551615","cbs":"8"}},'
        '"REST_SERVER":{"default":{"port":"8443"}},'
        '"DEVICE_METADATA":{"localhost":{"hostname":"lab-switch","timezone":"Etc/UTC"}}}'
    )
    candidate = public_parse("sonic", native)[ROOT]
    assert candidate["system"]["config"]["hostname"] == "lab-switch"
    assert candidate["sonic-services"]["timezone"] == "Etc/UTC"
    assert candidate["sonic-services"]["policer"][0]["cir"] == "18446744073709551615"
    translated = json.loads(translate("sonic", {ROOT: candidate}))
    assert translated["DEVICE_METADATA"]["localhost"] == {
        "hostname": "lab-switch",
        "timezone": "Etc/UTC",
    }
    assert translated["REST_SERVER"]["default"]["port"] == "8443"
    assert translated["POLICER"]["LAB"]["cir"] == "18446744073709551615"


def test_json_duplicate_and_nonfinite_values_are_rejected():
    with pytest.raises(ConfigError):
        parse('{"DEVICE_METADATA":{},"DEVICE_METADATA":{}}')
    with pytest.raises(ConfigError):
        parse('{"REST_SERVER":{"default":{"port":NaN}}}')


@pytest.mark.parametrize(
    "native",
    [
        '{"DEVICE_METADATA":{"localhost":{}}}',
        '{"DEVICE_METADATA":{"localhost":{"timezone":null}}}',
        '{"DEVICE_METADATA":{"localhost":{"timezone":"Etc/."}}}',
        '{"DEVICE_METADATA":{"localhost":{"hostname":"node","timezone":"Etc/UTC","extra":"field"}}}',
        '{"REST_SERVER":{"default":{}}}',
        '{"REST_SERVER":{"default":{"port":8443}}}',
        '{"REST_SERVER":{"default":{"port":"443","tls":"custom"}}}',
        '{"POLICER":{"LAB":{"meter_type":"bytes","mode":"sr_tcm","unknown":"test"}}}',
    ],
)
def test_public_parser_rejects_dropped_fields_or_changed_types(native):
    with pytest.raises(ConfigError):
        public_parse("sonic", native)


@pytest.mark.parametrize(
    "fixture",
    [
        "sonic-policer-bytes-sr-tcm-profile",
        "sonic-restconf-listener-port",
        "sonic-clock-timezone-configdb",
    ],
)
def test_observed_config_db_values_are_unchanged_by_translation(fixture):
    from pathlib import Path

    directory = Path(__file__).parents[2] / "fixtures/captures/sonic/campaigns/sonic-services-5"
    data = json.loads((directory / (fixture + ".json")).read_text())["sanitized_readback_config"]
    assert json.loads(translate("sonic", public_parse("sonic", json.dumps(data)))) == data
