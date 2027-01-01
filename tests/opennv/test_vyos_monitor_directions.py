"""Offline direction, interface status, and audit coverage for VyOS captures."""

import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, cli
from opennv_rosetta import vyos_monitor_traffic as monitor
from opennv_rosetta.operation_audit import audit_operation

CASES = json.loads(
    (Path(__file__).parents[2] / "fixtures/supplements/vyos-monitor-ethernet.json").read_text()
)


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_direction_vectors_parse_render_and_status(case):
    model = case["expected"]
    assert monitor.parse(case["native"]) == model
    assert monitor.render(model) == case["native"]
    assert monitor.parse(monitor.render(model)) == model
    assert monitor.interface_status(model, case.get("configuration")) == case["interface_status"]


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_audit_is_blocked_and_does_not_return_capture_values(case):
    result = audit_operation(
        "monitor-traffic", "vyos", case["native"], configuration=case.get("configuration")
    )
    assert result["deployment_blocked"] is True
    assert result["round_trip"] is True
    assert result["interface_status"] == case["interface_status"]
    assert result["review_reasons"]
    assert case["native"] not in json.dumps(result)


@pytest.mark.parametrize(
    "native",
    [
        "monitor traffic interface eth0 filter 'tcp and host 192.0.2.1 and src port 0'",
        "monitor traffic interface eth0 filter 'tcp and host 192.0.2.1 and port 65536'",
        "monitor traffic interface eth0 filter 'icmp6 and host 192.0.2.1'",
        "monitor traffic interface eth0 filter 'icmp and host 2001:db8::1'",
        "monitor traffic interface eth0 filter 'udp and host 192.0.2.1'; id",
        "monitor traffic interface eth3.4095",
        "monitor traffic interface eth3.1.4095",
        "monitor traffic interface eth65536",
    ],
)
def test_parse_rejects_bad_or_injected_operands(native):
    with pytest.raises(ConfigError):
        monitor.parse(native)


@pytest.mark.parametrize(
    "change",
    [
        lambda root: root.update(interface="eth65536"),
        lambda root: root.update(unfiltered=True),
        lambda root: root["filter"].update(**{"peer-address": "fe80::1%eth0"}),
        lambda root: root.update(interface="eth1.4095"),
        lambda root: root.update(interface="eth1.1.4095"),
        lambda root: root["filter"].update(**{"port-direction": "sideways"}),
        lambda root: root["filter"].update(port=65536),
        lambda root: root["filter"].update(port=True),
        lambda root: root["filter"].update(**{"host-direction": "sideways"}),
    ],
)
def test_model_rejects_invalid_direction_and_port_boundaries(change):
    example = next(case for case in CASES if case["id"] == "vyos-monitor-bgp")
    candidate = deepcopy(example["expected"])
    change(candidate[monitor.ROOT])
    with pytest.raises(ConfigError):
        monitor.validate(candidate)


def test_cli_audit_reads_saved_config_without_printing_values(tmp_path, monkeypatch, capsys):
    case = next(case for case in CASES if case["id"] == "vyos-monitor-dns-reply")
    command = tmp_path / "PRIVATE_COMMAND"
    config = tmp_path / "PRIVATE_CONFIG"
    command.write_text(case["native"])
    config.write_text(case["configuration"])
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "rosetta",
            "audit-operation",
            "monitor-traffic",
            "vyos",
            str(command),
            "--config",
            str(config),
        ],
    )
    cli.main()
    out, err = capsys.readouterr()
    assert not err
    result = json.loads(out)
    assert result["interface_status"] == "disabled"
    assert result["deployment_blocked"] is True
    assert "198.51.100.53" not in out and "PRIVATE" not in out


def test_audit_rejects_injected_text_without_echoing_it():
    private = "monitor traffic interface eth0; PRIVATE_ACTION"
    with pytest.raises(ConfigError):
        audit_operation("monitor-traffic", "vyos", private)
