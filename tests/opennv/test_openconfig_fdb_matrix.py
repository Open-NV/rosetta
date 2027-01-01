"""Translate complete static FDB access and trunk examples across platforms."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

BASE = Path(__file__).resolve().parents[2]
PLATFORMS = ("ios", "iosxe", "nxos", "eos")
PORTS = {
    "ios": "GigabitEthernet0/1",
    "iosxe": "GigabitEthernet1/0/1",
    "nxos": "Ethernet1/2",
    "eos": "Ethernet3",
}
CASE_IDS = {
    "ios": {"access": "ios-static-fdb-access", "trunk": "ios-static-fdb-trunk"},
    "iosxe": {"access": "iosxe-static-fdb-access", "trunk": "iosxe-static-fdb-trunk"},
    "nxos": {"access": "nxos-static-fdb-access", "trunk": "nxos-static-fdb-trunk"},
    "eos": {"access": "eos-static-fdb-access", "trunk": "eos-static-fdb-trunk"},
}


def fixture(platform, case_id):
    rows = json.loads((BASE / f"fixtures/research/{platform}.json").read_text(encoding="utf-8"))
    (row,) = (row for row in rows if row["id"] == case_id)
    return row["native"]


def remap_strings(value, mapping):
    if isinstance(value, dict):
        return {key: remap_strings(item, mapping) for key, item in value.items()}
    if isinstance(value, list):
        return [remap_strings(item, mapping) for item in value]
    return mapping.get(value, value) if isinstance(value, str) else value


@pytest.mark.parametrize("mode", ("access", "trunk"))
@pytest.mark.parametrize("source", PLATFORMS)
@pytest.mark.parametrize("target", PLATFORMS)
def test_static_fdb_openconfig_cross_platform_matrix(source, target, mode):
    source_native = fixture(source, CASE_IDS[source][mode])
    source_model = parse(source, source_native)
    source_oc = to_openconfig(source_model, platform=source)

    mapping = {PORTS[source]: PORTS[target]}
    target_model = from_openconfig(source_oc, platform=target, interface_map=mapping)
    target_native = translate(target, target_model)
    target_reparsed = parse(target, target_native)
    target_oc = to_openconfig(target_reparsed, platform=target)
    entries = target_reparsed[ROOT]["static-fdb"]["entry"]
    assert {entry["vlan"] for entry in entries} == ({120} if mode == "access" else {120, 130})
    assert all(entry["interface"] == PORTS[target] for entry in entries)

    assert "vlan 120" in target_native, (source, target, mode)
    if mode == "access":
        assert "switchport mode access" in target_native, (source, target)
        assert "switchport access vlan 120" in target_native, (source, target)
    else:
        assert "switchport mode trunk" in target_native, (source, target)
        assert "switchport trunk allowed vlan 120,130" in target_native, (source, target)

    restored = remap_strings(target_oc, {PORTS[target]: PORTS[source]})
    assert restored == source_oc, (source, target, mode)
