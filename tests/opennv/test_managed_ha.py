from types import SimpleNamespace

import pytest

from opennv_rosetta.managed_ha import Projection, interface_lines, interface_names, render, validate
from opennv_rosetta.model import ConfigError

ROOT = ("redundancy", "application redundancy")


def stmt(command, parents=()):
    return SimpleNamespace(command=command, parents=parents)


def projection(native_lines):
    p = Projection("iosxe_sdwan")
    for line, parents in native_lines:
        assert p.consume(stmt(line, parents))
    return p


def test_managed_ha_group_hierarchy_and_renderer_roundtrip():
    p = projection(
        [
            ("redundancy", ()),
            ("application redundancy", ("redundancy",)),
            ("group 1", ROOT),
            ("preempt", (*ROOT, "group 1")),
            ("control GigabitEthernet6 protocol 1", (*ROOT, "group 1")),
            ("data GigabitEthernet6", (*ROOT, "group 1")),
            ("asymmetric-routing interface GigabitEthernet6", (*ROOT, "group 1")),
            ("asymmetric-routing always-divert enable", (*ROOT, "group 1")),
            ("track 950 ha-wan-tracker", (*ROOT, "group 1")),
            ("vpn 3", (*ROOT, "group 1")),
            ("track-enable 32763", (*ROOT, "group 1")),
            ("init-role standby", (*ROOT, "group 1")),
            ("path-optimization", (*ROOT, "group 1")),
        ]
    )
    expected = {
        "profile": "iosxe_sdwan",
        "group": [
            {
                "id": 1,
                "preempt": True,
                "control": {"interface": "GigabitEthernet6", "protocol": 1},
                "data-interface": "GigabitEthernet6",
                "asymmetric-routing-interface": ["GigabitEthernet6"],
                "always-divert": True,
                "track": [{"id": 950, "name": "ha-wan-tracker"}],
                "vpn": [3],
                "track-enable": 32763,
                "init-role": "standby",
                "path-optimization": True,
            }
        ],
    }
    assert p.data() == expected
    assert render("iosxe_sdwan", expected).endswith("\n")
    assert "redundancy rii" not in render("iosxe_sdwan", expected)


def test_multiple_independent_groups_and_vpn_ownership():
    p = projection(
        [
            ("redundancy", ()),
            ("application redundancy", ("redundancy",)),
            ("group 1", ROOT),
            ("vpn 3", (*ROOT, "group 1")),
            ("group 2", ROOT),
            ("vpn 4", (*ROOT, "group 2")),
        ]
    )
    assert [row["id"] for row in p.data()["group"]] == [1, 2]
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": "iosxe_sdwan",
                "group": [
                    {"id": 1, "vpn": [3]},
                    {"id": 2, "vpn": [3]},
                ],
            }
        )


def test_application_parent_scope_is_preserved_without_a_group():
    p = projection([("redundancy", ()), ("application redundancy", ("redundancy",))])
    expected = {"profile": "iosxe_sdwan", "application-enabled": True}
    assert p.data() == expected
    assert render("iosxe_sdwan", expected) == "redundancy\n application redundancy\n !\n!\n"
    validate(expected)


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "iosxe_sdwan", "application-enabled": False},
        {
            "profile": "iosxe_sdwan",
            "application-enabled": True,
            "group": [{"id": 1, "preempt": True}],
        },
    ],
)
def test_application_parent_flag_is_true_and_parent_only(data):
    with pytest.raises(ConfigError):
        validate(data)


@pytest.mark.parametrize(
    "native",
    [
        "group 3",
        "group 0",
        "group 01",
        "vpn 0",
        "vpn 03",
        "vpn 512",
        "vpn 65536",
        "track 999999 tracker",
        "track-enable 70000",
        "control Serial0/0/0 protocol 1",
        "asymmetric-routing interface GigabitEthernet1;bad",
    ],
)
def test_invalid_or_out_of_scope_values_fail_closed(native):
    p = Projection("iosxe_sdwan")
    p.consume(stmt("redundancy"))
    p.consume(stmt("application redundancy", ("redundancy",)))
    if native.startswith("group"):
        with pytest.raises(ConfigError):
            p.consume(stmt(native, ROOT))
        return
    p.consume(stmt("group 1", ROOT))
    with pytest.raises(ConfigError):
        p.consume(stmt(native, (*ROOT, "group 1")))
        p.data()


def test_duplicate_contexts_settings_and_group_ids_are_rejected():
    p = Projection("iosxe_sdwan")
    p.consume(stmt("redundancy"))
    with pytest.raises(ConfigError):
        p.consume(stmt("redundancy"))
    p = Projection("iosxe_sdwan")
    p.consume(stmt("redundancy"))
    p.consume(stmt("application redundancy", ("redundancy",)))
    p.consume(stmt("group 1", ROOT))
    with pytest.raises(ConfigError):
        p.consume(stmt("group 1", ROOT))
    p.consume(stmt("preempt", (*ROOT, "group 1")))
    with pytest.raises(ConfigError):
        p.consume(stmt("preempt", (*ROOT, "group 1")))


def test_direct_data_validation_rejects_string_numbers_and_unknown_fields():
    with pytest.raises(ConfigError):
        validate({"profile": "iosxe_sdwan", "group": [{"id": "1"}]})
    with pytest.raises(ConfigError):
        validate({"profile": "iosxe_sdwan", "group": [{"id": 1, "priority": 10}]})
    with pytest.raises(ConfigError):
        render("iosxe", {"profile": "iosxe_sdwan", "group": [{"id": 1}]})


