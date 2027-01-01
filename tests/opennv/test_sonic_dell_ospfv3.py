"""Dell configuration, explicit FRR port mapping and route withdrawal checks."""

import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, cli
from opennv_rosetta import sonic_dell_ospfv3 as dell
from opennv_rosetta import sonic_frr_routing as frr
from opennv_rosetta.sonic_frr_link import check_link

BASE = Path(__file__).resolve().parents[2]
CASES = {
    row["id"].removeprefix("sonic-dell-ospfv3-"): row
    for row in json.loads((BASE / "fixtures/distribution/sonic-dell-ospfv3.json").read_bytes())
}
PORTS = {"Eth1/1": "Ethernet0", "Loopback0": "Loopback0"}
INVERSE = {b: a for a, b in PORTS.items()}


@pytest.mark.parametrize("name", CASES)
def test_independent_models_and_round_trip(name):
    row = CASES[name]
    candidate = deepcopy(row["expected"])
    assert dell.parse(row["native"]) == candidate
    assert dell.parse(dell.render(candidate)) == candidate
    assert candidate == row["expected"]
    unindented = "\r\n".join(line.lstrip() for line in row["native"].splitlines())
    assert dell.parse(unindented) == candidate


@pytest.mark.parametrize(
    "invalid",
    [
        "",
        "!",
        "show running-configuration ospfv3",
        "router ospf6\n ospf6 router-id 192.0.2.1",
        "router ospfv3\nospfv3 router-id 0.0.0.0",
        "router ospfv3\nospfv3 router-id 256.0.0.1",
        "router ospfv3 vrf red\n distance 1",
        "router ospfv3\nrouter ospfv3",
        "router ospfv3\n!\n ospfv3 router-id 192.0.2.1",
        "router ospfv3\n distance 0",
        "router ospfv3\n distance ospfv3 external 256",
        "router ospfv3\n distance ospfv3 external 5 external 6",
        "router ospfv3\n timers throttle spf 5 15",
        "router ospfv3\n timers throttle spf 0 20 600001",
        "router ospfv3\n write-multiplier 101",
        "router ospfv3\n redistribute static metric-type 3",
        "router ospfv3\n redistribute static metric 16777215",
        "router ospfv3\n redistribute connected metric 01",
        "router ospfv3\n redistribute connected metric 0 metric 0",
        "router ospfv3\n redistribute bgp\n redistribute bgp route-map LAB",
        "router ospfv3\n redistribute bgp route-map ROUTE;quit",
        "interface Eth1/1",
        "interface Eth1/1\n ipv6 ospf6 passive",
        "interface Eth1/1\n ipv6 ospfv3 area 0.0.0.256",
        "interface Eth1/1\n ipv6 ospfv3 advertise prefix-list X\nend",
        "interface Eth1/1\n ipv6 ospfv3 hello-interval 0",
        "interface Eth1/1\n ipv6 ospfv3 dead-interval 65536",
        "interface Eth1/1\n ipv6 ospfv3 cost 0001",
        "interface Eth1/1\n ipv6 ospfv3 cost 65536",
        "interface Eth1/1\n ipv6 ospfv3 priority 256",
        "interface Eth1/1\n ipv6 ospfv3 passive\n ipv6 ospfv3 passive",
        "interface Eth1/1\n ipv6 ospfv3 network point-to-multipoint",
        "interface Eth1/1\n ipv6 ospfv3 bfd profile BAD;NAME",
        "interface Eth1/1\n ipv6 ospfv3 retransmit-interval 1",
        "interface Eth1/1\n ipv6 ospfv3 transmit-delay 0",
        "interface Eth1/1\n ipv6 ospfv3 area 0.0.0.0\n interface Eth1/2\n ipv6 ospfv3 bfd",
        "interface Eth1/1\n ipv6 ospfv3 passive\ninterface Eth1/1\n ipv6 ospfv3 bfd",
        "ipv6 ospfv3 bfd",
        "router ospfv3\u0000",
        "router ospfv3\r!\r",
    ],
)
def test_invalid_or_foreign_cli(invalid):
    with pytest.raises(ConfigError):
        dell.parse(invalid)


