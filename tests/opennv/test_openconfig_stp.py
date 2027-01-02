"""Portable spanning-tree settings must survive native reparse on the selected target."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, check_device, parse, translate
from opennv_rosetta.openconfig import INTERFACES, from_openconfig, to_openconfig
from opennv_rosetta.openconfig_stp import ROOT as STP
from opennv_rosetta.openconfig_stp import TYPES

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"
FILES = FIXTURES / "devices/stp"
PORTS = {
    "ios": "GigabitEthernet1/0/8",
    "iosxe": "GigabitEthernet1/0/9",
    "nxos": "Ethernet1/8",
    "eos": "Ethernet1",
    "iosxe_sdwan": "GigabitEthernet0/1/2",
}
SWITCHES = tuple(PORTS)[:-1]
CISCO = SWITCHES[:3]
CASES = {
    profile: {
        row["id"]: row["native"]
        for row in json.loads((FIXTURES / "research" / (profile + ".json")).read_text())
    }
    for profile in (*PORTS, "sonic")
}


def native(profile, case):
    return CASES[profile][profile.replace("_", "-") + "-stp-" + case]


def export(profile, raw):
    return to_openconfig(parse(profile, raw), platform=profile)


def port(data):
    return data[STP]["interfaces"]["interface"][0]["config"]


def move(source, target, case):
    data = export(source, native(source, case))
    before = deepcopy(data)
    model = from_openconfig(data, platform=target, interface_map={PORTS[source]: PORTS[target]})
    result = export(target, translate(target, model))
    assert data == before
    assert result == json.loads(json.dumps(before).replace(PORTS[source], PORTS[target]))
    return port(result)


@pytest.mark.parametrize("source", PORTS)
@pytest.mark.parametrize("target", PORTS)
def test_edge_guard_and_downstream_root_protection(source, target):
    assert move(source, target, "protected-host") == {
        "name": PORTS[target],
        "edge-port": TYPES + "EDGE_ENABLE",
        "bpdu-guard": True,
    }
    assert move(source, target, "protected-downstream") == {"name": PORTS[target], "guard": "ROOT"}


@pytest.mark.parametrize("source", SWITCHES)
@pytest.mark.parametrize("target", SWITCHES)
def test_trunk_loop_guard_and_explicit_overrides(source, target):
    assert move(source, target, "loop-guard-trunk")["guard"] == "LOOP"
    assert move(source, target, "guard-none")["guard"] == "NONE"
    assert move(source, target, "host-override")["bpdu-guard"] is False
    assert move(source, target, "filter-enable")["bpdu-filter"] is True
    assert move(source, target, "filter-disable")["bpdu-filter"] is False


@pytest.mark.parametrize(
    "case", ["loop-guard-trunk", "guard-none", "host-override", "filter-enable", "filter-disable"]
)
def test_managed_xe_requires_qualified_forms(case):
    with pytest.raises(ConfigError):
        from_openconfig(
            export("ios", native("ios", case)),
            platform="iosxe_sdwan",
            interface_map={PORTS["ios"]: PORTS["iosxe_sdwan"]},
        )


def test_installed_example_and_observed_access_port():
    raw = (FILES / "iosxe.cfg").read_text()
    data = json.loads((FILES / "openconfig.json").read_text())
    assert data == export("iosxe", raw)
    target = from_openconfig(data, platform="eos", interface_map={PORTS["iosxe"]: "Ethernet1"})
    assert translate("eos", target) == (FILES / "eos.cfg").read_text()
    returned = parse("eos", (FILES / "eos-returned.cfg").read_text())
    with pytest.raises(ConfigError):
        to_openconfig(returned, platform="eos")
    evidence = json.loads((FILES / "eos-switchport.json").read_text())
    assert to_openconfig(returned, platform="eos", eos_switchports=evidence) == to_openconfig(
        target, platform="eos"
    )
    evidence["show interfaces Ethernet1 switchport"]["Operational Mode"] = "trunk"
    with pytest.raises(ConfigError):
        to_openconfig(returned, platform="eos", eos_switchports=evidence)


def test_port_renaming_and_reference_checks_apply_to_every_row():
    raw = native("ios", "protected-host") + native("ios", "protected-downstream").replace(
        PORTS["ios"], "GigabitEthernet1/0/17"
    )
    data = export("ios", raw)
    data[STP]["interfaces"]["interface"].reverse()
    target = from_openconfig(
        data,
        platform="nxos",
        interface_map={PORTS["ios"]: "Ethernet1/17", "GigabitEthernet1/0/17": "Ethernet1/8"},
    )
    output = translate("nxos", target)
    rows = {i["name"]: i["config"] for i in export("nxos", output)[STP]["interfaces"]["interface"]}
    assert rows["Ethernet1/17"]["bpdu-guard"] and rows["Ethernet1/8"]["guard"] == "ROOT"
    data[INTERFACES]["interface"].pop()
    with pytest.raises(ConfigError):
        from_openconfig(data, platform="ios")


@pytest.mark.parametrize("target", ["sonic", "vyos", "iosxr", None])
def test_guard_controls_require_supported_switch_target(target):
    with pytest.raises(ConfigError):
        from_openconfig(export("eos", native("eos", "protected-host")), platform=target)


@pytest.mark.parametrize(
    "change",
    [
        {"edge-port": TYPES + "EDGE_DISABLE"},
        {"edge-port": "EDGE_ENABLE"},
        {"name": "Ethernet1/11"},
        {"bpdu-guard": "false"},
        {"guard": "LOOP"},
        {"unknown": True},
        {"link-type": "SHARED"},
    ],
)
def test_do_not_drop_unmapped_fields_or_mutate_the_input(change):
    data = export("nxos", native("nxos", "protected-host"))
    port(data).update(change)
    snapshot = deepcopy(data)
    with pytest.raises(ConfigError):
        from_openconfig(data, platform="nxos")
    assert snapshot == data


@pytest.mark.parametrize("source", CISCO)
@pytest.mark.parametrize("target", CISCO)
def test_named_mst_regions_and_priority(source, target):
    raw = CASES[source][source + "-mst-region-map"] + "spanning-tree mst 1 priority 12288\n"
    data = export(source, raw)
    assert data[STP]["global"]["config"]["enabled-protocol"] == [TYPES + "MSTP"]
    assert data[STP]["mstp"]["config"]["name"] in raw
    output = translate(target, from_openconfig(data, platform=target))
    assert export(target, output) == data
    for other in ("eos", "sonic", "iosxe_sdwan"):
        with pytest.raises(ConfigError):
            from_openconfig(data, platform=other)


@pytest.mark.parametrize("target", CISCO)
def test_rapid_pvst_vlan_priorities(target):
    raw = "spanning-tree mode rapid-pvst\nspanning-tree vlan 53,60-62 priority 8192\n"
    data = export("iosxe", raw)
    assert [r["vlan-id"] for r in data[STP]["rapid-pvst"]["vlan"]] == [53, 60, 61, 62]
    assert export(target, translate(target, from_openconfig(data, platform=target))) == data
    with pytest.raises(ConfigError):
        from_openconfig(data, platform="iosxe_sdwan")


@pytest.mark.parametrize("target", [*SWITCHES, "sonic"])
def test_mst_mode_from_sonic_capture(target):
    path = FIXTURES / "captures/sonic/campaigns/sonic-stp-5/sonic-stp-mst-mode.json"
    observed = json.loads(path.read_text())["sanitized_readback_config"]
    data = export("sonic", json.dumps(observed))
    assert data == {STP: {"global": {"config": {"enabled-protocol": [TYPES + "MSTP"]}}}}
    assert export(target, translate(target, from_openconfig(data, platform=target))) == data


def test_mst_timers_and_instance_ranges():
    raw = '{"STP":{"GLOBAL":{"mode":"mst","hello_time":"3","forward_delay":"15","max_age":"20"}}}'
    data = export("sonic", raw)
    assert data[STP]["mstp"]["config"] == {"hello-time": 3, "forwarding-delay": 15, "max-age": 20}
    assert json.loads(translate("sonic", from_openconfig(data, platform="sonic"))) == json.loads(
        raw
    )
    with pytest.raises(ConfigError):
        from_openconfig(data, platform="ios")
    raw = "spanning-tree mode mstp\nspanning-tree mst 5 priority 16384\n"
    tree = export("eos", raw)
    assert export("nxos", translate("nxos", from_openconfig(tree, platform="nxos"))) == tree
    with pytest.raises(ConfigError):
        export("eos", raw.replace("mst 5", "mst 0"))
    with pytest.raises(ConfigError):
        export("eos", raw.replace("16384", "0"))


@pytest.mark.parametrize(
    "case", ["pvst-protected", "mst-edge-link", "mst-root-guard", "mst-shared"]
)
def test_sonic_keeps_mandatory_enabled_and_shutdown_native(case):
    raw = native("sonic", case)
    assert json.loads(translate("sonic", parse("sonic", raw))) == json.loads(raw)
    with pytest.raises(ConfigError):
        export("sonic", raw)


def test_protocol_and_edge_modes_cannot_be_guessed():
    for mode in ("normal", "network"):
        with pytest.raises(ConfigError):
            export(
                "eos", native("eos", "protected-host").replace("portfast edge", "portfast " + mode)
            )
    edge_auto = export(
        "eos", native("eos", "protected-host").replace("portfast edge", "portfast auto")
    )
    assert port(edge_auto)["edge-port"] == TYPES + "EDGE_AUTO"
    with pytest.raises(ConfigError):
        from_openconfig(edge_auto, platform="ios")
    rstp = export("eos", "spanning-tree mode rstp\n")
    assert (
        translate("eos", from_openconfig(rstp, platform="eos")).strip() == "spanning-tree mode rstp"
    )
    with pytest.raises(ConfigError):
        export("eos", "spanning-tree mode none\n")
    rstp[STP]["global"]["config"]["enabled-protocol"].append(TYPES + "MSTP")
    with pytest.raises(ConfigError):
        from_openconfig(rstp, platform="eos")


@pytest.mark.parametrize("profile", SWITCHES)
def test_filter_is_separate_from_guard_and_reset(profile):
    raw = native(profile, "filter-enable")
    report = check_device(profile, raw)
    assert "stp-bpdu-filter-loop-risk-review-required" in report.candidate.issues
    assert "bpdu-guard" not in port(export(profile, raw))
    for bad in (
        raw + " spanning-tree bpdufilter enable\n",
        raw.replace("bpdufilter enable", "bpdufilter"),
        raw.replace("spanning-tree bpdufilter enable", "no spanning-tree bpdufilter"),
    ):
        with pytest.raises(ConfigError):
            parse(profile, bad)
    with pytest.raises(ConfigError):
        translate("nxos" if profile != "nxos" else "eos", parse(profile, raw))


@pytest.mark.parametrize("source", CISCO)
@pytest.mark.parametrize("target", CISCO)
def test_explicit_multi_vlan_server_port(source, target):
    settings = move(source, target, "edge-trunk")
    assert settings["edge-port"] == TYPES + "EDGE_ENABLE"
    assert settings["bpdu-guard"] is True
    raw = native(source, "edge-trunk")
    assert (
        "stp-edge-trunk-direct-host-review-required" in check_device(source, raw).candidate.issues
    )
    for unsupported in ("eos", "iosxe_sdwan"):
        with pytest.raises(ConfigError):
            from_openconfig(
                export(source, raw),
                platform=unsupported,
                interface_map={PORTS[source]: PORTS[unsupported]},
            )


def test_edge_spelling_and_disabled_override_do_not_imply_an_inherited_default():
    for name in ("portfast-edge", "portfast-trunk"):
        raw = native("iosxe", name)
        candidate = parse("iosxe", raw)
        assert parse("iosxe", translate("iosxe", candidate)) == candidate
        assert port(export("iosxe", raw))["edge-port"] == TYPES + "EDGE_ENABLE"
    raw = native("ios", "portfast-disable")
    data = export("ios", raw)
    assert port(data)["edge-port"] == TYPES + "EDGE_DISABLE"
    assert "spanning-tree portfast disable" in translate(
        "ios", from_openconfig(data, platform="ios")
    )
    with pytest.raises(ConfigError):
        from_openconfig(data, platform="iosxe")
    with pytest.raises(ConfigError):
        parse("ios", raw + " spanning-tree portfast\n")
    with pytest.raises(ConfigError):
        parse("ios", raw.replace("portfast disable", "portfast trunk"))
    with pytest.raises(ConfigError):
        export("ios", native("ios", "edge-trunk").replace("portfast trunk", "portfast"))
