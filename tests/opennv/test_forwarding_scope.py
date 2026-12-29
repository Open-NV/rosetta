"""Keep global forwarding switches distinct from routed interface settings."""

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate


@pytest.mark.parametrize("platform", ["nxos", "iosxr"])
@pytest.mark.parametrize("command", ["ip routing", "ipv6 unicast-routing"])
def test_nxos_and_iosxr_global_routing_commands_remain_unresolved(platform, command):
    with pytest.raises(ConfigError):
        parse(platform, command + "\n")


@pytest.mark.parametrize("field", ["ipv4-routing", "ipv6-unicast-routing"])
@pytest.mark.parametrize("platform", ["nxos", "iosxr"])
def test_ios_global_routing_intent_cannot_be_translated_to_nxos_or_xr(platform, field):
    candidate = {
        ROOT: {"system": {"config": {field: True}}},
    }
    with pytest.raises(ConfigError):
        translate(platform, candidate)


def test_managed_sdwan_ipv4_global_routing_remains_unresolved():
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", "ip routing\n")

    intent = {ROOT: {"system": {"config": {"ipv4-routing": True}}}}
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", intent)


@pytest.mark.parametrize(
    ("platform", "native", "interface", "addresses"),
    [
        (
            "nxos",
            "interface Ethernet1/1\n no switchport\n ip address 192.0.2.1/24\n"
            " ipv6 address 2001:db8:1::1/64\n!\n",
            "Ethernet1/1",
            {"192.0.2.1/24", "2001:db8:1::1/64"},
        ),
        (
            "iosxr",
            "interface HundredGigE0/0/1/1\n ipv4 address 192.0.2.1 255.255.255.0\n"
            " ipv6 address 2001:db8:1::1/64\n!\n",
            "HundredGigE0/0/1/1",
            {"192.0.2.1/24", "2001:db8:1::1/64"},
        ),
    ],
)
def test_routed_ethernet_addresses_are_interface_scope(platform, native, interface, addresses):
    candidate = parse(platform, native)
    row = next(
        row for row in candidate[ROOT]["interfaces"]["interface"] if row["name"] == interface
    )
    assert set(row["config"]["address"]) == addresses
    assert "ipv4-routing" not in candidate[ROOT].get("system", {}).get("config", {})
    assert "ipv6-unicast-routing" not in candidate[ROOT].get("system", {}).get("config", {})

    rendered = translate(platform, candidate)
    assert parse(platform, rendered) == candidate


@pytest.mark.parametrize(
    ("source", "native", "target", "interface"),
    [
        (
            "nxos",
            "interface Ethernet1/1\n no switchport\n ip address 192.0.2.1/24\n"
            " ipv6 address 2001:db8:1::1/64\n!\n",
            "iosxe",
            "GigabitEthernet1",
        ),
        (
            "iosxr",
            "interface HundredGigE0/0/1/1\n ipv4 address 192.0.2.1 255.255.255.0\n"
            " ipv6 address 2001:db8:1::1/64\n!\n",
            "nxos",
            "Ethernet1/1",
        ),
    ],
)
def test_interface_address_translation_preserves_address_scope(source, native, target, interface):
    # The operator supplies the physical port mapping. The model only
    # translates the addressing and retains the supplied interface identity.
    plan = parse(source, native)
    port = plan[ROOT]["interfaces"]["interface"][0]
    port["config"]["name"] = port["name"] = interface
    translated = translate(target, plan)
    result = parse(target, translated)
    row = next(row for row in result[ROOT]["interfaces"]["interface"] if row["name"] == interface)
    assert set(row["config"]["address"]) == {"192.0.2.1/24", "2001:db8:1::1/64"}
    assert "system" not in result[ROOT]
