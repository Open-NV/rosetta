from __future__ import annotations

import pytest

from opennv_rosetta.cisco_app_hosting import Projection, render, validate
from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect


def project(platform: str, text: str):
    projection = Projection(platform)
    residual = [s for s in inspect(platform, text).statements if not projection.consume(s)]
    return projection.data(), residual


def test_iosxe_management_vnic_declaration_and_dotted_mask_round_trip():
    text = (
        "app-hosting appid LAB-APP\n"
        " app-vnic management guest-interface 0\n"
        "  guest-ipaddress 192.0.2.10 netmask 255.255.255.0\n"
    )
    data, residual = project("iosxe", text)
    assert residual == []
    assert data == {
        "profile": "iosxe",
        "application": [
            {
                "id": "LAB-APP",
                "management-vnic": {
                    "guest-interface": 0,
                    "ip-address": "192.0.2.10",
                    "netmask": "255.255.255.0",
                },
            }
        ],
    }
    assert project("iosxe", render("iosxe", data))[0] == data


def test_nxos_existing_id_only_declaration_and_feature_round_trip():
    data, residual = project("nxos", "feature app-hosting\napp-hosting appid synthetic-observer\n")
    assert residual == []
    assert data["application"] == [{"id": "synthetic-observer"}]
    assert project("nxos", render("nxos", data))[0] == data


def test_nxos_bridge_vnic_with_guest_and_gateway_round_trip():
    text = (
        "feature app-hosting\n"
        "app-hosting bridge 1\n"
        " ip address 192.0.2.1/24\n"
        " vrf member LAB-VRF\n"
        "app-hosting appid observer\n"
        " app-vnic bridge 1 guest-interface 0\n"
        "  guest-ipaddress 192.0.2.2/24\n"
        " app-default-gateway 192.0.2.1 guest-interface 0\n"
    )
    data, residual = project("nxos", text)
    assert residual == []
    assert data["host-bridge"] == [{"id": 1, "address": "192.0.2.1/24", "vrf": "LAB-VRF"}]
    assert data["application"][0]["vnic"] == {
        "type": "bridge",
        "bridge": 1,
        "guest-interface": 0,
        "guest-ip-address": "192.0.2.2/24",
        "default-gateway": "192.0.2.1",
    }
    assert project("nxos", render("nxos", data))[0] == data


def test_nxos_management_vnic_round_trip():
    data, residual = project(
        "nxos",
        "feature app-hosting\napp-hosting appid observer\n app-vnic management guest-interface 0\n",
    )
    assert residual == []
    assert data["application"][0]["vnic"] == {"type": "management", "guest-interface": 0}
    assert project("nxos", render("nxos", data))[0] == data


def test_nxos_gateway_bridge_keyword_is_preserved_only_when_explicit():
    text = (
        "feature app-hosting\napp-hosting bridge 1\n ip address 192.0.2.1/30\n"
        "app-hosting appid observer\n app-vnic gateway bridge 1 guest-interface 0\n"
        "  guest-ipaddress 192.0.2.2/30\n app-default-gateway 192.0.2.1 guest-interface 0\n"
    )
    data, residual = project("nxos", text)
    assert residual == []
    assert data["application"][0]["vnic"]["gateway-keyword"] is True
    assert "app-vnic gateway bridge 1 guest-interface 0" in render("nxos", data)
    assert project("nxos", render("nxos", data))[0] == data


def test_nxos_bridge_form_does_not_infer_gateway_keyword():
    data, _ = project(
        "nxos",
        "feature app-hosting\napp-hosting bridge 1\n ip address 192.0.2.1/30\n"
        "app-hosting appid observer\n app-vnic bridge 1 guest-interface 0\n"
        "  guest-ipaddress 192.0.2.2/30\n app-default-gateway 192.0.2.1 guest-interface 0\n",
    )
    assert "gateway-keyword" not in data["application"][0]["vnic"]


def test_xr_optional_memory_limit_is_omitted_when_absent():
    data, _ = project("iosxr", "appmgr\n peer active 192.0.2.1/30\n peer standby 192.0.2.2/30\n")
    assert "memory-limit-percent" not in data


@pytest.mark.parametrize(
    "platform,text",
    [
        ("iosxe", "app-hosting appid LAB\n"),
        ("iosxr", "appmgr\n"),
        (
            "iosxe",
            "app-hosting appid A\n app-vnic management guest-interface 0\n  guest-ipaddress 192.0.2.4 netmask 255.255.255.252\napp-hosting appid B\n app-vnic management guest-interface 0\n  guest-ipaddress 192.0.2.4 netmask 255.255.255.252\n",
        ),
        (
            "nxos",
            "feature app-hosting\napp-hosting bridge 1\n ip address 192.0.2.1/30\napp-hosting appid A\n app-vnic bridge 1 guest-interface 0\n  guest-ipaddress 192.0.2.2/30\n app-default-gateway 192.0.2.1 guest-interface 0\napp-hosting appid B\n app-vnic bridge 1 guest-interface 0\n  guest-ipaddress 192.0.2.2/30\n app-default-gateway 192.0.2.1 guest-interface 0\n",
        ),
    ],
)
def test_empty_headers_and_address_conflicts_fail_closed(platform, text):
    projection = Projection(platform)
    with pytest.raises(ConfigError):
        for statement in inspect(platform, text).statements:
            projection.consume(statement)
        projection.data()


