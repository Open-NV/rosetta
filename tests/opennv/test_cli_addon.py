"""Manager add-on bodies have explicit mode boundaries and no transaction wrapper."""

from pathlib import Path

import pytest

from opennv_rosetta import (
    ROOT,
    ConfigError,
    parse,
    parse_cli_addon,
    render_cli_addon,
    translate,
)
from opennv_rosetta.render import normalized

EDGE = "iosxe_sdwan"
DEVICE = Path(__file__).resolve().parents[2] / "fixtures/devices/iosxe_sdwan.cfg"


def test_combined_profile_keeps_every_mode_in_its_parent():
    source = parse(EDGE, DEVICE.read_text())
    result = render_cli_addon(source)
    assert "!" not in result
    assert "  exit\n exit\n omp\n" in result
    assert "   advertise connected\n  exit\n exit\nexit\nip route " in result
    assert "vrf definition 10\n address-family ipv4\n exit-address-family\nexit\n" in result
    assert result.endswith("  redistribute omp route-map LAB-EXPORT\n exit-address-family\nexit\n")
    assert normalized(parse_cli_addon(result)) == normalized(source)
    flat = "\n".join(line.strip() for line in result.splitlines())
    assert render_cli_addon(parse_cli_addon(flat)) == result
    assert "!" in translate(EDGE, source)


@pytest.mark.parametrize("minutes", [5, 15, 60])
def test_confirm_timeout_minutes_does_not_perform_an_upgrade(minutes):
    native = f"system\n upgrade-confirm {minutes}\nexit\n"
    model = parse_cli_addon(native)
    assert model[ROOT]["sd-wan"]["config"] == {"upgrade-confirm": minutes}
    assert render_cli_addon(model) == native
    with pytest.raises(ConfigError):
        translate("iosxe", model)


@pytest.mark.parametrize("minutes", ["0", "4", "05", "61", "-5", "5.0", "5 minutes"])
def test_refuse_invalid_timeout(minutes):
    with pytest.raises(ConfigError):
        parse_cli_addon(f"system\n upgrade-confirm {minutes}\nexit")


@pytest.mark.parametrize("vpn", ["0", "01", "512", "65531", "65535", "65536", "BLUE", "Mgmt-intf"])
def test_no_declarations_of_reserved_or_uncertain_service_ids(vpn):
    native = f"vrf definition {vpn}\n address-family ipv4\n exit-address-family\nexit\n"
    with pytest.raises(ConfigError):
        parse_cli_addon(native)
    with pytest.raises(ConfigError):
        render_cli_addon(parse(EDGE, native))


@pytest.mark.parametrize("vpn", ["1", "511", "513", "65530", "Mgmt-intf"])
def test_management_binding_is_distinct_from_service_vpn_creation(vpn):
    native = f"interface GigabitEthernet3\n vrf forwarding {vpn}\nexit\n"
    assert render_cli_addon(parse_cli_addon(native)) == native


@pytest.mark.parametrize(
    "native",
    [
        "",
        "!",
        "exit",
        "end",
        "system\n host-name LAB\n!",
        "system\n host-name LAB",
        "system\n host-name LAB\nexit-address-family",
        "system\n host-name LAB\nexit\nexit",
        "system\n upgrade-confirm 10\n upgrade-confirm 10\nexit",
        "config-transaction\nsystem\n host-name LAB\nexit\ncommit",
        "sdwan\n omp\n  address-family ipv4\n   advertise connected\n  exit\n exit",
        "interface GigabitEthernet1\n vrf forwarding 512\nexit",
        "ip route vrf 0 192.0.2.0 255.255.255.0 198.51.100.2",
        "vrf definition 10\n address-family ipv4\n exit\nexit",
        "router bgp 64512\n address-family ipv4 unicast vrf 10\n exit\nexit",
        "router ospf 9\n router-id 192.0.2.1\nexit",
        "system\n host-name LAB\nend\nexit",
        "system\n REDACTME\nexit",
    ],
)
def test_refuse_missing_ambiguous_or_out_of_profile_boundaries(native):
    with pytest.raises(ConfigError) as exc:
        parse_cli_addon(native)
    assert "REDACTME" not in str(exc.value)


def test_unknown_mode_cannot_be_emitted_as_global_cli():
    with pytest.raises(ConfigError):
        render_cli_addon(parse(EDGE, "router ospf 9\n router-id 192.0.2.1\n"))
