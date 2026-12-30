"""Strict offline checks for the documented AsterNOS v6 DAI/IPSG subset."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

import pytest
from yangson.datamodel import DataModel
from yangson.enumerations import ContentType

from opennv_rosetta import ConfigError
from opennv_rosetta import sonic_asternos_source_guard as source_guard

ROOT = Path(__file__).parents[2]
CASES = json.loads((ROOT / "fixtures/distribution/sonic-asternos-source-guard.json").read_text())
YANG = ROOT / "opennv_rosetta/yang/opennv-sonic-asternos-source-guard.yang"
LIBRARY = ROOT / "opennv_rosetta/yang/asternos-source-guard-library.json"


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_documented_v6_cases_round_trip(case):
    assert case["id"].startswith("sonic-asternos-source-guard-")
    assert case["feature"] == "ARP inspection and IP source guard"
    sources = case["source"] if isinstance(case["source"], list) else [case["source"]]
    assert all(source.startswith("https://docs.asternos.com/enterprise/v6/") for source in sources)
    if "secondary_source" in case:
        assert case["secondary_source"].startswith("https://docs.asternos.com/enterprise/v6/")
    assert case["scope"] and case["release_context"] and case["assumption"] and case["verification"]
    parsed = source_guard.parse(case["native"])
    assert parsed == case["expected"]
    assert source_guard.render(parsed) == case["native"] + "\n"
    assert source_guard.parse(source_guard.render(parsed)) == parsed


def test_fixture_has_sixteen_distinct_manual_examples():
    assert len(CASES) >= 16
    assert len({case["native"] for case in CASES}) == len(CASES)


@pytest.mark.parametrize(
    "native",
    [
        "",
        "vlan 0\n arp anti-attack-check enable",
        "vlan 4095\n arp anti-attack-check enable",
        "vlan 100\narp anti-attack-check enable",
        "vlan 100\n arp anti-attack-check enabled",
        "vlan 100\n arp anti-attack-check trusted-interface Ethernet1",
        "vlan 100\n arp anti-attack-check trust interface ethernet 0",
        "vlan 100\n ipv4-source-check trusted",
        "vlan 100\n ipv6-source-check trusted",
        "interface ethernet 1\n ipv4-source-check trust interface ethernet 2",
        "interface ethernet 1\n ipv6-source-check trust interface ethernet 2",
        "interface ethernet 1\n no ipv4-source-check enable",
        "vlan 100\n no arp anti-attack-check enable",
        "vlan 100\n no arp anti-attack-check trust interface ethernet 2",
        "vlan 100\n no ipv4-source-check enable",
        "vlan 100\n no ipv4-source-check trust interface ethernet 2",
        "vlan 100\n no ipv6-source-check enable",
        "interface ethernet 1\n no arp anti-attack-check enable",
        "interface ethernet 1\n no ipv4-source-check trusted",
        "vlan 100\n arp anti-attack-check enable\n arp anti-attack-check enable",
        "vlan 100\n arp anti-attack-check trust interface ethernet 2\n arp anti-attack-check trust interface ethernet 2",
        "interface ethernet 1\n arp anti-attack-check enabled",
        "show anti-attack-check config",
        "show ipv4-source-check config",
        "vlan 100\n arp anti-attack-check enable\n exit",
        "vlan 100\n arp anti-attack-check enable\nprivate-token",
    ],
)
def test_parser_rejects_undocumented_scope_or_malformed_commands(native):
    with pytest.raises(ConfigError):
        source_guard.parse(native)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda value: value.update(extra="x"),
        lambda value: value[source_guard.ROOT].update(extra="x"),
        lambda value: value[source_guard.ROOT].update(profile="sonic"),
        lambda value: value[source_guard.ROOT]["vlan"].append({"id": 100, "dai": "enabled"}),
        lambda value: value[source_guard.ROOT]["vlan"][0].update(id=4095),
        lambda value: value[source_guard.ROOT]["vlan"][0].update(dai="trusted"),
        lambda value: value[source_guard.ROOT]["vlan"][0].update(
            **{"ipsgv4-trusted-interfaces": ["Ethernet0"]}
        ),
        lambda value: value[source_guard.ROOT]["vlan"][0].update(**{"dai-trusted-interfaces": []}),
        lambda value: value[source_guard.ROOT]["interface"].append(
            {"name": "Ethernet1", "dai": "trusted"}
        ),
        lambda value: value[source_guard.ROOT]["interface"][0].update(name="Ethernet0"),
        lambda value: value[source_guard.ROOT]["interface"][0].update(ipsgv4=True),
        lambda value: value[source_guard.ROOT].update(vlan=[], interface=[]),
    ],
)
def test_render_rejects_mutated_or_unrepresentable_candidate(mutate):
    candidate = deepcopy(CASES[15]["expected"])
    mutate(candidate)
    with pytest.raises(ConfigError):
        source_guard.render(candidate)


def _yang_datamodel() -> DataModel:
    return DataModel.from_file(str(LIBRARY), [str(YANG.parent)])


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_yang_accepts_documented_fixture(case):
    _yang_datamodel().from_raw(case["expected"]).validate(ctype=ContentType.config)


def test_yang_rejects_empty_or_invalid_scope():
    model = _yang_datamodel()
    with pytest.raises(Exception):
        model.from_raw(
            {source_guard.ROOT: {"profile": source_guard.PROFILE, "vlan": [], "interface": []}}
        ).validate(ctype=ContentType.config)
    with pytest.raises(Exception):
        model.from_raw(
            {
                source_guard.ROOT: {
                    "profile": source_guard.PROFILE,
                    "vlan": [{"id": 100, "ipsgv4": "trusted"}],
                    "interface": [],
                }
            }
        ).validate(ctype=ContentType.config)


def test_public_validator_rejects_present_empty_trusted_interface_list():
    candidate = deepcopy(CASES[2]["expected"])
    candidate[source_guard.ROOT]["vlan"][0]["dai-trusted-interfaces"] = []
    with pytest.raises(ConfigError):
        source_guard.validate(candidate)


def test_parser_enforces_input_byte_and_line_limits():
    with pytest.raises(ConfigError):
        source_guard.parse("vlan 100\n arp anti-attack-check enable\n" + (" " * 65536))
    with pytest.raises(ConfigError):
        source_guard.parse("vlan 100\n" + ("\n" * 4096) + " arp anti-attack-check enable")


def test_dedicated_yang_module_passes_pyang():
    pyang = shutil.which("pyang")
    if pyang is None:
        candidate = Path(sys.executable).with_name("pyang")
        if candidate.is_file():
            pyang = str(candidate)
    if pyang is None:
        pytest.skip("pyang is not installed")
    result = subprocess.run(
        [pyang, "-p", str(YANG.parent), str(YANG)],
        capture_output=True,
        check=False,
        text=True,
        timeout=10,
    )
    assert result.returncode == 0, result.stderr
    assert not result.stdout
