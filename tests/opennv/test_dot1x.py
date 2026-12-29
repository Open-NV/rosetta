"""Strict tests for Ethernet 802.1X and MAB projections."""

import copy

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.dot1x import consume, global_command, global_lines, lines, validate
from opennv_rosetta.native import inspect


def parse(profile, native):
    system = {}
    interfaces = {}
    for statement in inspect(profile, native).statements:
        if not statement.parents:
            if global_command(profile, statement.command, system):
                continue
        if len(statement.parents) == 1 and statement.parents[0].startswith("interface "):
            name = statement.parents[0][10:]
            row = interfaces.setdefault(name, {"name": name, "config": {}})
            consume(profile, name, statement.command, row["config"])
    validate(system, list(interfaces.values()))
    return system, list(interfaces.values())


CASES = {
    "ios": (
        "dot1x system-auth-control\n"
        "interface GigabitEthernet1/0/10\n"
        " authentication port-control auto\n"
        " dot1x pae authenticator\n",
        "dot1x system-auth-control\n"
        "interface GigabitEthernet1/0/11\n authentication port-control auto\n mab\n",
    ),
    "iosxe": (
        "dot1x system-auth-control\n"
        "interface GigabitEthernet1/0/10\n"
        " switchport mode access\n"
        " authentication port-control auto\n"
        " dot1x pae authenticator\n",
        "dot1x system-auth-control\n"
        "interface GigabitEthernet1/0/12\n"
        " authentication port-control auto\n"
        " mab\n"
        " dot1x pae authenticator\n"
        " authentication order mab dot1x\n",
    ),
    "nxos": (
        "feature dot1x\n"
        "dot1x system-auth-control\n"
        "interface Ethernet1/10\n"
        " dot1x port-control auto\n"
        " dot1x pae authenticator\n"
        " dot1x host-mode multi-auth\n",
        "feature dot1x\n"
        "dot1x system-auth-control\n"
        "interface Ethernet1/11\n"
        " dot1x port-control auto\n"
        " dot1x mac-auth-bypass\n"
        " dot1x authentication order mab\n",
    ),
    "eos": (
        "dot1x system-auth-control\n"
        "interface Ethernet1/1\n"
        " dot1x port-control auto\n"
        " dot1x pae authenticator\n",
        "dot1x system-auth-control\n"
        "interface Ethernet1/2\n"
        " dot1x port-control auto\n"
        " dot1x pae authenticator\n"
        " dot1x mac based authentication\n",
    ),
}


@pytest.mark.parametrize("profile", CASES)
@pytest.mark.parametrize("index", (0, 1))
def test_mapped_native_forms_parse_and_render_in_their_native_profile(profile, index):
    system, interfaces = parse(profile, CASES[profile][index])
    assert system["dot1x"]["profile"] == profile
    assert global_lines(profile, system) == (
        ("feature dot1x\n" if profile == "nxos" else "") + "dot1x system-auth-control\n"
    )
    assert len(interfaces) == 1
    row = interfaces[0]
    rendered = lines(profile, row["name"], row["config"])
    assert rendered.endswith("\n")
    assert "interface " not in rendered
    assert validate(system, interfaces)


def test_duplicate_global_and_interface_settings_fail_closed():
    system = {}
    assert global_command("ios", "dot1x system-auth-control", system)
    with pytest.raises(ConfigError):
        global_command("ios", "dot1x system-auth-control", system)
    config = {}
    assert consume("ios", "GigabitEthernet1/0/10", "authentication port-control auto", config)
    with pytest.raises(ConfigError):
        consume("ios", "GigabitEthernet1/0/10", "authentication port-control auto", config)


