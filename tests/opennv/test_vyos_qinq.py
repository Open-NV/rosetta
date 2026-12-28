import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate, vyos_qinq

SAMPLES = json.loads(Path("fixtures/research/vyos.json").read_text())
QINQ = next(row["native"] for row in SAMPLES if row["id"] == "vyos-more-qinq-vif-s")


def test_research_vif_s_sample_round_trips():
    tree = parse("vyos", QINQ)
    data = tree[ROOT]["interfaces"]["interface"][0]["config"]["vyos-qinq"]
    assert data["service-vlan"][0]["vlan-id"] == 120
    assert data["service-vlan"][0]["outer"]["description"] == "LAB-QINQ"
    assert data["service-vlan"][0]["customer-vlan"] == [
        {
            "vlan-id": 7,
            "config": {"address": ["198.51.100.1/30"]},
        }
    ]
    assert parse("vyos", translate("vyos", tree)) == tree
    report = check_device("vyos", QINQ)
    assert report.candidate.round_trip
    assert "vyos-qinq-tag-mtu-and-vrf-forwarding-review-required" in report.candidate.issues


def test_full_outer_and_inner_interface_attributes_round_trip():
    native = "\n".join(
        [
            "set interfaces ethernet eth1 vif-s 120 protocol 802.1ad",
            "set interfaces ethernet eth1 vif-s 120 description PROVIDER",
            "set interfaces ethernet eth1 vif-s 120 mtu 9100",
            "set interfaces ethernet eth1 vif-s 120 disable",
            "set interfaces ethernet eth1 vif-s 120 vif-c 7 description CUSTOMER",
            "set interfaces ethernet eth1 vif-s 120 vif-c 7 address 192.0.2.0/31",
            "set interfaces ethernet eth1 vif-s 120 vif-c 7 address 2001:db8:120::/127",
            "set interfaces ethernet eth1 vif-s 120 vif-c 7 mtu 9000",
            "set interfaces ethernet eth1 vif-s 120 vif-c 7 disable",
        ]
    )
    tree = parse("vyos", native)
    assert parse("vyos", translate("vyos", tree)) == tree


@pytest.mark.parametrize("method", ["dhcp", "dhcpv6"])
def test_documented_dynamic_address_forms_round_trip_on_outer_and_customer_vifs(method):
    native = "\n".join(
        [
            f"set interfaces ethernet eth1 vif-s 120 address {method}",
            f"set interfaces ethernet eth1 vif-s 120 vif-c 7 address {method}",
        ]
    )
    tree = parse("vyos", native)
    config = tree[ROOT]["interfaces"]["interface"][0]["config"]["vyos-qinq"]
    service = config["service-vlan"][0]
    assert service["outer"]["address"] == [method]
    assert service["customer-vlan"][0]["config"]["address"] == [method]
    assert parse("vyos", translate("vyos", tree)) == tree


@pytest.mark.parametrize(
    "config",
    [
        None,
        {"profile": "vyos", "service-vlan": [{}]},
        {"profile": "vyos", "service-vlan": [{"vlan-id": 120, "outer": None, "customer-vlan": []}]},
        {
            "profile": "vyos",
            "service-vlan": [{"vlan-id": 120, "outer": {"description": None}, "customer-vlan": []}],
        },
        {"profile": "vyos", "service-vlan": [{"vlan-id": True, "outer": {}, "customer-vlan": []}]},
        {
            "profile": "vyos",
            "service-vlan": [
                {"vlan-id": 120, "outer": {}, "customer-vlan": [{"vlan-id": 7, "config": None}]}
            ],
        },
        {
            "profile": "vyos",
            "service-vlan": [{"vlan-id": 120, "outer": {"address": [None]}, "customer-vlan": []}],
        },
    ],
)
def test_direct_model_input_malformations_raise_config_error(config):
    with pytest.raises(ConfigError):
        vyos_qinq.validate({"vyos-qinq": config})


@pytest.mark.parametrize(
    "device",
    [
        None,
        {"interfaces": None},
        {"interfaces": {"interface": [None]}},
        {"interfaces": {"interface": [{"name": "eth1"}]}},
    ],
)
def test_direct_device_input_malformations_raise_config_error(device):
    with pytest.raises(ConfigError):
        vyos_qinq.validate_device(device)


