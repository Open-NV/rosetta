"""Combined VLAN, FDB, binding and relay regression cases."""

from pathlib import Path

import pytest

from opennv_rosetta import ROOT, check_device, parse, translate

CASES = Path(__file__).parents[2] / "fixtures/devices/access"


@pytest.fixture(params=("ios", "iosxe", "nxos", "eos"))
def switch(request):
    return request.param, (CASES / f"{request.param}.cfg").read_text()


def test_access_switch_preserves_client_and_upstream_roles(switch):
    platform, native = switch
    model = parse(platform, native)
    device = model[ROOT]
    ports = device["l2-protection"]["interface"]
    uplink, client = ports
    assert uplink["config"]["dai-trust"]
    assert client["config"]["ip-source-guard"]
    assert device["static-fdb"]["entry"] == [
        {"vlan": 120, "mac-address": "0200.0000.00a1", "interface": uplink["name"]}
    ]
    (relay,) = device["dhcpv6"]["relay"]
    assert relay["interface"] == "Vlan120"
    assert relay["servers"] == ["2001:db8:200::53"]
    output = translate(platform, model)
    assert output.count("interface Vlan120\n") == 1
    assert check_device(platform, native, readback=output).passed_offline_checks
    assert translate(platform, parse(platform, output)) == output


@pytest.mark.parametrize(
    "source,replacement",
    [
        (" ip arp inspection trust\n", ""),
        ("2001:db8:200::53", "2001:db8:201::53"),
        ("0200.0000.00a1", "0200.0000.00a2"),
    ],
)
def test_value_drift_fails_comparison_even_when_valid(switch, source, replacement):
    profile, native = switch
    result = check_device(profile, native, readback=native.replace(source, replacement))
    assert result.candidate.passed and result.readback.passed
    assert result.comparison == "different"
    assert not result.passed_offline_checks


@pytest.mark.parametrize(
    "source,replacement",
    [
        ("switchport access vlan 120", "switchport access vlan 121"),
        ("switchport trunk allowed vlan 120", "switchport trunk allowed vlan 121"),
        ("vlan 120\n!\nip dhcp snooping", "ip dhcp snooping"),
    ],
)
def test_access_dependency_failure_blocks_a_readback_match(switch, source, replacement):
    profile, native = switch
    assert source in native
    result = check_device(profile, native, readback=native.replace(source, replacement))
    assert result.candidate.passed and not result.readback.passed
    assert result.comparison == "unavailable"
    assert not result.passed_offline_checks
