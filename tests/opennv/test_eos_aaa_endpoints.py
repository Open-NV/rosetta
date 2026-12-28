import json
from pathlib import Path

import pytest

from opennv_rosetta.eos_aaa import parse, render
from opennv_rosetta.model import ConfigError

CAMPAIGN = Path(__file__).parents[2] / "lab" / "eos" / "campaign" / "aaa-v1.json"


def _campaign():
    return json.loads(CAMPAIGN.read_text())


def test_campaign_endpoint_cases_parse_and_round_trip():
    campaign = _campaign()
    cases = {case["id"]: case for case in campaign["cases"]}
    for case_id in ("default-tacacs", "custom-tacacs", "alternate-tacacs", "radius-hosts"):
        text = "\n".join(
            step["command"]
            for step in cases[case_id]["steps"]
            if step["mode"] != "global" or step["command"] != "configure"
        )
        parsed = parse(text)
        assert parse(render(parsed)) == parsed

    for case_id in ("tacacs-order", "radius-order"):
        text = "\n".join(cases[case_id]["expected"])
        parsed = parse(text)
        assert parse(render(parsed)) == parsed


def test_campaign_tacacs_multiport_address_and_member_order():
    case = next(row for row in _campaign()["cases"] if row["id"] == "tacacs-order")
    parsed = parse("\n".join(case["expected"]))
    assert [host["address"] for host in parsed["eos-host"]] == [
        "192.0.2.51",
        "192.0.2.52",
        "192.0.2.51",
    ]
    assert [host.get("port", 49) for host in parsed["eos-host"]] == [49, 5049, 6049]
    assert [member.get("port", 49) for member in parsed["eos-group"][0]["eos-member"]] == [
        5049,
        49,
        6049,
    ]
    assert parsed["eos-host"][1]["single-connection"] is True


def test_radius_uses_distinct_auth_and_accounting_ports_and_vrf():
    text = (
        "radius-server host 192.0.2.61 vrf BLUE auth-port 2812 acct-port 2813\n"
        "aaa group server radius LAB-RAD\n"
        " server 192.0.2.61 vrf BLUE auth-port 2812 acct-port 2813\n"
    )
    parsed = parse(text)
    host = parsed["eos-host"][0]
    member = parsed["eos-group"][0]["eos-member"][0]
    assert (host["auth-port"], host["accounting-port"], host["vrf"]) == (2812, 2813, "BLUE")
    assert (member["auth-port"], member["accounting-port"], member["vrf"]) == (2812, 2813, "BLUE")
    assert parse(render(parsed)) == parsed


def test_defaults_resolve_for_reference_but_explicit_defaults_are_preserved():
    parsed = parse(
        "tacacs-server host 192.0.2.1 port 49\n"
        "radius-server host 192.0.2.2 auth-port 1812 acct-port 1813\n"
        "aaa group server tacacs+ LAB-T\n server 192.0.2.1\n"
        "aaa group server radius LAB-R\n server 192.0.2.2\n"
    )
    assert parsed["eos-host"][0]["port"] == 49
    assert parsed["eos-host"][1]["auth-port"] == 1812
    assert parsed["eos-host"][1]["accounting-port"] == 1813
    assert parse(render(parsed)) == parsed


@pytest.mark.parametrize(
    "text",
    [
        "aaa group server radius LAB\n server 192.0.2.1\n",
        "tacacs-server host 192.0.2.1\naaa group server tacacs+ LAB\n server 192.0.2.1 port 50\n",
        "tacacs-server host 192.0.2.1 vrf BLUE\naaa group server tacacs+ LAB\n server 192.0.2.1\n",
        "radius-server host 192.0.2.1\naaa group server radius LAB\n server 192.0.2.1 vrf BLUE\n",
        "tacacs-server host 192.0.2.1\ntacacs-server host 192.0.2.1 port 49\n",
        "tacacs-server host 192.0.2.1 timeout 0\n",
        "tacacs-server host 192.0.2.1 key secret\n",
        "radius-server host 192.0.2.1 acct-port 1813 auth-port 1812 mystery yes\n",
        "aaa authentication login default local\n",
    ],
)
def test_rejects_undefined_or_duplicate_or_out_of_scope_native(text):
    with pytest.raises(ConfigError):
        parse(text)


@pytest.mark.parametrize(
    "data",
    [
        {"eos-host": [{"position": True, "protocol": "radius", "address": "192.0.2.1"}]},
        {"eos-host": [{"position": 1, "protocol": "radius", "address": "192.0.2.1", "port": 1812}]},
        {
            "eos-host": [
                {"position": 1, "protocol": "tacacs-plus", "address": "192.0.2.1", "auth-port": 49}
            ]
        },
        {
            "eos-host": [
                {"position": 1, "protocol": "radius", "address": "192.0.2.1", "timeout": 1001}
            ]
        },
        {
            "eos-host": [
                {
                    "position": 1,
                    "protocol": "radius",
                    "address": "192.0.2.1",
                    "single-connection": True,
                }
            ]
        },
        {
            "eos-host": [
                {
                    "position": 1,
                    "protocol": "radius",
                    "address": "192.0.2.1",
                    "auth-port": 1812,
                    "accounting-port": 1813,
                    "secret": "x",
                }
            ]
        },
        {
            "eos-host": [{"position": 1, "protocol": "radius", "address": "192.0.2.1"}],
            "eos-group": [
                {
                    "name": "LAB",
                    "protocol": "radius",
                    "eos-member": [{"position": 1, "address": "192.0.2.1", "auth-port": 1813}],
                }
            ],
        },
    ],
)
def test_render_rejects_invalid_direct_model_data(data):
    with pytest.raises(ConfigError):
        render(data)


def test_omits_empty_lists_and_rejects_unknown_top_level_fields():
    assert parse("") == {}
    assert render({}) == ""
    with pytest.raises(ConfigError):
        render({"eos-host": [], "eos-group": [], "method-list": []})