@pytest.mark.parametrize(
    ("profile", "line"),
    [
        ("ios", "authentication port-control force-authorized"),
        ("iosxe", "authentication order dot1x dot1x"),
        ("iosxe", "authentication order mab webauth"),
        ("nxos", "dot1x authentication order eap"),
        ("nxos", "dot1x host-mode multi-domain extra"),
        ("eos", "dot1x mac based authentication always extra"),
        ("eos", "dot1x host-mode multi-auth"),
    ],
)
def test_unsupported_or_conflicting_interface_forms_are_rejected(profile, line):
    with pytest.raises(ConfigError):
        consume(
            profile,
            {
                "ios": "GigabitEthernet1/0/1",
                "iosxe": "GigabitEthernet1/0/1",
                "nxos": "Ethernet1/1",
                "eos": "Ethernet1/1",
            }[profile],
            line,
            {},
        )


def test_global_and_interface_profiles_must_match_and_nxos_feature_is_required():
    system, interfaces = parse("ios", CASES["ios"][0])
    bad = copy.deepcopy(interfaces)
    bad[0]["config"]["dot1x"]["profile"] = "iosxe"
    with pytest.raises(ConfigError):
        validate(system, bad)
    nxos_system, nxos_interfaces = parse("nxos", CASES["nxos"][0])
    del nxos_system["dot1x"]["feature-enabled"]
    with pytest.raises(ConfigError):
        validate(nxos_system, nxos_interfaces)


def test_interface_activation_requires_global_auth_and_port_control():
    config = {"dot1x": {"profile": "ios", "pae": "authenticator"}}
    with pytest.raises(ConfigError):
        validate({}, [{"name": "GigabitEthernet1/0/1", "config": config}])
    system = {"dot1x": {"profile": "ios", "system-auth-control": True}}
    with pytest.raises(ConfigError):
        validate(system, [{"name": "GigabitEthernet1/0/1", "config": config}])


def test_bad_types_wrong_scope_and_non_ethernet_ports_are_rejected():
    with pytest.raises(ConfigError):
        global_command("iosxr", "dot1x system-auth-control", {})
    with pytest.raises(ConfigError):
        consume("iosxe", "Loopback0", "mab", {})
    with pytest.raises(ConfigError):
        lines(
            "iosxe",
            "Loopback0",
            {"dot1x": {"profile": "iosxe", "port-control": "auto", "mab": True}},
        )
    with pytest.raises(ConfigError):
        validate({"dot1x": {"profile": "ios", "system-auth-control": 1}}, [])


def test_renderer_keeps_authentication_method_order():
    _, interfaces = parse("iosxe", CASES["iosxe"][1])
    rendered = lines("iosxe", interfaces[0]["name"], interfaces[0]["config"])
    assert rendered.index("mab\n") < rendered.index("authentication order mab dot1x\n")


def test_managed_sdwan_allows_qualified_global_enable_only():
    system = {}
    assert global_command("iosxe_sdwan", "dot1x system-auth-control", system)
    assert system == {"dot1x": {"profile": "iosxe_sdwan", "system-auth-control": True}}
    assert global_lines("iosxe_sdwan", system) == "dot1x system-auth-control\n"
    assert validate(system, [])
    with pytest.raises(ConfigError):
        consume("iosxe_sdwan", "GigabitEthernet1/0/1", "dot1x pae authenticator", {})


def test_mab_order_requires_explicit_mab_enablement():
    system = {"dot1x": {"profile": "iosxe", "system-auth-control": True}}
    config = {
        "dot1x": {
            "profile": "iosxe",
            "port-control": "auto",
            "pae": "authenticator",
            "method-order": ["dot1x", "mab"],
        }
    }
    with pytest.raises(ConfigError):
        validate(system, [{"name": "GigabitEthernet1/0/1", "config": config}])


@pytest.mark.parametrize("policy", ["must-secure", "should-secure", "must-not-secure"])
def test_linksec_is_owned_by_the_macsec_parser(policy):
    from opennv_rosetta import parse, translate

    text = "interface GigabitEthernet1/0/9\n authentication linksec policy " + policy
    assert text in translate("ios", parse("ios", text))
