import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, inspect, parse, translate

CAPTURES = Path(__file__).parents[2] / "fixtures/captures/sonic/campaigns/sonic-extra-20"


@pytest.mark.parametrize("case_id", ["sonic-system-lldp", "sonic-system-syslog"])
def test_observed_readback_scalar_types_are_precisely_equivalent(case_id):
    capture = json.loads((CAPTURES / f"{case_id}.json").read_text())
    candidate = capture["expected_config"]
    readback = capture["sanitized_readback_config"]
    candidate_native = json.dumps(candidate)
    readback_native = json.dumps(readback)

    candidate_model = parse("sonic", candidate_native)
    readback_model = parse("sonic", readback_native)

    assert readback_model == candidate_model
    assert json.loads(translate("sonic", readback_model)) == candidate
    assert inspect("sonic", readback_native).native() == readback_native


@pytest.mark.parametrize(
    "native",
    [
        '{"LLDP":{"GLOBAL":{"enabled":"true"}}}',
        '{"LLDP":{"GLOBAL":{"enabled":"FALSE"}}}',
        '{"LLDP_PORT":{"Ethernet0":{"enabled":"yes"}}}',
        json.dumps({"LLDP": {"GLOBAL": {"hello_time": "1" * 6000}}}),
        '{"LLDP":{"GLOBAL":{"hello_time":"030"}}}',
        '{"LLDP":{"GLOBAL":{"hello_time":"255"}}}',
        '{"LLDP":{"GLOBAL":{"hello_time":true}}}',
        '{"LLDP":{"GLOBAL":{"multiplier":"0"}}}',
        '{"LLDP":{"GLOBAL":{"multiplier":"11"}}}',
        '{"SYSLOG_SERVER":{"192.0.2.221":{"port":"0514"}}}',
        '{"SYSLOG_SERVER":{"192.0.2.221":{"port":"514.0"}}}',
        '{"SYSLOG_SERVER":{"192.0.2.221":{"port":"65536"}}}',
        '{"SYSLOG_SERVER":{"192.0.2.221":{"port":true}}}',
        '{"SYSLOG_SERVER":{"192.0.2.221":{"protocol":"udp"}}}',
    ],
)
def test_observed_scalar_normalization_rejects_malformed_values(native):
    with pytest.raises(ConfigError):
        parse("sonic", native)


def test_observed_rows_reject_unsupported_fields_and_ambiguous_keys():
    for native in (
        '{"LLDP":{"global":{"enabled":"True"}}}',
        '{"LLDP":{"GLOBAL":{"enabled":"True","unknown":"x"}}}',
        '{"LLDP_PORT":{"Ethernet0":{"enabled":"True","mode":"RECEIVE"}}}',
        '{"SYSLOG_SERVER":{"not-an-ip":{"port":"514","protocol":"udp"}}}',
    ):
        with pytest.raises(ConfigError):
            parse("sonic", native)