def test_iosxr_active_standby_peers_and_memory_limit_round_trip():
    text = (
        "appmgr\n"
        " peer active 192.0.2.1/30\n"
        " peer standby 192.0.2.2/30\n"
        "appmgr resources containers limit memory 10\n"
    )
    data, residual = project("iosxr", text)
    assert residual == []
    assert data == {
        "profile": "iosxr",
        "peer": {"active": "192.0.2.1/30", "standby": "192.0.2.2/30"},
        "memory-limit-percent": 10,
    }
    assert project("iosxr", render("iosxr", data))[0] == data


def test_iosxr_dotted_mask_peer_alternative():
    text = (
        "appmgr\n peer active 192.0.2.1 255.255.255.252\n peer standby 192.0.2.2 255.255.255.252\n"
    )
    data, residual = project("iosxr", text)
    assert residual == []
    assert data["peer"] == {"active": "192.0.2.1/30", "standby": "192.0.2.2/30"}


@pytest.mark.parametrize(
    "platform,text",
    [
        ("iosxe", "app-hosting appid LAB\n app-vnic data guest-interface 0\n"),
        ("iosxe", "app-hosting appid LAB\n app-vnic management guest-interface 1\n"),
        (
            "iosxe",
            "app-hosting appid LAB\n app-vnic management guest-interface 0\n  guest-ipaddress 192.0.2.2 netmask 255.0.255.0\n",
        ),
        ("nxos", "app-hosting appid observer\n"),
        (
            "nxos",
            "feature app-hosting\napp-hosting bridge 1\n ip address 192.0.2.0/24\napp-hosting appid observer\n",
        ),
        (
            "nxos",
            "feature app-hosting\napp-hosting bridge 1\n ip address 192.0.2.0/31\napp-hosting appid observer\n",
        ),
        (
            "nxos",
            "feature app-hosting\napp-hosting appid observer\n app-vnic bridge 2 guest-interface 0\n",
        ),
        (
            "nxos",
            "feature app-hosting\napp-hosting bridge 1\n vrf member management\napp-hosting appid observer\n",
        ),
        ("iosxr", "appmgr\n peer active 192.0.2.1/30\n"),
        ("iosxr", "appmgr\n peer active 192.0.2.1/30\n peer standby 192.0.2.1/30\n"),
        ("iosxr", "appmgr resources containers limit memory 26\n"),
        ("iosxr", "appmgr\n start\n"),
    ],
)
def test_invalid_or_unsupported_declarations_fail_closed(platform, text):
    projection = Projection(platform)
    with pytest.raises(ConfigError):
        for statement in inspect(platform, text).statements:
            projection.consume(statement)
        projection.data()


def test_validate_rejects_duplicate_ids_and_profile_mismatch():
    duplicate = {
        "profile": "nxos",
        "feature-app-hosting": True,
        "host-bridge": [],
        "application": [{"id": "observer"}] * 2,
    }
    with pytest.raises(ConfigError):
        validate(duplicate)
    with pytest.raises(ConfigError):
        render("iosxe", duplicate)


@pytest.mark.parametrize(
    "data",
    [
        {
            "profile": "nxos",
            "feature-app-hosting": True,
            "host-bridge": [],
            "application": [{"id": "observer", "vnic": None}],
        },
        {
            "profile": "iosxe",
            "application": [{"id": "LAB", "management-vnic": None}],
        },
        {
            "profile": "nxos",
            "feature-app-hosting": True,
            "host-bridge": [],
            "application": [
                {"id": "observer", "vnic": {"type": "management", "guest-interface": False}}
            ],
        },
        {
            "profile": "iosxe",
            "application": [{"id": "LAB", "management-vnic": {"guest-interface": False}}],
        },
        {
            "profile": "nxos",
            "feature-app-hosting": True,
            "host-bridge": [],
            "application": [
                {
                    "id": "observer",
                    "vnic": {
                        "type": "bridge",
                        "bridge": 1,
                        "gateway-keyword": None,
                        "guest-interface": 0,
                        "guest-ip-address": "192.0.2.2/30",
                        "default-gateway": "192.0.2.1",
                    },
                }
            ],
        },
    ],
)
def test_validate_rejects_null_optional_fields_and_boolean_interfaces(data):
    with pytest.raises(ConfigError):
        validate(data)
