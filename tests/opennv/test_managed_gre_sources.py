"""Keep the service VPN, tunnel endpoint and source interface separate."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.references import check_references

PROFILE = "iosxe_sdwan"
CASES = Path(__file__).parents[2] / "fixtures/research/iosxe_sdwan.json"
NATIVE = next(
    item["native"]
    for item in json.loads(CASES.read_text())
    if item["id"] == "iosxe-sdwan-service-gre-ethernet"
)
SOURCE = "tunnel source GigabitEthernet3"


def test_gre_source_port_drift_even_when_both_ports_are_in_the_same_vpn():
    model = parse(PROFILE, NATIVE)
    result = check_device(PROFILE, NATIVE, readback=translate(PROFILE, model))
    assert result.comparison == "equivalent-model" and not check_references(model)
    assert (
        "sdwan-l3vpn-manager-preview-and-route-exchange-review-required" in result.candidate.issues
    )
    for source in ("GigabitEthernet4", "192.0.2.1"):
        changed = NATIVE.replace(SOURCE, "tunnel source " + source)
        assert not check_references(parse(PROFILE, changed))
        assert check_device(PROFILE, NATIVE, readback=changed).comparison == "different"


def test_subinterface_source_requires_the_specific_unit():
    command = NATIVE.replace(SOURCE, "tunnel source GigabitEthernet 0/2.101")
    model = parse(PROFILE, command)
    assert {issue.code for issue in check_references(model)} == {"gre-source-interface"}
    rendered = translate(PROFILE, model)
    assert "tunnel source GigabitEthernet0/2.101\n" in rendered
    assert parse(PROFILE, rendered) == model


@pytest.mark.parametrize("vpn", ["0", "512", "65531", "010", "BLUE"])
def test_managed_gre_rejects_a_non_service_vpn(vpn):
    native = NATIVE.replace(
        "interface Tunnel100\n vrf forwarding 10", f"interface Tunnel100\n vrf forwarding {vpn}"
    )
    with pytest.raises(ConfigError):
        parse(PROFILE, native)


@pytest.mark.parametrize("source", ["Tunnel100", "Tunnel200", "GigabitEthernet3.1.1", "Loopback1"])
def test_invalid_gre_source_is_rejected_in_native_and_structured_forms(source):
    with pytest.raises(ConfigError):
        parse(PROFILE, NATIVE.replace(SOURCE, "tunnel source " + source))
    model = parse(PROFILE, NATIVE)
    ports = model[ROOT]["interfaces"]["interface"]
    port = next(row["config"] for row in ports if row["name"] == "Tunnel100")
    port["ip-tunnel"]["source-interface"] = source
    with pytest.raises(ConfigError):
        translate(PROFILE, model)
