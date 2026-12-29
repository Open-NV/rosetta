"""Strict offline tests for VyOS bridge firewall MAC matching."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.native import inspect
from opennv_rosetta.vyos_bridge_filter import Projection, render, validate


def _project(text: str) -> Projection:
    projection = Projection("vyos")
    for statement in inspect("vyos", text).statements:
        if not projection.consume(statement):
            raise AssertionError("test input contains an unhandled statement")
    return projection


def test_existing_bridge_mac_filter_fixture_round_trips() -> None:
    path = Path(__file__).parents[2] / "fixtures/research/vyos.json"
    case = next(
        row for row in json.loads(path.read_text()) if row["id"] == "vyos-more-bridge-mac-filter"
    )
    projection = _project(case["native"])
    data = projection.data()
    assert data == {
        "profile": "vyos",
        "filter-set": [
            {
                "hook": "forward",
                "default-action": "drop",
                "bridge-rule": [
                    {
                        "number": 10,
                        "action": "accept",
                        "source-mac-address": "02:00:00:00:12:34",
                        "command-order": ["action", "source-mac-address"],
                    }
                ],
            }
        ],
    }
    assert render("vyos", data) == case["native"] + "\n"


def test_integrated_model_round_trips_existing_bridge_mac_fixture() -> None:
    path = Path(__file__).parents[2] / "fixtures/research/vyos.json"
    case = next(
        row for row in json.loads(path.read_text()) if row["id"] == "vyos-more-bridge-mac-filter"
    )
    model = parse("vyos", case["native"])
    assert "vyos-bridge-filter" in model[ROOT]
    rendered = translate("vyos", model)
    assert parse("vyos", rendered) == model


@pytest.mark.parametrize(
    "source",
    [
        "set firewall bridge forward filter default-action drop\n"
        "set firewall bridge forward filter rule 10 action accept",
        "set firewall bridge forward filter default-action drop\n"
        "set firewall bridge forward filter rule 10 action accept\n"
        "set firewall bridge forward filter rule 10 source address 192.0.2.1",
        "set firewall bridge forward filter default-action drop\n"
        "set firewall bridge forward filter rule 10 action jump",
    ],
)
def test_integrated_model_rejects_incomplete_or_unmodeled_rules(source: str) -> None:
    with pytest.raises(ConfigError):
        parse("vyos", source)


def test_multiple_base_hooks_and_source_destination_masks() -> None:
    source = "\n".join(
        [
            "set firewall bridge forward filter default-action drop",
            "set firewall bridge forward filter rule 10 action accept",
            "set firewall bridge forward filter rule 10 source mac-address 02:00:00:00:12:00",
            "set firewall bridge forward filter rule 10 source mac-address-mask ff:ff:ff:ff:ff:00",
            "set firewall bridge input filter default-action accept",
            "set firewall bridge input filter rule 20 action drop",
            "set firewall bridge input filter rule 20 destination mac-address 02:00:00:00:56:78",
            "set firewall bridge input filter rule 20 destination mac-address-mask ff:ff:ff:ff:ff:ff",
        ]
    )
    data = _project(source).data()
    assert data is not None
    assert [row["hook"] for row in data["filter-set"]] == ["forward", "input"]
    assert data["filter-set"][0]["bridge-rule"][0]["source-mac-address-mask"] == (
        "ff:ff:ff:ff:ff:00"
    )
    assert render("vyos", data) == source + "\n"


def test_exact_interfaces_and_udp_dhcp_ports_round_trip_with_criterion_order() -> None:
    source = "\n".join(
        [
            "set firewall bridge forward filter default-action drop",
            "set firewall bridge forward filter rule 10 action accept",
            "set firewall bridge forward filter rule 10 protocol udp",
            "set firewall bridge forward filter rule 10 source port 68",
            "set firewall bridge forward filter rule 10 destination port 67",
            "set firewall bridge forward filter rule 10 inbound-interface name eth0",
            "set firewall bridge forward filter rule 20 action accept",
            "set firewall bridge forward filter rule 20 protocol udp",
            "set firewall bridge forward filter rule 20 source port 67",
            "set firewall bridge forward filter rule 20 destination port 68",
            "set firewall bridge forward filter rule 20 inbound-interface name eth1",
            "set firewall bridge output filter default-action accept",
            "set firewall bridge output filter rule 30 action drop",
            "set firewall bridge output filter rule 30 destination mac-address 02:00:00:00:56:78",
            "set firewall bridge output filter rule 30 outbound-interface name eth2",
        ]
    )
    data = _project(source).data()
    assert data is not None
    rules = data["filter-set"][0]["bridge-rule"]
    assert rules[0] == {
        "number": 10,
        "action": "accept",
        "protocol": "udp",
        "source-port": 68,
        "destination-port": 67,
        "inbound-interface": "eth0",
        "command-order": [
            "action",
            "protocol",
            "source-port",
            "destination-port",
            "inbound-interface",
        ],
    }
    assert rules[1]["inbound-interface"] == "eth1"
    assert data["filter-set"][1]["bridge-rule"][0]["outbound-interface"] == "eth2"
    assert render("vyos", data) == source + "\n"
    assert parse("vyos", translate("vyos", parse("vyos", source))) == parse("vyos", source)


@pytest.mark.parametrize(
    "line",
    [
        "set firewall bridge forward filter rule 10 source address 192.0.2.1",
        "set firewall bridge forward filter rule 10 protocol arp",
        "set firewall bridge forward filter rule 10 action reject",
        "set firewall bridge forward filter rule 10 action continue",
        "set firewall bridge forward filter rule 10 inbound-interface group TRUSTED",
        "set firewall bridge forward filter rule 10 outbound-interface group LAN",
        "set firewall bridge forward filter rule 10 source port 67",
        "set firewall bridge input filter rule 10 outbound-interface name eth1",
        "set firewall bridge output filter rule 10 inbound-interface name eth1",
        "set firewall bridge forward filter rule 10 inbound-interface name !eth1",
        "set firewall bridge forward filter rule 10 protocol icmp",
        "set firewall bridge forward filter rule 10 source mac-address 02:00:00:00:12:34 extra",
        "set firewall bridge forward filter rule 0 action drop",
        "set firewall bridge forward filter rule 00010 action drop",
        "set firewall bridge forward filter rule 1000000 action drop",
        "set firewall bridge forward filter default-action reject",
        "delete firewall bridge forward filter rule 10 action",
    ],
)
def test_unsupported_or_malformed_paths_reject(line: str) -> None:
    with pytest.raises(ConfigError):
        _project(
            "set firewall bridge forward filter default-action drop\n"
            "set firewall bridge forward filter rule 10 action accept\n"
            "set firewall bridge forward filter rule 10 source mac-address 02:00:00:00:12:34\n"
            + line
        ).data()


@pytest.mark.parametrize(
    "mac",
    [
        "02:00:00:00:12:3",
        "02-00-00-00-12-34",
        "0200.0000.1234",
        "02:00:00:00:12:zz",
        "!02:00:00:00:12:34",
    ],
)
def test_invalid_or_negated_mac_addresses_reject(mac: str) -> None:
    with pytest.raises(ConfigError):
        _project(
            "set firewall bridge forward filter default-action drop\n"
            "set firewall bridge forward filter rule 10 action accept\n"
            f"set firewall bridge forward filter rule 10 source mac-address {mac}"
        )


def test_duplicate_fields_and_action_only_rules_reject() -> None:
    with pytest.raises(ConfigError):
        _project(
            "set firewall bridge forward filter default-action drop\n"
            "set firewall bridge forward filter rule 10 action accept\n"
            "set firewall bridge forward filter rule 10 action drop\n"
            "set firewall bridge forward filter rule 10 source mac-address 02:00:00:00:12:34"
        )
    with pytest.raises(ConfigError):
        _project(
            "set firewall bridge forward filter default-action drop\n"
            "set firewall bridge forward filter rule 10 action accept"
        ).data()


def test_incomplete_chain_mask_pair_and_wildcard_mask_reject() -> None:
    with pytest.raises(ConfigError):
        _project("set firewall bridge forward filter default-action drop").data()
    for source in (
        "set firewall bridge forward filter default-action drop\n"
        "set firewall bridge forward filter rule 10 action accept\n"
        "set firewall bridge forward filter rule 10 source mac-address-mask ff:ff:ff:ff:ff:00",
        "set firewall bridge forward filter default-action drop\n"
        "set firewall bridge forward filter rule 10 action accept\n"
        "set firewall bridge forward filter rule 10 source mac-address 02:00:00:00:12:34\n"
        "set firewall bridge forward filter rule 10 source mac-address-mask 00:00:00:00:00:00",
    ):
        with pytest.raises(ConfigError):
            _project(source).data()


def test_validate_rejects_duplicate_hooks_reordered_rules_and_unknown_data() -> None:
    data = _project(
        "set firewall bridge forward filter default-action drop\n"
        "set firewall bridge forward filter rule 10 action accept\n"
        "set firewall bridge forward filter rule 10 source mac-address 02:00:00:00:12:34"
    ).data()
    assert data is not None
    duplicate = {"profile": "vyos", "filter-set": [*data["filter-set"], data["filter-set"][0]]}
    with pytest.raises(ConfigError):
        validate(duplicate)
    bad_order = json.loads(json.dumps(data))
    bad_order["filter-set"][0]["bridge-rule"][0]["command-order"] = ["action", []]
    with pytest.raises(ConfigError):
        validate(bad_order)
    unknown = {**data, "extra": "would otherwise be dropped"}
    with pytest.raises(ConfigError):
        validate(unknown)
    with pytest.raises(ConfigError):
        render("ios", data)


def test_non_bridge_firewall_commands_are_not_consumed() -> None:
    statement = inspect("vyos", "set firewall ipv4 forward filter default-action drop").statements[
        0
    ]
    assert not Projection("vyos").consume(statement)


def test_non_vyos_profile_rejects() -> None:
    with pytest.raises(ConfigError):
        Projection("ios")


@pytest.mark.parametrize("protocol", ["udp", "tcp", "tcp_udp"])
def test_ports_require_a_supported_explicit_transport_protocol(protocol: str) -> None:
    source = (
        "set firewall bridge forward filter default-action drop\n"
        "set firewall bridge forward filter rule 10 action accept\n"
        f"set firewall bridge forward filter rule 10 protocol {protocol}\n"
        "set firewall bridge forward filter rule 10 source port 65535"
    )
    assert parse("vyos", translate("vyos", parse("vyos", source))) == parse("vyos", source)


@pytest.mark.parametrize("port", ["0", "00", "00067", "65536", "67-68", "bootps"])
def test_port_projection_rejects_zero_padded_out_of_range_or_named_ports(port: str) -> None:
    with pytest.raises(ConfigError):
        parse(
            "vyos",
            "set firewall bridge forward filter default-action drop\n"
            "set firewall bridge forward filter rule 10 action accept\n"
            "set firewall bridge forward filter rule 10 protocol udp\n"
            f"set firewall bridge forward filter rule 10 destination port {port}",
        )


@pytest.mark.parametrize(
    "candidate",
    [
        {"profile": "vyos", "filter-set": []},
        {"profile": "vyos", "filter-set": [{}]},
        {
            "profile": "vyos",
            "filter-set": [
                {
                    "hook": "forward",
                    "default-action": "drop",
                    "bridge-rule": [
                        {
                            "number": 10,
                            "action": "accept",
                            "protocol": [],
                            "command-order": ["action", "protocol"],
                        }
                    ],
                }
            ],
        },
        {
            "profile": "vyos",
            "filter-set": [
                {
                    "hook": "forward",
                    "default-action": "drop",
                    "bridge-rule": [
                        {
                            "number": 10,
                            "action": "accept",
                            "protocol": "udp",
                            "source-port": True,
                            "command-order": ["action", "protocol", "source-port"],
                        }
                    ],
                }
            ],
        },
        {
            "profile": "vyos",
            "filter-set": [
                {
                    "hook": "input",
                    "default-action": "drop",
                    "bridge-rule": [
                        {
                            "number": 10,
                            "action": "accept",
                            "outbound-interface": "eth0",
                            "command-order": ["action", "outbound-interface"],
                        }
                    ],
                }
            ],
        },
    ],
)
def test_validate_rejects_unexpected_types_hook_scope_and_missing_transport(candidate) -> None:
    with pytest.raises(ConfigError):
        validate(candidate)


@pytest.mark.parametrize("name", ["eth0", "eth9.1", "eth2.4094", "bond10.4090", "bond0", "br20"])
def test_bridge_filter_interface_references_and_tagged_boundary(name):
    from opennv_rosetta import check_device

    native = (
        "set firewall bridge forward filter default-action accept\n"
        "set firewall bridge forward filter rule 50 action drop\n"
        f"set firewall bridge forward filter rule 50 inbound-interface name {name}\n"
        "set firewall bridge forward filter rule 50 outbound-interface name eth1\n"
    )
    definitions = "set interfaces ethernet eth1 description RECEIVER\n"
    report = check_device("vyos", native)
    assert {r.code for r in report.candidate.unresolved} == {
        "bridge-filter-inbound-interface",
        "bridge-filter-outbound-interface",
    }
    assert {r.code for r in check_device("vyos", definitions + native).candidate.unresolved} == {
        "bridge-filter-inbound-interface"
    }
    assert parse("vyos", translate("vyos", parse("vyos", native))) == parse("vyos", native)
    assert (
        check_device(
            "vyos", native, readback=native.replace("name eth1\n", "name eth7\n")
        ).comparison
        == "different"
    )


@pytest.mark.parametrize(
    "name",
    [
        "eth00",
        "eth0.0",
        "eth1.4095",
        "eth2.099",
        "bond3.99.1",
        "br20.30",
        ".",
        "..",
        "eth*",
        "-",
        "eth1:2",
        "eth１２",
    ],
)
def test_interface_requires_an_exact_supported_ethernet_name(name):
    with pytest.raises(ConfigError):
        parse(
            "vyos",
            f"set firewall bridge forward filter default-action accept\nset firewall bridge forward filter rule 10 action drop\nset firewall bridge forward filter rule 10 inbound-interface name {name}\n",
        )
