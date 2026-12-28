from types import SimpleNamespace

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.stackwise_ports import (
    Projection,
    interface_lines,
    interface_names,
    render,
    validate,
)


def stmt(command, parents=()):
    return SimpleNamespace(command=command, parents=parents)


def test_two_peer_numbers_render_with_separate_svl_and_dad_ports():
    p = Projection("iosxe")
    assert p.consume(stmt("stackwise-virtual link 10", ("interface TenGigabitEthernet1/0/38",)))
    assert p.consume(stmt("stackwise-virtual link 10", ("interface TenGigabitEthernet2/0/38",)))
    assert p.consume(
        stmt("stackwise-virtual dual-active-detection", ("interface TenGigabitEthernet1/0/40",))
    )
    assert p.consume(
        stmt("stackwise-virtual dual-active-detection", ("interface TenGigabitEthernet2/0/40",))
    )
    data = p.data()
    assert data == {
        "profile": "iosxe",
        "interface": [
            {"name": "TenGigabitEthernet1/0/38", "stackwise-virtual-link": 10},
            {"name": "TenGigabitEthernet2/0/38", "stackwise-virtual-link": 10},
            {"name": "TenGigabitEthernet1/0/40", "dual-active-detection": True},
            {"name": "TenGigabitEthernet2/0/40", "dual-active-detection": True},
        ],
    }
    assert interface_names(data) == [row["name"] for row in data["interface"]]
    assert interface_lines("iosxe", "TenGigabitEthernet2/0/40", data) == [
        "stackwise-virtual dual-active-detection"
    ]
    assert render("iosxe", data) == (
        "interface TenGigabitEthernet1/0/38\n stackwise-virtual link 10\n"
        "interface TenGigabitEthernet2/0/38\n stackwise-virtual link 10\n"
        "interface TenGigabitEthernet1/0/40\n stackwise-virtual dual-active-detection\n"
        "interface TenGigabitEthernet2/0/40\n stackwise-virtual dual-active-detection\n"
    )


def test_projection_preserves_link_id_independent_of_domain_and_supports_ethernet_families():
    p = Projection("iosxe")
    assert p.consume(stmt("stackwise-virtual link 255", ("interface FortyGigabitEthernet1/1/1",)))
    assert p.consume(
        stmt("stackwise-virtual dual-active-detection", ("interface TwentyFiveGigE2/0/1",))
    )
    assert p.data()["interface"] == [
        {"name": "FortyGigabitEthernet1/1/1", "stackwise-virtual-link": 255},
        {"name": "TwentyFiveGigE2/0/1", "dual-active-detection": True},
    ]


@pytest.mark.parametrize(
    "command",
    [
        "stackwise-virtual link 0",
        "stackwise-virtual link 256",
        "stackwise-virtual link 01",
        "stackwise-virtual link +1",
        "stackwise-virtual link 1 extra",
        "stackwise-virtual dual-active-detection extra",
        "no stackwise-virtual link 1",
    ],
)
def test_malformed_commands_fail_closed(command):
    p = Projection("iosxe")
    with pytest.raises(ConfigError):
        p.consume(stmt(command, ("interface TenGigabitEthernet1/0/1",)))


@pytest.mark.parametrize(
    "parents",
    [(), ("stackwise-virtual",), ("interface TenGigabitEthernet1/0/1", "channel-group 1")],
)
def test_only_direct_interface_scope_is_supported(parents):
    with pytest.raises(ConfigError):
        Projection("iosxe").consume(stmt("stackwise-virtual link 1", parents))


@pytest.mark.parametrize(
    "name",
    [
        "TenGigabitEthernet0/0/1",
        "TenGigabitEthernet3/0/1",
        "TenGigabitEthernet01/0/1",
        "tengigabitethernet1/0/1",
        "TenGigabitEthernet1/0/01",
        "TenGigabitEthernet1/0/1.10",
        "Port-channel1",
        "Serial1/0/1",
    ],
)
def test_noncanonical_or_nonphysical_interface_is_rejected(name):
    with pytest.raises(ConfigError):
        Projection("iosxe").consume(
            stmt("stackwise-virtual dual-active-detection", (f"interface {name}",))
        )


def test_one_physical_interface_cannot_be_both_svl_and_dad():
    p = Projection("iosxe")
    p.consume(stmt("stackwise-virtual link 1", ("interface TenGigabitEthernet1/0/1",)))
    with pytest.raises(ConfigError):
        p.consume(
            stmt("stackwise-virtual dual-active-detection", ("interface TenGigabitEthernet1/0/1",))
        )
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": "iosxe",
                "interface": [
                    {
                        "name": "TenGigabitEthernet1/0/1",
                        "stackwise-virtual-link": 1,
                        "dual-active-detection": True,
                    }
                ],
            }
        )


@pytest.mark.parametrize(
    "data",
    [
        {
            "profile": "iosxe",
            "interface": [{"name": "TenGigabitEthernet1/0/1", "stackwise-virtual-link": "1"}],
        },
        {
            "profile": "iosxe",
            "interface": [{"name": "TenGigabitEthernet1/0/1", "stackwise-virtual-link": True}],
        },
        {
            "profile": "iosxe",
            "interface": [{"name": "TenGigabitEthernet1/0/1", "stackwise-virtual-link": 0}],
        },
        {
            "profile": "iosxe",
            "interface": [{"name": "TenGigabitEthernet1/0/1", "dual-active-detection": 1}],
        },
        {
            "profile": "iosxe",
            "interface": [{"name": "TenGigabitEthernet1/0/1", "dual-active-detection": False}],
        },
        {
            "profile": "iosxe",
            "interface": [
                {"name": "TenGigabitEthernet1/0/1", "dual-active-detection": True, "other": True}
            ],
        },
        {
            "profile": "iosxe",
            "interface": [
                {"name": "TenGigabitEthernet1/0/1", "dual-active-detection": True},
                {"name": "TenGigabitEthernet1/0/1", "dual-active-detection": True},
            ],
        },
        {
            "profile": "ios",
            "interface": [{"name": "TenGigabitEthernet1/0/1", "dual-active-detection": True}],
        },
    ],
)
def test_direct_model_validation_rejects_invalid_types_duplicates_and_fields(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_profile_is_bound_to_autonomous_iosxe():
    with pytest.raises(ConfigError):
        Projection("iosxe_sdwan")
    with pytest.raises(ConfigError):
        render(
            "iosxe_sdwan",
            {
                "profile": "iosxe",
                "interface": [{"name": "TenGigabitEthernet1/0/1", "dual-active-detection": True}],
            },
        )
