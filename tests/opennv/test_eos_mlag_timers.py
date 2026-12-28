from types import SimpleNamespace

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.multichassis import Projection, render, validate


def project(native):
    projection = Projection("eos")
    for line in native.splitlines():
        command = line.strip()
        parents = () if command == "mlag configuration" else ("mlag configuration",)
        if not projection.consume(SimpleNamespace(command=command, parents=parents)):
            raise ConfigError("Unrecognized test MLAG statement")
    return projection.data()


def test_eos_mlag_heartbeat_parses_and_roundtrips_reciprocal_endpoint():
    left = """mlag configuration
 domain-id LAB
 local-interface Vlan4094
 peer-address 192.0.2.2
 peer-link Port-Channel10
 peer-address heartbeat 198.51.100.2 vrf MGMT
"""
    right = left.replace("198.51.100.2", "198.51.100.1").replace("192.0.2.2", "192.0.2.1")
    for native, heartbeat in ((left, "198.51.100.2"), (right, "198.51.100.1")):
        data = project(native)
        assert data["heartbeat"] == {"peer-address": heartbeat, "vrf": "MGMT"}
        assert project(render("eos", data)) == data


@pytest.mark.parametrize(
    "native,expected",
    [
        ("reload-delay 300", 300),
        ("reload-delay mlag 900", 900),
        ("reload-delay non-mlag 1200", 1200),
        ("reload-delay mlag infinity", "infinity"),
    ],
)
def test_eos_mlag_reload_delay_forms(native, expected):
    row = project(f"mlag configuration\n domain-id LAB\n {native}\n")
    key = "reload-delay-non-mlag" if "non-mlag" in native else "reload-delay"
    assert row[key] == expected
    assert project(render("eos", row)) == row


def test_eos_mlag_reload_delay_mode_is_typed():
    row = project(
        "mlag configuration\n domain-id LAB\n reload-delay 300\n reload-delay mode lacp standby\n",
    )
    assert row["reload-delay-mode"] == "lacp-standby"
    assert "reload-delay mode lacp standby" in render("eos", row)


@pytest.mark.parametrize(
    "native",
    [
        "reload-delay 86401",
        "reload-delay 0900",
        "reload-delay non-mlag 99999",
        "reload-delay mode lacp active",
        "peer-address heartbeat 224.0.0.1",
        "peer-address heartbeat 127.0.0.1",
        "peer-address heartbeat 198.51.100.2 vrf MGMT extra",
    ],
)
def test_invalid_eos_mlag_timer_or_heartbeat_is_rejected(native):
    with pytest.raises(ConfigError):
        project(f"mlag configuration\n domain-id LAB\n {native}\n")


def test_domain_remains_required_for_timer_and_heartbeat_fields():
    for native in (
        "mlag configuration\n reload-delay mlag 300\n",
        "mlag configuration\n peer-address heartbeat 198.51.100.2\n",
    ):
        with pytest.raises(ConfigError, match="Missing multichassis domain identifier"):
            project(native)


def test_repeated_timer_and_heartbeat_settings_fail_closed():
    with pytest.raises(ConfigError):
        project("mlag configuration\n domain-id LAB\n reload-delay 300\n reload-delay mlag 300\n")
    with pytest.raises(ConfigError):
        project(
            "mlag configuration\n domain-id LAB\n"
            " peer-address heartbeat 198.51.100.2\n"
            " peer-address heartbeat 198.51.100.2\n"
        )


@pytest.mark.parametrize(
    "row",
    [
        {"profile": "eos", "heartbeat": {"peer-address": "0.0.0.0"}},
        {"profile": "eos", "heartbeat": {"peer-address": "198.51.100.2", "extra": "x"}},
        {"profile": "eos", "reload-delay": -1},
        {"profile": "eos", "reload-delay": 86401},
        {"profile": "eos", "reload-delay-mode": "lacp-active"},
        {"profile": "nxos", "domain": "10", "reload-delay": 300},
    ],
)
def test_direct_data_validation_rejects_invalid_timer_inventory(row):
    with pytest.raises(ConfigError):
        validate(row)


def test_nxos_timer_commands_are_not_accepted():
    projection = Projection("nxos")
    assert projection.consume(SimpleNamespace(command="vpc domain 10", parents=()))
    assert not projection.consume(
        SimpleNamespace(command="reload-delay 300", parents=("vpc domain 10",))
    )