def test_profile_is_bound():
    with pytest.raises(ConfigError):
        Projection("iosxe")


def test_interface_level_rii_is_separate_and_emits_canonically():
    p = Projection("iosxe_sdwan")
    assert p.consume(stmt("redundancy rii 350", ("interface GigabitEthernet7",)))
    assert p.consume(stmt("redundancy rii 351", ("interface GigabitEthernet3.104",)))
    data = p.data()
    assert data == {
        "profile": "iosxe_sdwan",
        "rii": [
            {"interface": "GigabitEthernet7", "id": 350},
            {"interface": "GigabitEthernet3.104", "id": 351},
        ],
    }
    assert interface_lines("iosxe_sdwan", "GigabitEthernet7", data) == ["redundancy rii 350"]
    assert interface_lines("iosxe_sdwan", "GigabitEthernet8", data) == []
    assert render("iosxe_sdwan", data) == ""
    assert interface_names(data) == ["GigabitEthernet7", "GigabitEthernet3.104"]


@pytest.mark.parametrize("parents", [(), ("redundancy",), ("interface GigabitEthernet1", "vrrp 1")])
def test_rii_rejects_wrong_or_nested_scope(parents):
    p = Projection("iosxe_sdwan")
    with pytest.raises(ConfigError):
        p.consume(stmt("redundancy rii 350", parents))


@pytest.mark.parametrize(
    "name",
    ["GigabitEthernet01", "gigabitethernet1", "Serial0/0", "Tunnel1", "GigabitEthernet1;shutdown"],
)
def test_rii_rejects_noncanonical_or_non_ethernet_names(name):
    p = Projection("iosxe_sdwan")
    with pytest.raises(ConfigError):
        p.consume(stmt("redundancy rii 350", (f"interface {name}",)))


@pytest.mark.parametrize("rii", ["0", "65536", "350x", "-1"])
def test_rii_numeric_range_is_enforced(rii):
    p = Projection("iosxe_sdwan")
    with pytest.raises(ConfigError):
        p.consume(stmt(f"redundancy rii {rii}", ("interface GigabitEthernet7",)))


def test_rii_rejects_leading_zero_identifier():
    with pytest.raises(ConfigError):
        Projection("iosxe_sdwan").consume(
            stmt("redundancy rii 0350", ("interface GigabitEthernet7",))
        )


def test_empty_parent_and_group_contexts_are_rejected():
    with pytest.raises(ConfigError):
        Projection("iosxe_sdwan").consume(stmt("application redundancy", ("redundancy",)))
    p = Projection("iosxe_sdwan")
    p.consume(stmt("redundancy"))
    with pytest.raises(ConfigError):
        p.data()
    p = Projection("iosxe_sdwan")
    p.consume(stmt("redundancy"))
    p.consume(stmt("application redundancy", ("redundancy",)))
    p.consume(stmt("group 1", ROOT))
    with pytest.raises(ConfigError):
        p.data()


def test_rii_duplicates_are_rejected_and_interface_renderer_is_profile_bound():
    p = Projection("iosxe_sdwan")
    p.consume(stmt("redundancy rii 350", ("interface GigabitEthernet7",)))
    p.consume(stmt("redundancy rii 350", ("interface GigabitEthernet8",)))
    with pytest.raises(ConfigError):
        p.data()
    data = {"profile": "iosxe_sdwan", "rii": [{"interface": "GigabitEthernet7", "id": 350}]}
    with pytest.raises(ConfigError):
        interface_lines("iosxe", "GigabitEthernet7", data)


def test_rii_data_rejects_duplicate_interface_and_string_identifier():
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": "iosxe_sdwan",
                "rii": [
                    {"interface": "GigabitEthernet7", "id": 350},
                    {"interface": "GigabitEthernet7", "id": 351},
                ],
            }
        )
    with pytest.raises(ConfigError):
        validate(
            {"profile": "iosxe_sdwan", "rii": [{"interface": "GigabitEthernet7", "id": "350"}]}
        )
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": "iosxe_sdwan",
                "group": [{"id": 1, "control": {"interface": "GigabitEthernet7", "protocol": 1}}],
                "rii": [{"interface": "GigabitEthernet7", "id": 350}],
            }
        )


def test_group_typed_data_rejects_empty_group_and_null_or_empty_members():
    for row in (
        {"id": 1},
        {"id": 1, "control": None},
        {"id": 1, "vpn": []},
        {"id": 1, "track": [None]},
        {"id": 1, "asymmetric-routing-interface": [None]},
    ):
        with pytest.raises(ConfigError):
            validate({"profile": "iosxe_sdwan", "group": [row]})


def test_empty_application_context_is_rejected_even_with_interface_rii():
    p = Projection("iosxe_sdwan")
    p.consume(stmt("redundancy"))
    p.consume(stmt("application redundancy", ("redundancy",)))
    p.consume(stmt("redundancy rii 350", ("interface GigabitEthernet7",)))
    assert p.data() == {
        "profile": "iosxe_sdwan",
        "application-enabled": True,
        "rii": [{"interface": "GigabitEthernet7", "id": 350}],
    }
