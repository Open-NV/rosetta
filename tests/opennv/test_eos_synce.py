import pytest

from opennv_rosetta.eos_synce import Projection, render, validate
from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect


def project(text):
    projection = Projection("eos")
    for statement in inspect("eos", text).statements:
        projection.consume(statement)
    return projection.data()


def test_global_network_option_and_ethernet_priorities_round_trip():
    source = (
        "sync-e\n network option 1\nexit\n"
        "interface Ethernet1\n sync-e\n  priority 1\n"
        "interface Ethernet2/1\n sync-e\n  priority disabled\n"
        "interface Ethernet3\n sync-e\n"
    )
    data = project(source)
    assert data == {
        "profile": "eos",
        "network-option": 1,
        "interface": [
            {"name": "Ethernet1", "priority": 1},
            {"name": "Ethernet2/1", "priority": "disabled"},
            {"name": "Ethernet3"},
        ],
    }
    assert project(render("eos", data)) == data


def test_network_option_is_required_and_unique():
    with pytest.raises(ConfigError, match="network option"):
        project("sync-e\ninterface Ethernet1\n sync-e\n")
    with pytest.raises(ConfigError, match="Duplicate EOS SyncE network option"):
        project("sync-e\n network option 1\n network option 2\ninterface Ethernet1\n sync-e\n")


@pytest.mark.parametrize(
    "name",
    ["Ethernet0", "Ethernet01", "Ethernet1/0", "Ethernet1/01", "Management1", "Port-Channel1"],
)
def test_only_canonical_physical_ethernet_interfaces_are_accepted(name):
    with pytest.raises(ConfigError):
        project(f"sync-e\n network option 1\ninterface {name}\n sync-e\n")


@pytest.mark.parametrize(
    "source",
    [
        "sync-e\n network option 3\ninterface Ethernet1\n sync-e\n",
        "sync-e\n network option 1\ninterface Ethernet1\n sync-e\n  priority 0\n",
        "sync-e\n network option 1\ninterface Ethernet1\n sync-e\n  priority 256\n",
        "sync-e\n network option 1\ninterface Ethernet1\n sync-e\n  priority 01\n",
        "sync-e\n network option 1\ninterface Ethernet1\n sync-e\n  priority 1\n  priority 2\n",
        "sync-e\n network option 1\ninterface Ethernet1\n sync-e\n  unsupported value\n",
        "sync-e\n network option 1\ninterface Ethernet1\n  priority 1\n",
        "sync-e\n network option 1\ninterface Ethernet1\n sync-e\n  priority 1\n   priority 2\n",
        "sync-e\n sync-e\n network option 1\ninterface Ethernet1\n sync-e\n",
    ],
)
def test_malformed_duplicate_or_wrong_scope_statements_fail(source):
    with pytest.raises(ConfigError):
        project(source)


def test_sync_e_on_non_ethernet_interface_fails_even_with_valid_port():
    source = (
        "sync-e\n network option 1\n"
        "interface Ethernet1\n sync-e\n"
        "interface Port-Channel1\n sync-e\n"
    )
    with pytest.raises(ConfigError, match="physical EOS Ethernet"):
        project(source)


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "iosxe", "network-option": 1, "interface": [{"name": "Ethernet1"}]},
        {"profile": "eos", "network-option": True, "interface": [{"name": "Ethernet1"}]},
        {"profile": "eos", "network-option": 1, "interface": []},
        {
            "profile": "eos",
            "network-option": 1,
            "interface": [{"name": "Ethernet1", "priority": 0}],
        },
        {
            "profile": "eos",
            "network-option": 1,
            "interface": [{"name": "Ethernet1", "priority": True}],
        },
        {
            "profile": "eos",
            "network-option": 1,
            "interface": [{"name": "Ethernet1"}, {"name": "Ethernet1"}],
        },
    ],
)
def test_typed_validation_rejects_bad_profile_values_and_duplicates(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_render_rejects_profile_mismatch():
    data = {"profile": "eos", "network-option": 2, "interface": [{"name": "Ethernet1"}]}
    with pytest.raises(ConfigError, match="cannot change profiles"):
        render("iosxe", data)
