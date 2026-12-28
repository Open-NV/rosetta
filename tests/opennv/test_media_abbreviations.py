"""Common Cisco interface abbreviations must obey the Ethernet-only boundary."""

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate, validate


def interface_candidate(name: str):
    return {ROOT: {"interfaces": {"interface": [{"name": name, "config": {"name": name}}]}}}


@pytest.mark.parametrize(
    "name",
    [
        "S0/0/0",
        "s0/0/0",
        "Se0/0/0",
        "Ser0/0/0",
        "D10",
        "Di10",
        "AT0/0",
        "Atm0/0",
        "As1/0",
        "Asy1/0",
    ],
)
def test_short_legacy_interface_names_are_rejected(name):
    with pytest.raises(ConfigError, match="non-Ethernet"):
        validate(interface_candidate(name))


@pytest.mark.parametrize("name", ["E1/1", "e1", "Eth1/1", "Ethernet1/1", "GigabitEthernet0/0/1"])
def test_ethernet_names_and_abbreviations_remain_valid(name):
    candidate = validate(interface_candidate(name))
    assert candidate[ROOT]["interfaces"]["interface"][0]["name"] == name


@pytest.mark.parametrize(
    "native",
    [
        "interface S0/0/0\n no shutdown\n",
        "interface Se0/0/0\n description synthetic\n",
        "router rip\n version 2\n network 192.0.2.0\ninterface D10\n ip rip send version 2\n",
    ],
)
def test_cli_and_routing_link_abbreviations_are_rejected(native):
    with pytest.raises(ConfigError, match="non-Ethernet"):
        parse("iosxe", native)


def test_references_with_interface_suffix_are_checked_for_abbreviations():
    candidate = {
        ROOT: {
            "routing": {
                "static-route": [
                    {
                        "prefix": "192.0.2.0/24",
                        "next-hop": "198.51.100.1",
                        "outgoing-interface": "S0/0/0",
                    }
                ]
            }
        }
    }
    with pytest.raises(ConfigError, match="non-Ethernet"):
        validate(candidate)


def test_qos_interface_target_is_checked_even_though_leaf_is_named_target():
    candidate = parse(
        "iosxe",
        "class-map match-any LAB\n match dscp ef\n"
        "policy-map LAB-POLICY\n class LAB\n  set dscp ef\n"
        "interface GigabitEthernet0/0/0\n service-policy input LAB-POLICY\n",
    )
    binding = candidate[ROOT]["qos"]["qos-service-policy-binding"][0]
    binding["target"] = "S0/0/0"
    with pytest.raises(ConfigError, match="non-Ethernet"):
        validate(candidate)


def test_common_ethernet_abbreviation_survives_parse_and_render():
    native = "interface E1/1\n no shutdown\n"
    assert parse("nxos", translate("nxos", parse("nxos", native))) == parse("nxos", native)


@pytest.mark.parametrize(
    "profile,source",
    [
        ("iosxe_sdwan", "sdwan\n interface S0/0/0\n  tunnel-interface\n   color biz-internet\n"),
        ("iosxe_sdwan", "sdwan\n interface GigabitEthernet1\n  tloc-extension D10\n"),
        ("iosxe_sdwan", "sdwan\n interface Loopback10\n  tunnel-interface\n   bind Serial0/0/0\n"),
        ("iosxe", "router eigrp 4\n passive-interface Serial0/0/0\n"),
        ("ios", "ip msdp peer 192.0.2.1 connect-source Seri0/0/0\n"),
    ],
)
def test_non_ethernet_names_cannot_hide_in_indirect_policy_references(profile, source):
    with pytest.raises(ConfigError, match="non-Ethernet"):
        parse(profile, source)
