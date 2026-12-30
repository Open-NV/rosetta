"""Prove VLAN and VRF identities survive an OpenConfig round trip."""

import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.cli import main
from opennv_rosetta.openconfig import (
    INSTANCES,
    INTERFACES,
    VLAN,
    from_openconfig,
    to_openconfig,
)
from opennv_rosetta.render import normalized

BASE = Path(__file__).resolve().parents[2]
CAPTURES = BASE / "fixtures/captures"
EXAMPLES = BASE / "examples"
SOURCE = "GigabitEthernet0/0/0"
TARGETS = {
    "ios": "GigabitEthernet0/1",
    "iosxe": SOURCE,
    "iosxe_sdwan": "GigabitEthernet1",
    "nxos": "Ethernet1/1",
    "iosxr": "TenGigE0/0/0/1",
    "eos": "Ethernet1",
    "sonic": "Ethernet8",
    "vyos": "eth2",
}


def _example(os="iosxe"):
    return json.loads((EXAMPLES / f"{os}-extranet.json").read_text())


def _units(data):
    return data[INTERFACES]["interface"][0]["subinterfaces"]["subinterface"]


def _roundtrip(os, raw):
    native = parse(os, raw)
    oc = to_openconfig(native, platform=os)
    recovered = from_openconfig(oc, platform=os)
    assert normalized(recovered) == normalized(native)
    assert normalized(parse(os, translate(os, recovered))) == normalized(native)
    return oc


def test_documented_cli_before_and_after(monkeypatch, capsys):
    def run(*args):
        monkeypatch.setattr(sys, "argv", ["rosetta", *args])
        main()
        return capsys.readouterr().out

    monkeypatch.chdir(BASE)
    for os in ("iosxe", "eos"):
        before = f"examples/{os}-extranet.cfg"
        data = f"examples/{os}-extranet.json"
        assert run("parse", os, before, "--openconfig") == Path(data).read_text()
        assert json.loads(run("validate", data, "--openconfig")) == _example(os)
        assert run("translate", os, data, "--openconfig") == Path(before).read_text()
    after = run(
        "translate",
        "eos",
        "examples/iosxe-extranet.json",
        "--openconfig",
        "--rename-interface",
        f"{SOURCE}=Ethernet1",
    )
    assert after == (EXAMPLES / "eos-extranet.cfg").read_text()
    assert _units(_example()) == _units(_example("eos"))


@pytest.mark.parametrize("os", list(TARGETS))
def test_move_a_link_to_each_profile_and_back(os):
    # Every target can use this index. Confirm that no parent is invented.
    source = f"interface {SOURCE}.410\n encapsulation dot1q 410\n ip address 192.0.2.0 255.255.255.254\n ipv6 address 2001:db8::1/127\n!"
    data = _roundtrip("iosxe", source)
    saved = deepcopy(data)
    port = TARGETS[os]
    native = from_openconfig(data, platform=os, interface_map={SOURCE: port})
    assert data == saved
    result = _roundtrip(os, translate(os, native))
    assert _units(result) == _units(data)
    assert [i["name"] for i in result[INTERFACES]["interface"]] == [port]
    assert (
        translate("iosxe", from_openconfig(result, platform="iosxe", interface_map={port: SOURCE}))
        == source + "\n"
    )


@pytest.mark.parametrize("os", list(TARGETS))
def test_local_unit_17_and_wire_vlan_410(os):
    data = _example()
    mapping = {SOURCE: TARGETS[os]}
    if os in {"sonic", "vyos"}:
        with pytest.raises(ConfigError, match="equal to the subinterface"):
            from_openconfig(data, platform=os, interface_map=mapping)
        return
    raw = translate(os, from_openconfig(data, platform=os, interface_map=mapping))
    assert f"interface {TARGETS[os]}.17\n" in raw
    assert "vlan 410" in raw if os == "eos" else "dot1q 410" in raw
    (unit,) = _units(_roundtrip(os, raw))
    assert unit["index"] == 17 and unit[VLAN]["match"] == {
        "single-tagged": {"config": {"vlan-id": 410}}
    }
    assert unit == _units(data)[0]


def test_parent_and_units_keep_separate_settings_even_when_interleaved():
    raw = """interface Ethernet2.11
 description Ethernet2
 encapsulation dot1q vlan 1
 shutdown
!
interface Ethernet3
 description Peer
!
interface Ethernet2
 description Parent
 ip address 192.0.2.2/31
 no shutdown
!
interface Ethernet2.12
 encapsulation dot1q vlan 4094
 ipv6 address 2001:db8::1/64
!
"""
    data = _roundtrip("eos", raw)
    assert data[INTERFACES]["interface"][0]["config"]["enabled"] is True
    units = {row["index"]: row for row in _units(data)}
    assert set(units) == {0, 11, 12}
    assert VLAN not in units[0] and units[0]["config"] == {"index": 0}
    assert units[11]["config"] == {"index": 11, "enabled": False, "description": "Ethernet2"}
    assert units[12]["config"] == {"index": 12}
    # Simultaneous swap, including untagged and tagged units, never rewrites descriptions.
    mapped = from_openconfig(
        data, platform="eos", interface_map={"Ethernet2": "Ethernet3", "Ethernet3": "Ethernet2"}
    )
    output = translate("eos", mapped)
    assert "interface Ethernet3.11\n description Ethernet2\n" in output
    assert "interface Ethernet2\n description Peer\n" in output
    with pytest.raises(ConfigError, match="same target"):
        from_openconfig(data, interface_map={"Ethernet2": "Ethernet3"})


