import pytest

from opennv_rosetta.model import ROOT, ConfigError
from opennv_rosetta.openconfig import from_openconfig, to_openconfig


def native(**system):
    return {ROOT: {"system": {"config": system}}}


def test_lldp_global_enable_and_timer_round_trip():
    model = native(**{"lldp-enabled": True, "lldp-timer": 30})
    data = to_openconfig(model)
    assert data["openconfig-lldp:lldp"]["config"] == {"enabled": True, "hello-timer": "30"}
    assert from_openconfig(data) == model


def test_lldp_interface_switch_maps_to_paired_native_directions():
    model = {
        ROOT: {
            "interfaces": {
                "interface": [
                    {
                        "name": "Ethernet1",
                        "config": {
                            "name": "Ethernet1",
                            "lldp-transmit": False,
                            "lldp-receive": False,
                        },
                    }
                ]
            }
        }
    }
    data = to_openconfig(model)
    assert data["openconfig-lldp:lldp"]["interfaces"]["interface"] == [
        {"name": "Ethernet1", "config": {"name": "Ethernet1", "enabled": False}}
    ]
    assert from_openconfig(data) == model


def test_asymmetric_native_interface_control_fails_closed():
    model = {
        ROOT: {
            "interfaces": {
                "interface": [
                    {
                        "name": "Ethernet1",
                        "config": {
                            "name": "Ethernet1",
                            "lldp-transmit": True,
                            "lldp-receive": False,
                        },
                    }
                ]
            }
        }
    }
    with pytest.raises(ConfigError):
        to_openconfig(model)


@pytest.mark.parametrize("timer", [30, "030", "-1", "18446744073709551616"])
def test_import_requires_canonical_uint64_timer_string(timer):
    data = {"openconfig-lldp:lldp": {"config": {"hello-timer": timer}}}
    with pytest.raises(ConfigError):
        from_openconfig(data)


def test_nxos_global_enable_uses_feature_and_disable_leaf():
    enabled = to_openconfig(native(**{"nxos-feature": ["lldp"]}), platform="nxos")
    assert enabled["openconfig-lldp:lldp"]["config"]["enabled"] is True
    disabled = to_openconfig(native(**{"lldp-enabled": False}), platform="nxos")
    assert disabled["openconfig-lldp:lldp"]["config"]["enabled"] is False


def test_vyos_global_enable_and_sonic_port_adaptation():
    vyos = native(**{"vyos-lldp-service": True})
    data = to_openconfig(vyos, platform="vyos")
    assert from_openconfig(data, platform="vyos") == vyos
    sonic = {
        ROOT: {
            "interfaces": {"interface": [{"name": "Ethernet0", "config": {"name": "Ethernet0"}}]},
            "system": {"config": {"lldp-port": [{"name": "Ethernet0", "enabled": False}]}},
        }
    }
    data = to_openconfig(sonic, platform="sonic")
    assert data["openconfig-lldp:lldp"]["interfaces"]["interface"][0]["config"]["enabled"] is False
    assert from_openconfig(data, platform="sonic") == sonic


@pytest.mark.parametrize(
    "p", ["ios", "iosxe", "iosxe_sdwan", "iosxr", "nxos", "eos", "vyos", "sonic"]
)
def test_explicit_enable_has_one_shared_meaning_on_every_platform(p):
    from opennv_rosetta import parse, translate

    oc = {"openconfig-lldp:lldp": {"config": {"enabled": True}}}
    candidate = from_openconfig(oc, platform=p)
    output = translate(p, candidate)
    assert to_openconfig(parse(p, output), platform=p) == oc


def test_move_a_silent_port_and_timer_to_a_different_os_and_port():
    from opennv_rosetta import parse, translate

    source = "lldp run\nlldp timer 15\ninterface GigabitEthernet0/0/1\n no lldp transmit\n no lldp receive\n!\n"
    oc = to_openconfig(parse("iosxe", source), platform="iosxe")
    mapped = from_openconfig(
        oc, platform="nxos", interface_map={"GigabitEthernet0/0/1": "Ethernet1/1"}
    )
    assert (
        translate("nxos", mapped)
        == "feature lldp\nlldp timer 15\ninterface Ethernet1/1\n no lldp transmit\n no lldp receive\n!\n"
    )
    sonar = from_openconfig(
        oc, platform="sonic", interface_map={"GigabitEthernet0/0/1": "Ethernet0"}
    )
    assert sonar[ROOT]["system"]["config"]["lldp-port"] == [{"name": "Ethernet0", "enabled": False}]
    assert (
        to_openconfig(sonar, platform="sonic")["openconfig-lldp:lldp"]["config"]["hello-timer"]
        == "15"
    )
    xr = from_openconfig(
        oc, platform="iosxr", interface_map={"GigabitEthernet0/0/1": "TenGigE0/0/0/0"}
    )
    assert " lldp\n  transmit disable\n  receive disable" in translate("iosxr", xr)


