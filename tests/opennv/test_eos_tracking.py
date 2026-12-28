from __future__ import annotations

import pytest

from opennv_rosetta.eos_tracking import consume, lines, validate
from opennv_rosetta.model import ConfigError


def test_campaign_tracking_declaration_projects_and_renders_canonically():
    system = {}
    assert consume("track LINK-LAB interface ethernet 3 line-protocol", system)
    assert system == {
        "eos-track": [{"name": "LINK-LAB", "interface": "Ethernet3", "mode": "line-protocol"}]
    }
    validate(system)
    assert lines(system) == ["track LINK-LAB interface ethernet 3 line-protocol"]


@pytest.mark.parametrize(
    ("native", "interface"),
    [
        ("track ETH1 interface ethernet 1/1 line-protocol", "Ethernet1/1"),
        ("track LOOP0 interface loopback 0 line-protocol", "Loopback0"),
        ("track MGMT0 interface management 0 line-protocol", "Management0"),
        ("track PO7 interface port-channel 7 line-protocol", "Port-Channel7"),
        ("track VLAN12 interface vlan 12 line-protocol", "Vlan12"),
        ("track VX9 interface vxlan 9 line-protocol", "Vxlan9"),
    ],
)
def test_supported_interface_kinds_round_trip(native, interface):
    system = {}
    assert consume(native, system)
    assert system["eos-track"][0]["interface"] == interface
    assert lines(system) == [native]


def test_unrelated_and_numeric_ios_tracking_lines_are_left_unconsumed():
    assert consume("ip routing", {}) is False
    assert consume("track 20 interface Ethernet3 line-protocol", {}) is False


@pytest.mark.parametrize(
    "native",
    [
        "track LINK-LAB interface serial 0 line-protocol",
        "track LINK-LAB interface ethernet 3 ip-routing",
        "track LINK-LAB interface ethernet 3 line-protocol extra",
        "track LINK-LAB interface ethernet 0/3/1/2 line-protocol",
        "track LINK-LAB interface ethernet 03 line-protocol",
        "track LINK-LAB interface ethernet -3 line-protocol",
        "track LINK-LAB interface ethernet 3 line-protocol ",
        "track LINK-LAB interface ethernet 3 line-protocol; no track OTHER",
        "no track LINK-LAB",
        "default track LINK-LAB",
    ],
)
def test_unsupported_and_deletion_forms_fail_closed(native):
    with pytest.raises(ConfigError):
        consume(native, {})


def test_names_are_unique_and_existing_system_entries_are_preserved():
    system = {"hostname": "lab-eos"}
    assert consume("track LINK-A interface ethernet 1 line-protocol", system)
    assert consume("track LINK-B interface ethernet 2 line-protocol", system)
    assert system["hostname"] == "lab-eos"
    with pytest.raises(ConfigError):
        consume("track LINK-A interface ethernet 3 line-protocol", system)
    assert [row["name"] for row in system["eos-track"]] == ["LINK-A", "LINK-B"]


@pytest.mark.parametrize(
    "system",
    [
        {"eos-track": []},
        {"eos-track": [{"name": "bad name", "interface": "Ethernet3", "mode": "line-protocol"}]},
        {"eos-track": [{"name": "A", "interface": "Ethernet3", "mode": "ip-routing"}]},
        {
            "eos-track": [
                {"name": "A", "interface": "Ethernet3", "mode": "line-protocol", "extra": True}
            ]
        },
        {
            "eos-track": [
                {"name": "A", "interface": "Ethernet3", "mode": "line-protocol"},
                {"name": "A", "interface": "Ethernet4", "mode": "line-protocol"},
            ]
        },
        {"eos-track": [{"name": "A", "interface": "Ethernet3/", "mode": "line-protocol"}]},
    ],
)
def test_validation_rejects_ambiguous_or_unrepresentable_candidates(system):
    with pytest.raises(ConfigError):
        validate(system)
    with pytest.raises(ConfigError):
        lines(system)


def test_module_leaves_unrelated_system_data_untouched():
    system = {"interface-track": [{"id": 8, "interface": "Ethernet8", "mode": "line-protocol"}]}
    assert consume("track LINK-LAB interface ethernet 3 line-protocol", system)
    assert lines(system) == ["track LINK-LAB interface ethernet 3 line-protocol"]
    assert system["interface-track"][0]["id"] == 8
