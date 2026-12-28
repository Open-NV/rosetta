from types import SimpleNamespace

import pytest

from opennv_rosetta.eos_vlan_controls import (
    Projection,
    interface_lines,
    interface_names,
    render,
    render_definitions,
    validate,
    vlan_ids,
    vlan_lines,
)
from opennv_rosetta.model import ConfigError


def stmt(command, parents=()):
    return SimpleNamespace(command=command, parents=parents)


NATIVE = [
    ("trunk group peer-a", ("vlan 12",)),
    ("trunk group peer-b", ("vlan 4094",)),
    ("switchport trunk group peer-a", ("interface Port-Channel7",)),
    ("switchport trunk group peer-b", ("interface Port-Channel2000",)),
    ("no autostate", ("interface Vlan12",)),
    ("no autostate", ("interface Vlan4094",)),
    ("no spanning-tree vlan-id 12", ()),
    ("no spanning-tree vlan-id 4094", ()),
]


def build(rows=NATIVE, platform="eos"):
    projection = Projection(platform)
    for command, parents in rows:
        projection.consume(stmt(command, parents))
    return projection


EXPECTED = {
    "profile": "eos",
    "vlan-trunk-groups": [
        {"vlan-id": 12, "name": "peer-a"},
        {"vlan-id": 4094, "name": "peer-b"},
    ],
    "interface-trunk-groups": [
        {"interface": "Port-Channel7", "name": "peer-a"},
        {"interface": "Port-Channel2000", "name": "peer-b"},
    ],
    "autostate-disabled": [12, 4094],
    "stp-disabled-vlans": [12, 4094],
}


def test_multiple_eos_vlan_controls_project_and_render_in_native_scopes():
    data = build().data()
    assert data == EXPECTED
    assert vlan_ids(data) == {12, 4094}
    assert vlan_lines("eos", 12, data) == ["trunk group peer-a"]
    assert vlan_lines("eos", 4094, data) == ["trunk group peer-b"]
    assert vlan_lines("eos", 100, data) == []
    assert interface_names(data) == {"Port-Channel7", "Port-Channel2000", "Vlan12", "Vlan4094"}
    assert interface_lines("eos", "Port-Channel7", data) == ["switchport trunk group peer-a"]
    assert interface_lines("eos", "Port-Channel2000", data) == ["switchport trunk group peer-b"]
    assert interface_lines("eos", "Vlan4094", data) == ["no autostate"]
    assert interface_lines("eos", "Port-Channel11", data) == []
    assert (
        render_definitions("eos", data)
        == "no spanning-tree vlan-id 12\nno spanning-tree vlan-id 4094\n"
    )
    assert render("eos", data) == (
        "vlan 12\n trunk group peer-a\n!\n"
        "vlan 4094\n trunk group peer-b\n!\n"
        "interface Port-Channel2000\n switchport trunk group peer-b\n!\n"
        "interface Port-Channel7\n switchport trunk group peer-a\n!\n"
        "interface Vlan12\n no autostate\n!\n"
        "interface Vlan4094\n no autostate\n!\n"
        "no spanning-tree vlan-id 12\nno spanning-tree vlan-id 4094\n"
    )


def test_projection_preserves_partial_explicit_settings_without_inventing_peers():
    data = build(NATIVE[:2]).data()
    assert data == {
        "profile": "eos",
        "vlan-trunk-groups": [
            {"vlan-id": 12, "name": "peer-a"},
            {"vlan-id": 4094, "name": "peer-b"},
        ],
    }
    assert vlan_ids(data) == {12, 4094}
    assert interface_names(data) == set()


def test_unrelated_eos_commands_are_not_consumed():
    projection = Projection("eos")
    assert not projection.consume(stmt("name unrelated"))
    assert not projection.consume(stmt("switchport mode trunk", ("interface Port-Channel20",)))
    assert not projection.consume(stmt("vlan 12"))
    assert projection.data() is None


@pytest.mark.parametrize(
    "row",
    [
        ("trunk group", ("vlan 12",)),
        ("trunk group bad/name", ("vlan 12",)),
        ("no trunk group peer-a", ("vlan 12",)),
        ("trunk group peer-a", ("vlan 0",)),
        ("trunk group peer-a", ("vlan 4095",)),
        ("switchport trunk group", ("interface Port-Channel7",)),
        ("switchport trunk group peer-a", ("interface Port-Channel0",)),
        ("switchport trunk group peer-a", ("interface Port-Channel020",)),
        ("switchport trunk group peer-a", ("interface Port-Channel1000000",)),
        ("no switchport trunk group peer-a", ("interface Port-Channel7",)),
        ("no autostate", ("interface Vlan0",)),
        ("no autostate", ("interface Vlan4095",)),
        ("autostate", ("interface Vlan12",)),
        ("default autostate", ("interface Vlan12",)),
        ("no spanning-tree vlan-id 12-14", ()),
        ("no spanning-tree vlan-id 12,14", ()),
        ("no spanning-tree vlan-id 012", ()),
        ("no spanning-tree vlan-id 4095", ()),
        ("spanning-tree vlan-id 12", ()),
    ],
)
def test_malformed_or_ambiguous_supported_command_fails_closed(row):
    with pytest.raises(ConfigError):
        Projection("eos").consume(stmt(*row))


@pytest.mark.parametrize(
    "rows",
    [
        [NATIVE[0], NATIVE[0]],
        [NATIVE[2], NATIVE[2]],
        [NATIVE[4], NATIVE[4]],
        [NATIVE[6], NATIVE[6]],
        [("trunk group peer-a", ("vlan 12",)), ("trunk group peer-a", ("vlan 12",))],
    ],
)
def test_duplicate_assignments_fail_closed(rows):
    projection = Projection("eos")
    with pytest.raises(ConfigError):
        for command, parents in rows:
            projection.consume(stmt(command, parents))


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "eos", "vlan-trunk-groups": [{"vlan-id": True, "name": "peer"}]},
        {"profile": "eos", "vlan-trunk-groups": [{"vlan-id": 4095, "name": "peer"}]},
        {"profile": "eos", "vlan-trunk-groups": [{"vlan-id": 10, "name": "bad/name"}]},
        {
            "profile": "eos",
            "interface-trunk-groups": [{"interface": "Port-Channel01", "name": "peer"}],
        },
        {
            "profile": "eos",
            "interface-trunk-groups": [{"interface": "Port-Channel1000000", "name": "peer"}],
        },
        {"profile": "eos", "autostate-disabled": [True]},
        {"profile": "eos", "stp-disabled-vlans": [0]},
        {"profile": "eos", "stp-disabled-vlans": [12, 12]},
        {"profile": "eos", "unexpected": True},
        {"profile": "nxos", "stp-disabled-vlans": [12]},
        {"profile": "eos"},
    ],
)
def test_direct_model_validation_is_exact_and_strict(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_wrong_profile_rendering_is_rejected():
    assert not Projection("nxos").consume(stmt("no spanning-tree vlan-id 12"))
    with pytest.raises(ConfigError):
        render("nxos", EXPECTED)
    with pytest.raises(ConfigError):
        vlan_lines("nxos", 12, EXPECTED)
    with pytest.raises(ConfigError):
        interface_lines("nxos", "Vlan12", EXPECTED)
