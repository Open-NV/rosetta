"""Exercise native OSPFv2 examples through the OpenConfig translation matrix."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.openconfig import INSTANCES, from_openconfig, to_openconfig

BASE = Path(__file__).resolve().parents[2]
PLATFORMS = ("ios", "iosxe", "iosxe_sdwan", "nxos", "eos", "iosxr", "vyos", "sonic")
PORTS = {
    "ios": "GigabitEthernet1",
    "iosxe": "GigabitEthernet1",
    "iosxe_sdwan": "GigabitEthernet1",
    "nxos": "Ethernet1/1",
    "eos": "Ethernet1",
    "iosxr": "GigabitEthernet0/0/0/1",
    "vyos": "eth1",
    "sonic": "Ethernet0",
}
FILES = {
    "ios": "ios.cfg",
    "iosxe": "iosxe.cfg",
    "iosxe_sdwan": "iosxe_sdwan.cfg",
    "nxos": "nxos.cfg",
    "eos": "eos.cfg",
    "iosxr": "iosxr.cfg",
    "vyos": "vyos.set",
    "sonic": "sonic.json",
}


def native(platform):
    return (BASE / "examples/ospf" / FILES[platform]).read_text()


def protocol(data):
    return data[INSTANCES]["network-instance"][0]["protocols"]["protocol"][0]


def ospfv2(data):
    return protocol(data)["ospfv2"]


@pytest.mark.parametrize("source", PLATFORMS)
def test_native_ospf_examples_round_trip_through_openconfig(source):
    data = to_openconfig(parse(source, native(source)), platform=source)
    instance = "default" if source in ("vyos", "sonic") else "42"
    model = from_openconfig(
        data, platform=source, interface_map={PORTS[source]: PORTS[source]}, ospf_instance=instance
    )
    rendered = translate(source, model)
    assert to_openconfig(parse(source, rendered), platform=source) == data


@pytest.mark.parametrize("source", PLATFORMS)
@pytest.mark.parametrize("target", PLATFORMS)
@pytest.mark.parametrize("variant", ["point", "cost"])
def test_ospf_openconfig_cross_platform_matrix(source, target, variant):
    def reference(profile):
        rows = json.loads((BASE / "fixtures/research" / f"{profile}.json").read_text())
        key = profile.replace("_", "-") + "-ospf-ethernet-" + variant
        text = next(row["native"] for row in rows if row["id"] == key)
        if variant == "point":
            assert text == native(profile)
        return parse(profile, text)

    data = to_openconfig(reference(source), platform=source)
    ospf = ospfv2(data)
    assert ospf["global"]["config"]["router-id"] == "192.0.2.1"
    attachment = ospf["areas"]["area"][0]["interfaces"]["interface"][0]["config"]
    area = ospf["areas"]["area"][0]
    assert area["identifier"] == ("0.0.0.0" if variant == "point" else "0.0.0.7")
    if variant == "point":
        assert attachment["metric"] == 45
        assert attachment["network-type"] == "openconfig-ospf-types:POINT_TO_POINT_NETWORK"
    else:
        assert attachment["metric"] == 90
        assert "network-type" not in attachment

    target_instance = "default" if target in ("vyos", "sonic") else "42"
    model = from_openconfig(
        data,
        platform=target,
        interface_map={PORTS[source]: PORTS[target]},
        ospf_instance=target_instance,
    )
    rendered = translate(target, model)
    reparsed = parse(target, rendered)
    assert reparsed == reference(target)


def source_data():
    return json.loads((BASE / "examples/ospf/openconfig.json").read_text())


def test_example_cli_validates_and_renames_the_port_and_process(monkeypatch, capsys):
    import sys

    from opennv_rosetta.cli import main

    directory = BASE / "examples/ospf"
    monkeypatch.setattr(
        sys, "argv", ["rosetta", "parse", "iosxe", str(directory / "iosxe.cfg"), "--openconfig"]
    )
    main()
    assert json.loads(capsys.readouterr().out) == source_data()
    options = [
        str(directory / "openconfig.json"),
        "--openconfig",
        "--ospf-instance",
        "default",
        "--rename-interface",
        "GigabitEthernet1=eth1",
    ]
    monkeypatch.setattr(sys, "argv", ["rosetta", "validate", "--target", "vyos", *options])
    main()
    assert json.loads(capsys.readouterr().out) == source_data()
    monkeypatch.setattr(sys, "argv", ["rosetta", "translate", "vyos", *options])
    main()
    assert parse("vyos", capsys.readouterr().out) == parse("vyos", native("vyos"))
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "rosetta",
            "translate",
            "ios",
            str(directory / "openconfig.json"),
            "--ospf-instance",
            "42",
        ],
    )
    with pytest.raises(SystemExit):
        main()
    assert "--ospf-instance requires --openconfig" in capsys.readouterr().err


@pytest.mark.parametrize("target", PLATFORMS)
def test_tagged_link_references_parent_and_unit_after_rename(target):
    source = native("iosxe").replace(
        "GigabitEthernet1", "GigabitEthernet1.77\n encapsulation dot1Q 77"
    )
    data = to_openconfig(parse("iosxe", source), platform="iosxe")
    original = deepcopy(data)
    port = PORTS[target]
    doc = from_openconfig(
        data,
        platform=target,
        interface_map={PORTS["iosxe"]: port},
        ospf_instance="default" if target in {"sonic", "vyos"} else "42",
    )
    assert data == original
    rendered = translate(target, doc)
    result = to_openconfig(parse(target, rendered), platform=target)
    link = ospfv2(result)["areas"]["area"][0]["interfaces"]["interface"][0]
    assert link["id"] == port + ".77"
    assert link["interface-ref"]["config"] == {"interface": port, "subinterface": 77}


def test_two_areas_multiple_links_and_static_route():
    source = native("iosxe")
    for index, addr, area in ((2, 5, 7), (3, 9, 0)):
        source += (
            "interface GigabitEthernet%d\n ip address 203.0.113.%d 255.255.255.252\n"
            " ip ospf 42 area %d\n!\n"
        ) % (index, addr, area)
    source += "ip route 198.51.100.0 255.255.255.0 203.0.113.2\n"
    model = parse("iosxe", source)
    before = deepcopy(model)
    data = to_openconfig(model, platform="iosxe")
    assert model == before
    protocols = data[INSTANCES]["network-instance"][0]["protocols"]["protocol"]
    areas = next(p for p in protocols if "ospfv2" in p)["ospfv2"]["areas"]["area"]
    assert [a["identifier"] for a in areas] == ["0.0.0.0", "0.0.0.7"]
    links = areas[0]["interfaces"]["interface"]
    assert links[1]["config"] == {"id": "GigabitEthernet3"}
    links.reverse()
    areas.reverse()
    areas[0]["identifier"] = areas[0]["config"]["identifier"] = 7
    assert from_openconfig(data, platform="iosxe") == model


@pytest.mark.parametrize(
    "bad",
    [
        "ref",
        "unit",
        "id",
        "metric",
        "network",
        "duplicate",
        "area",
        "extra",
        "address",
        "protocol",
        "process",
        "interface",
    ],
)
def test_refuse_lossy_or_inconsistent_input(bad):
    data = source_data()
    areas = ospfv2(data)["areas"]["area"]
    links = areas[0]["interfaces"]["interface"]
    link = links[0]
    if bad == "ref":
        link["interface-ref"]["config"]["interface"] = "GigabitEthernet2"
    elif bad == "unit":
        link["interface-ref"]["config"]["subinterface"] = 3
    elif bad == "id":
        link["config"]["id"] = "GigabitEthernet2"
    elif bad == "metric":
        link["config"]["metric"] = 0
    elif bad == "network":
        link["config"]["network-type"] = "openconfig-ospf-types:BROADCAST_NETWORK"
    elif bad == "duplicate":
        other = deepcopy(areas[0])
        other["identifier"] = other["config"]["identifier"] = "0.0.0.7"
        areas.append(other)
    elif bad == "area":
        areas[0]["config"]["identifier"] = "0.0.0.7"
    elif bad == "extra":
        link["config"]["passive"] = True
    elif bad == "address":
        ospfv2(data)["global"]["config"]["router-id"] = "0.0.0.0"
    elif bad == "protocol":
        protocol(data)["config"]["identifier"] = protocol(data)["identifier"] = (
            "openconfig-policy-types:BGP"
        )
    elif bad == "process":
        extra = deepcopy(protocol(data))
        extra["config"]["name"] = extra["name"] = "98"
        data[INSTANCES]["network-instance"][0]["protocols"]["protocol"].append(extra)
    elif bad == "interface":
        del data["openconfig-interfaces:interfaces"]
    with pytest.raises(ConfigError):
        from_openconfig(data, platform="iosxe")


@pytest.mark.parametrize("instance", ["", "0", "65536", "12 3", "default", 123])
def test_numeric_target_instance(instance):
    with pytest.raises(ConfigError):
        from_openconfig(source_data(), platform="ios", ospf_instance=instance)


def test_process_renaming_requires_intent():
    with pytest.raises(ConfigError):
        from_openconfig(source_data())
    with pytest.raises(ConfigError, match="ospf-instance default"):
        from_openconfig(
            source_data(), platform="sonic", interface_map={"GigabitEthernet1": "Ethernet0"}
        )
    data = source_data()
    del data[INSTANCES]
    with pytest.raises(ConfigError, match="requires an OSPF"):
        from_openconfig(data, platform="ios", ospf_instance="5")


@pytest.mark.parametrize(
    ("profile", "before", "after"),
    [
        ("ios", "router-id 192.0.2.1", "passive-interface default"),
        ("iosxe", "ip ospf 42 area 0", "ip ospf 23 area 0"),
        (
            "iosxe",
            "router-id 192.0.2.1",
            "router-id 192.0.2.1\n network 203.0.113.0 0.0.0.3 area 0",
        ),
        ("nxos", "feature ospf\n", ""),
        ("eos", " no switchport\n", ""),
        ("iosxr", " ipv4 address 203.0.113.1 255.255.255.252", " description missing-address"),
        ("vyos", "interface eth1 cost 45", "interface eth1 hello-interval 5"),
        ("sonic", "Ethernet0|0.0.0.0", "Ethernet0|203.0.113.1"),
        ("sonic", '"metric": "45"', '"metric": "45", "priority": "5"'),
    ],
)
def test_native_settings_are_never_silently_dropped(profile, before, after):
    assert before in native(profile)
    doc = parse(profile, native(profile).replace(before, after))
    with pytest.raises(ConfigError):
        to_openconfig(doc, platform=profile)