def test_only_explicit_suppressions_map_to_the_openconfig_suppression_list():
    from opennv_rosetta import parse, translate

    source = "no lldp tlv transmit port-description\nno lldp tlv transmit management-address\n"
    oc = to_openconfig(parse("eos", source), platform="eos")
    settings = oc["openconfig-lldp:lldp"]["config"]
    assert settings["suppress-tlv-advertisement"] == [
        "openconfig-lldp-types:PORT_DESCRIPTION",
        "openconfig-lldp-types:MANAGEMENT_ADDRESS",
    ]
    assert translate("eos", from_openconfig(oc, platform="eos")) == source
    with pytest.raises(ConfigError):
        from_openconfig(oc, platform="iosxe")


def test_sonic_management_address_suppression_round_trips_and_rejects_false():
    model = native(**{"lldp-suppress-mgmt-address-tlv": True})
    oc = to_openconfig(model, platform="sonic")
    assert oc["openconfig-lldp:lldp"]["config"]["suppress-tlv-advertisement"] == [
        "openconfig-lldp-types:MANAGEMENT_ADDRESS"
    ]
    assert from_openconfig(oc, platform="sonic") == model
    with pytest.raises(ConfigError):
        to_openconfig(native(**{"lldp-suppress-mgmt-address-tlv": False}), platform="sonic")


def test_sonic_suppressions_are_order_independent_and_capabilities_are_sonic_only():
    suppress = [
        "openconfig-lldp-types:SYSTEM_CAPABILITIES",
        "openconfig-lldp-types:MANAGEMENT_ADDRESS",
    ]
    oc = {"openconfig-lldp:lldp": {"config": {"suppress-tlv-advertisement": suppress}}}
    model = from_openconfig(oc, platform="sonic")
    assert model[ROOT]["system"]["config"] == {
        "lldp-suppress-mgmt-address-tlv": True,
        "lldp-suppress-system-capabilities-tlv": True,
    }
    assert to_openconfig(model, platform="sonic")["openconfig-lldp:lldp"]["config"][
        "suppress-tlv-advertisement"
    ] == sorted(suppress)
    with pytest.raises(ConfigError):
        from_openconfig(oc, platform="eos")


def test_sonic_unmapped_lldp_text_and_eos_sonic_flags_fail_closed():
    for field in ("lldp-system-name", "lldp-system-description"):
        with pytest.raises(ConfigError):
            to_openconfig(native(**{field: "switch"}), platform="sonic")
    with pytest.raises(ConfigError):
        to_openconfig(native(**{"lldp-suppress-system-capabilities-tlv": True}), platform="eos")


def test_eos_management_address_suppression_round_trips():
    from opennv_rosetta import parse

    oc = to_openconfig(parse("eos", "no lldp tlv transmit management-address\n"), platform="eos")
    assert from_openconfig(oc, platform="eos") == parse(
        "eos", "no lldp tlv transmit management-address\n"
    )


@pytest.mark.parametrize(
    "p, raw",
    [
        ("eos", "lldp hold-time 37"),
        ("ios", "lldp reinit 3"),
        ("eos", "lldp tlv transmit port-description"),
        ("eos", "no lldp tlv transmit power-via-mdi"),
        ("iosxr", "interface TenGigE0/0/0/0\n lldp\n  receive disable"),
        ("nxos", "interface Ethernet1/1\n no lldp transmit"),
        ("sonic", '{"LLDP_PORT":{"Ethernet0":{"enabled":"true"}}}'),
    ],
)
def test_unrepresentable_controls_do_not_turn_into_implicit_defaults(p, raw):
    from opennv_rosetta import parse

    with pytest.raises(ConfigError):
        to_openconfig(parse(p, raw + "\n"), platform=p)


@pytest.mark.parametrize(
    "p, values",
    [
        ("iosxe_sdwan", {"hello-timer": "5"}),
        ("nxos", {"hello-timer": "255"}),
        ("sonic", {"hello-timer": "255"}),
        ("vyos", {"enabled": False}),
        ("iosxr", {"enabled": False}),
    ],
)
def test_reject_unavailable_target_controls_during_import(p, values):
    with pytest.raises(ConfigError):
        from_openconfig({"openconfig-lldp:lldp": {"config": values}}, platform=p)