def test_double_tag_orientation_and_xr_protocol():
    raw = f"interface {SOURCE}.7\n encapsulation dot1q 100 second-dot1q 4094\n!\n"
    data = _roundtrip("iosxe", raw)
    assert _units(data)[0][VLAN]["match"] == {
        "double-tagged": {"config": {"outer-vlan-id": 100, "inner-vlan-id": 4094}}
    }
    xr = from_openconfig(data, platform="iosxr", interface_map={SOURCE: TARGETS["iosxr"]})
    rendered = translate("iosxr", xr)
    assert "encapsulation dot1q 100 second-dot1q 4094" in rendered
    assert _units(_roundtrip("iosxr", rendered)) == _units(data)
    for os in set(TARGETS) - {"iosxe", "iosxr"}:
        with pytest.raises(ConfigError):
            from_openconfig(data, platform=os, interface_map={SOURCE: TARGETS[os]})


@pytest.mark.parametrize(
    "case", ["dot1q-subinterface-31", "tagged-down", "tagged-v6", "tagged-partner"]
)
def test_sonic_saved_configdb_readbacks(case):
    path = CAPTURES / f"sonic/campaigns/sonic-wan-6/sonic-wan-{case}.json"
    readback = json.loads(path.read_text())["sanitized_readback_config"]
    raw = json.dumps(readback)
    # A dotted Ethernet name alone is ambiguous without the CONFIG_DB source profile.
    with pytest.raises(ConfigError):
        to_openconfig(parse("sonic", raw))
    data = _roundtrip("sonic", raw)
    (unit,) = _units(data)
    assert unit[VLAN]["match"]["single-tagged"]["config"]["vlan-id"] == unit["index"]
    assert json.loads(translate("sonic", from_openconfig(data, platform="sonic"))) == readback


def test_vyos_readback_ethernet_extract_and_guard_against_dropping_rip():
    raw = (CAPTURES / "vyos/wan/running-readback.set").read_text()
    with pytest.raises(ConfigError):
        to_openconfig(parse("vyos", raw), platform="vyos")
    data = _roundtrip(
        "vyos", "\n".join(line for line in raw.splitlines() if line.startswith("set interfaces "))
    )
    assert {u["index"] for u in _units(data)} == {0, 410}


def _eos_vrf():
    captured = json.loads((CAPTURES / "eos/wan/trial-1.json").read_text())["cases"]
    declarations = [line for line in captured[1]["readback"] if line.startswith("vrf instance ")]
    return _roundtrip("eos", "\n".join(declarations + captured[2]["readback"]))


def test_eos_saved_vrf_declaration_and_dual_stack_port_move_together():
    data = _eos_vrf()
    (instance,) = data[INSTANCES]["network-instance"]
    assert instance["config"]["type"] == "openconfig-network-instance-types:L3VRF"
    assert instance["interfaces"]["interface"][0]["config"] == {
        "id": "Ethernet1.410",
        "interface": "Ethernet1",
        "subinterface": 410,
    }
    raw = translate(
        "eos", from_openconfig(data, platform="eos", interface_map={"Ethernet1": "Ethernet7"})
    )
    assert "interface Ethernet7.410\n" in raw and " vrf PARTNER\n" in raw
    assert "Ethernet1" not in str(_roundtrip("eos", raw))


@pytest.mark.parametrize(
    "fault", ["unknown", "wrong-index", "two-vrfs", "mismatched-id", "wrong-type", "extra"]
)
def test_reject_ambiguous_or_lossy_bindings(fault):
    data = _eos_vrf()
    instances = data[INSTANCES]["network-instance"]
    member = instances[0]["interfaces"]["interface"][0]
    if fault == "unknown":
        member["config"]["interface"] = "Ethernet2"
    elif fault == "wrong-index":
        member["config"]["subinterface"] = 411
    elif fault == "two-vrfs":
        duplicate = deepcopy(instances[0])
        duplicate["name"] = duplicate["config"]["name"] = "OTHER"
        instances.append(duplicate)
    elif fault == "mismatched-id":
        member["id"] = member["config"]["id"] = "OTHER"
    elif fault == "wrong-type":
        instances[0]["config"]["type"] = "openconfig-network-instance-types:DEFAULT_INSTANCE"
    else:
        instances[0]["config"]["enabled"] = True
    with pytest.raises(ConfigError):
        from_openconfig(data)