@pytest.mark.parametrize(
    "port",
    [
        {"cost": True},
        {"passive": False},
        {"passive": 1},
        {"hello-interval": "20"},
        {"area": "1.2.3.04"},
        {"cost": 1, "unknown": True},
        {"priority": 256},
        {"bfd-profile": "bad\n!"},
    ],
)
def test_render_cannot_inject_invalid_fields(port):
    with pytest.raises(ConfigError):
        dell.render(
            {dell.ROOT: {"profile": dell.PROFILE, "interface": [{"name": "Eth1/1", **port}]}}
        )


@pytest.mark.parametrize("side", ["red", "blue"])
def test_both_translations_match_known_good_ethernet_configurations(side):
    source = CASES[side]["native"]
    text = dell.to_frr(source, interface_map=PORTS)
    observed = (BASE / f"lab/sonic/split/interior/ospf6-{side}.cfg").read_text()
    assert frr.parse(text) == frr.parse(observed)
    assert dell.from_frr(observed, interface_map=INVERSE).rstrip("\n") == source
    assert dell.from_frr(text, interface_map=INVERSE) == source + "\n"


@pytest.mark.parametrize(
    "mapping",
    [
        {},
        {"Eth1/1": "Ethernet0"},
        {**PORTS, "Eth1/2": "Ethernet4"},
        {**PORTS, "Eth1/1": "Loopback0"},
        {**PORTS, "Eth1/1": "Loopback11"},
        {**PORTS, "Loopback0": "Ethernet4"},
        {**PORTS, "Eth1/1": "eth0"},
        {**PORTS, "Eth1/1": "Ethernet0\n!"},
    ],
)
def test_require_complete_role_preserving_interface_assignment(mapping):
    with pytest.raises(ConfigError):
        dell.to_frr(CASES["red"]["native"], interface_map=mapping)


@pytest.mark.parametrize(
    "extra",
    [
        "interface Eth1/2\n ipv6 ospfv3 priority 0",
        "interface Eth1/2\n ipv6 ospfv3 bfd",
        "interface Eth1/2\n ipv6 ospfv3 mtu-ignore",
        "router ospfv3 vrf VrfBlue\n ospfv3 router-id 192.0.2.20",
    ],
)
def test_cannot_drop_unmapped_controls_or_vrfs(extra):
    mapping = {**PORTS, "Eth1/2": "Ethernet4"} if extra.startswith("interface") else PORTS
    with pytest.raises(ConfigError):
        dell.to_frr(CASES["blue"]["native"] + "\n" + extra, interface_map=mapping)


def test_from_frr_does_not_discard_other_protocols():
    source = dell.to_frr(CASES["red"]["native"], interface_map=PORTS)
    both = source + (BASE / "lab/sonic/split/interior/isis-red.cfg").read_text()
    assert "isis-router" in frr.parse(both)[frr.ROOT]
    with pytest.raises(ConfigError):
        dell.from_frr(both, interface_map=INVERSE)


def test_convert_each_direction_using_cli_and_reject_duplicate_mappings(
    tmp_path, monkeypatch, capsys
):
    path = tmp_path / "source.cfg"
    path.write_text(CASES["blue"]["native"])

    def invoke(action, mapping):
        args = ["rosetta", action, str(path)]
        for pair in mapping:
            args.extend(["--rename-interface", pair])
        monkeypatch.setattr(sys, "argv", args)
        cli.main()
        return capsys.readouterr().out

    args = [f"{k}={v}" for k, v in PORTS.items()]
    with pytest.raises(SystemExit):
        invoke("dell-ospfv3-to-frr", args + args)
    assert not capsys.readouterr().out
    data = invoke("dell-ospfv3-to-frr", args)
    assert data == dell.to_frr(CASES["blue"]["native"], interface_map=PORTS)
    path.write_text(data)
    result = invoke("frr-to-dell-ospfv3", [f"{k}={v}" for k, v in INVERSE.items()])
    assert result.rstrip("\n") == CASES["blue"]["native"]


def test_timer_mismatches_remain_visible_after_translation():
    first = dell.to_frr(CASES["red"]["native"], interface_map=PORTS)
    second = dell.to_frr(
        CASES["blue"]["native"].replace("hello-interval 2", "hello-interval 3"), interface_map=PORTS
    )
    assert check_link("ospf6", first, "Ethernet0", second, "Ethernet0")["issues"] == [
        "hello_interval_mismatch"
    ]
