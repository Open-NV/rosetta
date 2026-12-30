"""Check NX-OS OSPFv3 transport protection independently of VPN support."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.references import check_references

CASES = {
    row["id"]: row["native"]
    for row in json.loads((Path(__file__).parents[2] / "fixtures/research/nxos.json").read_text())
}
FULL = CASES["nxos-ospfv3-esp-backbone"]
GATE = "nxos-ospfv3-esp-key-chains-peer-spi-and-platform-review-required"


@pytest.mark.parametrize("suffix,spi", [("backbone", 444), ("branch", 256), ("uplink", 3001)])
def test_ethernet_ospfv3_esp_dependencies(suffix, spi):
    native = CASES["nxos-ospfv3-esp-" + suffix]
    model = parse("nxos", native)
    system = model[ROOT]["system"]["config"]
    assert system["nxos-feature"] == ["ospfv3", "imp"]
    port = model[ROOT]["interfaces"]["interface"][0]["config"]
    esp = port["ospfv3"]["ipsec-esp"]
    assert esp["spi"] == spi
    assert esp["encryption-chain"] != esp["authentication-chain"]
    assert not check_references(model)
    assert parse("nxos", translate("nxos", model)) == model
    check = check_device("nxos", native, readback=translate("nxos", model))
    assert check.comparison == "equivalent-model"
    assert GATE in check.candidate.issues
    assert not check.passed_offline_checks


@pytest.mark.parametrize(
    "line,code",
    [
        ("feature imp\n", "nxos-esp-imp-feature"),
        ("feature ospfv3\n", "nxos-esp-ospfv3-feature"),
        (" ipv6 router ospfv3 1 area 0.0.0.0\n", "nxos-esp-ospfv3-attachment"),
        ("router ospfv3 1\n router-id 192.0.2.1\n", "interface-ospfv3-process"),
    ],
)
def test_missing_prerequisite_isolated(line, code):
    model = parse("nxos", FULL.replace(line, ""))
    assert [r.code for r in check_references(model)] == [code]


def test_earlier_standalone_example_requires_more_context():
    check = check_device("nxos", CASES["nxos-ospfv3-ipsec-keychain-reference"])
    assert {r.code for r in check.candidate.unresolved} == {
        "nxos-esp-imp-feature",
        "nxos-esp-ospfv3-feature",
        "nxos-esp-ospfv3-attachment",
    }
    assert GATE in check.candidate.issues


@pytest.mark.parametrize(
    "before,after",
    [
        ("LAB-ENC-1", "LAB-ENC-2"),
        ("LAB-AUTH-1", "LAB-AUTH-2"),
        ("spi 444", "spi 445"),
        ("feature imp\n", ""),
        ("area 0.0.0.0", "area 0.0.0.1"),
    ],
)
def test_readback_changes_are_material(before, after):
    assert (
        check_device("nxos", FULL, readback=FULL.replace(before, after)).comparison == "different"
    )


@pytest.mark.parametrize(
    "profile", ["ios", "iosxe", "iosxr", "iosxe_sdwan", "eos", "sonic", "vyos"]
)
def test_activation_is_nxos_only(profile):
    with pytest.raises(ConfigError):
        translate(profile, parse("nxos", "feature imp\n"))


@pytest.mark.parametrize("bad", ["switchport", "switchport mode access", "switchport mode trunk"])
def test_switched_ports_do_not_carry_ospfv3_esp(bad):
    with pytest.raises(ConfigError):
        parse("nxos", FULL.replace("no switchport", bad))