@pytest.mark.parametrize(
    "fault",
    [
        "no-match",
        "extra-match",
        "range",
        "tag-zero",
        "too-high",
        "boolean",
        "unit-zero",
        "boolean-key",
        "duplicate",
        "state",
        "mismatch",
    ],
)
def test_reject_invalid_or_lossy_matches(fault):
    data = _example()
    unit = _units(data)[0]
    match = unit[VLAN]["match"]
    if fault == "no-match":
        del unit[VLAN]
    elif fault in {"extra-match", "range"}:
        if fault == "range":
            match.clear()
        match["single-tagged-range"] = {"config": {"low-vlan-id": 1, "high-vlan-id": 20}}
    elif fault in {"tag-zero", "too-high", "boolean"}:
        match["single-tagged"]["config"]["vlan-id"] = {
            "tag-zero": 0,
            "too-high": 4095,
            "boolean": True,
        }[fault]
    elif fault in {"unit-zero", "boolean-key"}:
        unit["index"] = unit["config"]["index"] = 0 if fault == "unit-zero" else True
    elif fault == "duplicate":
        _units(data).append(deepcopy(unit))
    elif fault == "state":
        unit["state"] = {"index": 17}
    else:
        unit["config"]["index"] = 11
    with pytest.raises(ConfigError):
        from_openconfig(data)


@pytest.mark.parametrize(
    ("os", "line"),
    [
        ("iosxe", "encapsulation dot1q 101 native"),
        ("iosxr", "dot1q vlan 101"),
        ("iosxr", "encapsulation dot1ad 101 second-dot1q 15"),
        ("iosxr", "encapsulation dot1q 101 second-dot1q 15-20"),
        ("eos", "vrf UNDECLARED"),
        ("eos", "description only"),
    ],
)
def test_reject_ambiguous_native_subinterfaces(os, line):
    raw = f"interface {TARGETS[os]}.7\n {line}\n!\n"
    with pytest.raises(ConfigError):
        to_openconfig(parse(os, raw), platform=os)


@pytest.mark.parametrize(
    "options",
    [
        [],
        ["--rename-interface", "bad"],
        ["--rename-interface", "other=Ethernet2"],
        ["--rename-interface", f"{SOURCE}=Loopback1"],
        ["--rename-interface", f"{SOURCE}=Ethernet1.100"],
        ["--rename-interface", f"{SOURCE}=Ethernet1", "--rename-interface", f"{SOURCE}=Ethernet2"],
    ],
)
def test_cli_stops_before_writing_wrong_port(options, monkeypatch, capsys):
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "rosetta",
            "translate",
            "eos",
            str(EXAMPLES / "iosxe-extranet.json"),
            "--openconfig",
            *options,
        ],
    )
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2 and not capsys.readouterr().out


@pytest.mark.parametrize(
    "raw",
    [
        "interface Ethernet1\n!\ninterface Ethernet1.5\n encapsulation dot1q vlan 410",
        "interface Ethernet1.5\n encapsulation dot1q vlan 410\n vrf EXTERNAL",
        "interface Ethernet1.5\n encapsulation dot1q vlan 410\n ipv6 address 2001:db8::1/127\n ip address 192.0.2.0/31",
    ],
)
def test_refuse_native_input_that_would_change_on_import(raw):
    candidate = parse("eos", raw)
    with pytest.raises(ConfigError):
        to_openconfig(candidate, platform="eos")


def test_vrf_on_parent_and_tagged_unit_use_different_references():
    raw = """vrf instance CORE
!
vrf instance PARTNER
!
interface Ethernet1
 vrf CORE
 ip address 192.0.2.0/31
!
interface Ethernet1.17
 encapsulation dot1q vlan 410
 vrf PARTNER
 ip address 198.51.100.0/31
!
"""
    data = _roundtrip("eos", raw)
    _units(data).reverse()
    result = from_openconfig(data, platform="eos", interface_map={"Ethernet1": "Ethernet2"})
    rows = result[ROOT]["interfaces"]["interface"]
    assert {i["name"]: i["config"]["vrf"] for i in rows} == {
        "Ethernet2": "CORE",
        "Ethernet2.17": "PARTNER",
    }


def test_renaming_requires_openconfig(monkeypatch, capsys, tmp_path):
    path = tmp_path / "native.json"
    path.write_text(json.dumps(from_openconfig(_example())))
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "rosetta",
            "translate",
            "iosxe",
            str(path),
            "--rename-interface",
            f"{SOURCE}=GigabitEthernet2",
        ],
    )
    with pytest.raises(SystemExit) as exc:
        main()
    result = capsys.readouterr()
    assert exc.value.code == 2 and not result.out and "requires --openconfig" in result.err
