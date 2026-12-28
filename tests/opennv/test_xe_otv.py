import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.xe_otv import (
    Projection,
    interface_commands,
    render,
    render_definitions,
    validate,
)


def project(native):
    projection = Projection("iosxe")
    for statement in inspect("iosxe", native).statements:
        projection.consume(statement)
    return projection.data()


def test_iosxe_otv_multicast_overlay_and_site_round_trip():
    native = (
        "otv site bridge-domain 100\n"
        "otv site-identifier 0000.0000.0100\n"
        "interface Overlay1\n"
        " no shutdown\n"
        " otv vpn-name LAB-OVERLAY\n"
        " description synthetic test overlay\n"
        " otv control-group 239.1.1.1\n"
        " otv data-group 232.1.1.0/28\n"
        " otv join-interface GigabitEthernet0/0/2\n"
    )
    data = project(native)
    assert data == {
        "profile": "iosxe",
        "site-bridge-domain": 100,
        "site-identifier": "0000.0000.0100",
        "overlay-interface": [
            {
                "id": 1,
                "data-group": ["232.1.1.0/28"],
                "enabled": True,
                "vpn-name": "LAB-OVERLAY",
                "description": "synthetic test overlay",
                "control-group": "239.1.1.1",
                "join-interface": "GigabitEthernet0/0/2",
            }
        ],
    }
    assert render_definitions("iosxe", data) == (
        "otv site bridge-domain 100\notv site-identifier 0000.0000.0100\n"
    )
    assert interface_commands("iosxe", data) == {
        "Overlay1": [
            "no shutdown",
            "otv vpn-name LAB-OVERLAY",
            "description synthetic test overlay",
            "otv control-group 239.1.1.1",
            "otv data-group 232.1.1.0/28",
            "otv join-interface GigabitEthernet0/0/2",
        ]
    }
    assert render("iosxe", data).endswith(" otv join-interface GigabitEthernet0/0/2\n")


def test_multiple_overlays_and_data_group_ranges():
    data = project(
        "interface overlay 0\n otv control-group 239.1.1.1\n"
        " otv data-group 232.1.1.0/28\n otv data-group 232.1.2.0/28\n"
        " otv join-interface Port-channel10\n"
        "interface overlay 512\n no shutdown\n otv control-group 239.1.1.2\n"
        " otv data-group 232.1.3.0/24\n otv join-interface TenGigabitEthernet0/0/0\n"
    )
    assert [row["id"] for row in data["overlay-interface"]] == [0, 512]
    assert len(data["overlay-interface"][0]["data-group"]) == 2


def test_documented_isis_timer_variants_round_trip():
    native = (
        "interface overlay 1\n otv control-group 239.1.1.1\n"
        " otv data-group 232.1.1.0/28\n otv join-interface TenGigabitEthernet0/0/0\n"
        " otv isis csnp-interval 100\n otv isis hello-interval minimal\n"
        " otv isis hello-multiplier 30\n otv isis lsp-interval 30\n"
        " no otv isis hello padding\n"
    )
    data = project(native)
    assert data["overlay-interface"][0]["isis-timers"] == {
        "csnp-interval": 100,
        "hello-interval": "minimal",
        "hello-multiplier": 30,
        "lsp-interval": 30,
        "hello-padding": False,
    }
    assert interface_commands("iosxe", data)["Overlay1"][-5:] == [
        "otv isis csnp-interval 100",
        "otv isis hello-interval minimal",
        "otv isis hello-multiplier 30",
        "otv isis lsp-interval 30",
        "no otv isis hello padding",
    ]


@pytest.mark.parametrize(
    "join_interface",
    [
        "POS0/0/0",
        "Loopback0",
        "Tunnel10",
        "GigabitEthernet0/0/0 ; no shutdown",
        "GigabitEthernet0/0/0 extra",
        "GigabitEthernet0/0/0/1/2/3",
    ],
)
def test_join_interface_rejects_non_ethernet_or_trailing_fields(join_interface):
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": "iosxe",
                "overlay-interface": [
                    {
                        "id": 1,
                        "control-group": "239.1.1.1",
                        "data-group": ["232.1.1.0/28"],
                        "join-interface": join_interface,
                        "enabled": False,
                    }
                ],
            }
        )


@pytest.mark.parametrize(
    "native",
    [
        "interface overlay 513\n",
        "otv site-identifier 1234\n",
        "interface overlay 1\n otv control-group 192.0.2.1\n otv data-group 232.1.1.0/28\n otv join-interface GigabitEthernet0/0/0\n",
        "interface overlay 1\n otv control-group 239.1.1.1\n otv data-group 231.1.1.0/24\n otv join-interface GigabitEthernet0/0/0\n",
        "interface overlay 1\n otv control-group 239.1.1.1\n otv data-group 232.1.1.1/28\n otv join-interface Loopback0\n",
        "interface overlay 1\n no shutdown\n no shutdown\n",
        "interface overlay 1\n otv mystery x\n",
    ],
)
def test_malformed_or_unsupported_native_fails_closed(native):
    with pytest.raises(ConfigError):
        project(native)


def test_duplicate_global_overlay_id_and_names_fail_closed():
    for native in (
        "otv site-identifier 0000.0000.0001\notv site-identifier 0000.0000.0002\n",
        "interface overlay 1\n otv control-group 239.1.1.1\n otv data-group 232.1.1.0/28\n otv join-interface GigabitEthernet0/0/0\n"
        "interface overlay 1\n otv control-group 239.1.1.2\n otv data-group 232.1.2.0/28\n otv join-interface GigabitEthernet0/0/1\n",
        "interface overlay 1\n otv vpn-name DUP\n otv control-group 239.1.1.1\n otv data-group 232.1.1.0/28\n otv join-interface GigabitEthernet0/0/0\n"
        "interface overlay 2\n otv vpn-name DUP\n otv control-group 239.1.1.2\n otv data-group 232.1.2.0/28\n otv join-interface GigabitEthernet0/0/1\n",
    ):
        with pytest.raises(ConfigError):
            project(native)


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "ios", "site-identifier": "0000.0000.0001"},
        {"profile": "iosxe", "site-bridge-domain": True},
        {
            "profile": "iosxe",
            "overlay-interface": [
                {
                    "id": 1,
                    "control-group": "239.1.1.1",
                    "data-group": ["232.1.1.0/28"],
                    "join-interface": "GigabitEthernet0/0/0",
                    "enabled": 1,
                }
            ],
        },
        {
            "profile": "iosxe",
            "overlay-interface": [
                {
                    "id": 1,
                    "control-group": "239.1.1.1",
                    "data-group": ["232.1.1.0/28"] * 9,
                    "join-interface": "GigabitEthernet0/0/0",
                    "enabled": False,
                }
            ],
        },
        {
            "profile": "iosxe",
            "overlay-interface": [
                {
                    "id": 1,
                    "control-group": "239.1.1.1",
                    "data-group": ["232.1.1.0/28"],
                    "join-interface": "GigabitEthernet0/0/0",
                    "enabled": False,
                    "isis-timers": {"hello-multiplier": 0},
                }
            ],
        },
    ],
)
def test_typed_data_rejects_profile_ranges_and_shapes(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_profile_bound_renderers_reject_cross_profile_use():
    data = {"profile": "iosxe", "site-identifier": "0000.0000.0001"}
    with pytest.raises(ConfigError):
        Projection("ios")
    with pytest.raises(ConfigError):
        render_definitions("ios", data)
    with pytest.raises(ConfigError):
        interface_commands("ios", data)