@pytest.mark.parametrize(
    "action",
    [
        lambda: vyos_qinq.consume({"vyos-qinq": None}, ["vif-s", "120"]),
        lambda: vyos_qinq.render("eth1", {"profile": "vyos", "service-vlan": [{}]}),
    ],
)
def test_direct_consume_and_render_malformations_raise_config_error(action):
    with pytest.raises(ConfigError):
        action()


def test_multiple_service_and_customer_vlans_and_parent_addresses_round_trip():
    native = "\n".join(
        [
            "set interfaces ethernet eth1 address 192.0.2.1/31",
            "set interfaces ethernet eth1 address 2001:db8::1/127",
            "set interfaces ethernet eth1 vif-s 301 description LAB-QINQ",
            "set interfaces ethernet eth1 vif-s 301 vif-c 110 description CUSTOMER-A",
            "set interfaces ethernet eth1 vif-s 301 vif-c 110 address 198.51.100.1/31",
            "set interfaces ethernet eth1 vif-s 301 vif-c 110 address 2001:db8:110::1/127",
            "set interfaces ethernet eth1 vif-s 301 vif-c 111 address 198.51.100.3/31",
            "set interfaces ethernet eth1 vif-s 4094 protocol 802.1ad",
            "set interfaces ethernet eth1 vif-s 4094 vif-c 4094 address 2001:db8:4094::1/127",
        ]
    )
    tree = parse("vyos", native)
    data = tree[ROOT]["interfaces"]["interface"][0]["config"]["vyos-qinq"]
    assert [row["vlan-id"] for row in data["service-vlan"]] == [301, 4094]
    assert [row["vlan-id"] for row in data["service-vlan"][0]["customer-vlan"]] == [110, 111]
    assert len(tree[ROOT]["interfaces"]["interface"][0]["config"]["address"]) == 2
    assert parse("vyos", translate("vyos", tree)) == tree


def test_vrf_fields_are_reference_checked():
    native = "set interfaces ethernet eth1 vif-s 120 vrf BLUE\nset interfaces ethernet eth1 vif-s 120 vif-c 7 vrf GREEN\nset interfaces ethernet eth1 vif-s 120 vif-c 7 address 192.0.2.1/31"
    report = check_device("vyos", native)
    assert not report.passed_offline_checks
    assert report.candidate.unresolved
    assert {item.code for item in report.candidate.unresolved} == {
        "vyos-qinq-outer-vrf",
        "vyos-qinq-customer-vrf",
    }


@pytest.mark.parametrize(
    "native",
    [
        "set interfaces ethernet eth1 vif-s 0 vif-c 7 address 192.0.2.1/24",
        "set interfaces ethernet eth1 vif-s 120 vif-c 4095 address 192.0.2.1/24",
        "set interfaces ethernet eth1 vif-s 120 vif-c 7 address 192.0.2.1",
        "set interfaces ethernet eth1 vif-s 120 vif-c 7 protocol 802.1ad",
        "set interfaces ethernet eth1 vif-s 120 protocol 802.1ad protocol 802.1q",
        "set interfaces ethernet eth1 vif-s 120 vif-c 7 mtu 1",
    ],
)
def test_invalid_qinq_paths_and_values_are_rejected(native):
    with pytest.raises(ConfigError):
        parse("vyos", native)


def test_profile_guard_and_existing_vif_conflicts_are_enforced():
    tree = parse("vyos", QINQ)
    with pytest.raises(ConfigError):
        translate("iosxe", tree)
    conflict = {
        ROOT: {
            "interfaces": {
                "interface": [
                    {
                        "name": "eth1",
                        "config": {
                            "name": "eth1",
                            "vyos-qinq": {
                                "profile": "vyos",
                                "service-vlan": [
                                    {"vlan-id": 120, "outer": {}, "customer-vlan": []}
                                ],
                            },
                        },
                    },
                    {
                        "name": "eth1.120",
                        "config": {"name": "eth1.120", "dot1q": {"outer-id": 120}},
                    },
                ]
            }
        }
    }
    with pytest.raises(ConfigError):
        validate(conflict)


def test_classic_vlan_input_keeps_only_the_subinterface():
    native = "set interfaces ethernet eth1 vif 110 address 192.0.2.1/31\n"
    model = parse("vyos", native)
    rows = model[ROOT]["interfaces"]["interface"]
    assert [row["name"] for row in rows] == ["eth1.110"]
    assert parse("vyos", translate("vyos", model)) == model
