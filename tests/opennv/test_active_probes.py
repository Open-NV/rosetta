"""Focused tests for a narrow typed IP SLA projection."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT as DEVICE
from opennv_rosetta import parse, translate
from opennv_rosetta.active_probes import Projection, render, validate
from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect

ROOT = Path(__file__).parents[2]


def project(profile, text):
    view = Projection(profile)
    for statement in inspect(profile, text).statements:
        view.consume(statement)
    return view.data()


CASES = [
    (path.stem, case)
    for path in (ROOT / "fixtures/research").glob("*.json")
    for case in json.loads(path.read_text())
    if case["feature"] == "active-probes"
]


@pytest.mark.parametrize("platform,case", [pytest.param(p, c, id=c["id"]) for p, c in CASES])
def test_existing_active_probe_cases_are_typed_or_explicitly_out_of_scope(platform, case):
    if platform == "sonic":
        # Dual-ToR probes use MUX tables, independently of the Cisco IP SLA grammar.
        candidate = parse(platform, case["native"])
        assert candidate[DEVICE]["sonic-mux"]["profile"] == "sonic"
        assert "active-probes" not in candidate[DEVICE]
        rendered = translate(platform, candidate)
        assert json.loads(rendered) == json.loads(case["native"])
        assert parse(platform, rendered) == candidate
        return
    data = project(platform, case["native"])
    assert data is not None
    assert data["profile"] == platform
    assert render(platform, data).endswith("\n")


def test_iosxe_echo_schedule_track_round_trip():
    source = (
        "ip sla 101\n icmp-echo 192.0.2.10 source-interface Loopback0\n"
        " timeout 1000\n threshold 500\n frequency 10\n"
        "ip sla schedule 101 life forever start-time now\n"
        "track 101 ip sla 101 reachability\n"
    )
    data = project("iosxe", source)
    assert data["operation"] == [
        {
            "id": 101,
            "type": "icmp-echo",
            "target": "192.0.2.10",
            "source-interface": "Loopback0",
            "timeout": 1000,
            "threshold": 500,
            "frequency": 10,
            "schedule": {"life": "forever", "start": "now"},
        }
    ]
    assert data["track"] == [{"id": 101, "operation-id": 101, "mode": "reachability"}]
    assert project("iosxe", render("iosxe", data)) == data


def test_iosxe_jitter_keeps_typed_source_and_packet_fields():
    data = project(
        "iosxe",
        "ip sla 102\n udp-jitter 192.0.2.20 5000 source-ip 192.0.2.1 num-packets 10\n frequency 30\n",
    )
    assert data["operation"][0] == {
        "id": 102,
        "type": "udp-jitter",
        "target": "192.0.2.20",
        "destination-port": 5000,
        "source-ip": "192.0.2.1",
        "num-packets": 10,
        "frequency": 30,
    }
    assert project("iosxe", render("iosxe", data)) == data


def test_nxos_sender_and_dns_operation_round_trip():
    source = (
        "feature sla sender\nip sla 102\n dns example.invalid name-server 192.0.2.53\n"
        " frequency 60\n"
    )
    data = project("nxos", source)
    assert data["sender-enabled"] is True
    assert data["operation"][0]["type"] == "dns"
    assert project("nxos", render("nxos", data)) == data


def test_xr_operation_round_trips_integrated_model():
    source = (
        "ipsla\n operation 101\n  type icmp echo\n"
        "  destination address 192.0.2.10\n  frequency 30\n  timeout 1000\n"
    )
    candidate = parse("iosxr", source)
    projected = candidate["opennv-rosetta:device"]["active-probes"]
    assert projected["operation"][0]["target"] == "192.0.2.10"
    assert parse("iosxr", translate("iosxr", candidate)) == candidate


def test_incomplete_duplicate_and_malformed_operations_fail_closed():
    with pytest.raises(ConfigError):
        project("ios", "ip sla 20\n")
    with pytest.raises(ConfigError):
        project("ios", "ip sla 20\n icmp-echo 192.0.2.1\nip sla 20\n")
    with pytest.raises(ConfigError):
        project("iosxe", "ip sla schedule 2 life forever start-time now\n")
    with pytest.raises(ConfigError):
        project("iosxe", "track 1 ip sla nope reachability\n")
    with pytest.raises(ConfigError):
        project("iosxe", "ip sla 1\n icmp-echo 192.0.2.1\n random-option 3\n")
    with pytest.raises(ConfigError):
        project("iosxr", "ipsla\n operation 2abc\n")
    with pytest.raises(ConfigError):
        project("nxos", "ip sla 1\n icmp-echo 192.0.2.1\n")
    with pytest.raises(ConfigError):
        project("ios", "ip sla ١\n icmp-echo 192.0.2.1\n")
    with pytest.raises(ConfigError):
        project("ios", "ip sla 2147483648\n icmp-echo 192.0.2.1\n")
    with pytest.raises(ConfigError):
        project("iosxe", "ip sla 1\n icmp-echo 192.0.2.1 source-interface Mgmt0\n")


def test_interface_tracking_and_non_sla_families_are_not_stolen():
    assert project("iosxe", "track 20 interface GigabitEthernet0/0 line-protocol\n") is None
    assert project("eos", "track LINK interface ethernet 3 line-protocol\n") is None


def test_qualified_sdwan_operation_is_unscheduled_only():
    case = next(
        row
        for row in json.loads((ROOT / "fixtures/hardware/iosxe_sdwan.json").read_text())
        if row["id"] == "iosxe-sdwan-policy-icmp"
    )
    data = project("iosxe_sdwan", case["native"])
    assert data["operation"] == [{"id": 71, "type": "icmp-echo", "target": "198.51.100.71"}]
    with pytest.raises(ConfigError):
        project(
            "iosxe_sdwan", case["native"] + "\nip sla schedule 71 life forever start-time now\n"
        )


def test_eos_twamp_context_and_vyos_blackbox_module_remain_distinct():
    eos = project("eos", "twamp\n   twamp-light\n")
    assert eos == {"profile": "eos", "twamp-light-enabled": True}
    assert project("eos", render("eos", eos)) == eos
    vyos = project(
        "vyos",
        "set service monitoring prometheus blackbox-exporter listen-address 192.0.2.60\n"
        "set service monitoring prometheus blackbox-exporter modules icmp name LAB-IPV4 preferred-ip-protocol ipv4\n"
        "set service monitoring prometheus blackbox-exporter modules icmp name LAB-IPV4 ip-protocol-fallback\n",
    )
    assert vyos["blackbox-module"] == [
        {
            "type": "icmp",
            "name": "LAB-IPV4",
            "preferred-ip-protocol": "ipv4",
            "ip-protocol-fallback": True,
        }
    ]
    assert project("vyos", render("vyos", vyos)) == vyos
    with pytest.raises(ConfigError):
        project("eos", "twamp\n")
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": "vyos",
                "blackbox-module": [{"type": "icmp", "name": "LAB", "timeout": 61}],
            }
        )


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "iosxe", "operation": [{"id": 1, "type": "icmp-echo", "target": "999.1.1.1"}]},
        {
            "profile": "iosxe",
            "operation": [{"id": True, "type": "icmp-echo", "target": "192.0.2.1"}],
        },
        {
            "profile": "iosxe",
            "operation": [{"id": 1, "type": "icmp-echo", "target": "192.0.2.1", "frequency": 0}],
        },
        {
            "profile": "iosxe",
            "operation": [
                {
                    "id": 1,
                    "type": "udp-jitter",
                    "target": "192.0.2.1",
                    "destination-port": 0,
                    "source-ip": "192.0.2.2",
                    "num-packets": 2,
                }
            ],
        },
        {
            "profile": "iosxr",
            "operation": [
                {
                    "id": 1,
                    "type": "icmp-echo",
                    "target": "192.0.2.1",
                    "schedule": {"life": "forever", "start": "now"},
                }
            ],
        },
    ],
)
def test_invalid_typed_candidates_fail_closed(data):
    with pytest.raises(ConfigError):
        validate(data)
