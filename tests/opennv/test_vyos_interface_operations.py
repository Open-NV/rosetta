"""Static documentation checks for VyOS Ethernet operational examples."""

import json
import re
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse

ROOT = Path(__file__).resolve().parents[2]
OPS_PATH = ROOT / "fixtures/operations/vyos.json"
EXPECTED = {
    "vyos-show-interfaces-ethernet": (
        "Ethernet identity",
        "show interfaces ethernet",
        "https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html",
    ),
    "vyos-show-ethernet-physical": (
        "Optics and PHY",
        "show interfaces ethernet eth0 physical",
        "https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html",
    ),
    "vyos-show-ethernet-offload": (
        "NIC offload",
        "show interfaces ethernet eth0 physical offload",
        "https://docs.vyos.io/en/rolling/configuration/interfaces/ethernet.html",
    ),
    "vyos-show-bonding-detail": (
        "LACP",
        "show interfaces bonding bond0 detail",
        "https://docs.vyos.io/en/rolling/configuration/interfaces/bonding.html",
    ),
}


@pytest.fixture(scope="module")
def interface_operations():
    return {case["id"]: case for case in json.loads(OPS_PATH.read_text()) if case["id"] in EXPECTED}


def test_documented_ethernet_commands_match_official_sources(interface_operations):
    assert set(interface_operations) == set(EXPECTED)
    for case_id, (feature, command, source) in EXPECTED.items():
        case = interface_operations[case_id]
        assert set(case) == {"id", "feature", "source", "assumption", "native"}
        assert (case["feature"], case["native"], case["source"]) == (
            feature,
            command,
            source,
        )
        assert len(case["assumption"]) > 45
        assert re.fullmatch(r"vyos-[a-z0-9-]+", case_id)
        assert re.fullmatch(r"show [A-Za-z0-9. /:_-]+", command)


@pytest.mark.parametrize("command", [case[1] for case in EXPECTED.values()])
def test_operational_examples_are_not_persistent_configuration(command):
    with pytest.raises(ConfigError):
        parse("vyos", command + "\n")
