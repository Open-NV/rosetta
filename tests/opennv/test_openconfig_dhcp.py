"""OpenConfig DHCP client projection and target replay coverage."""

import copy
import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.openconfig import INTERFACES, from_openconfig, to_openconfig

BASE = Path(__file__).resolve().parents[2]


def _rename_oc(data, source, target):
    expected = copy.deepcopy(data)
    for row in expected[INTERFACES]["interface"]:
        if row["name"] == source:
            row["name"] = row["config"]["name"] = target
    return expected


# Each variant names the port and literal native commands. Dual stack uses both
# families in order, including the NX-OS prerequisite for a DHCPv6 request.
PHYSICAL = {
    "ios": ("GigabitEthernet0/1", (), ("ip address dhcp",), ("ipv6 address dhcp",)),
    "iosxe": ("GigabitEthernet1", (), ("ip address dhcp",), ("ipv6 address dhcp",)),
    "iosxe_sdwan": ("GigabitEthernet2", (), ("ip address dhcp",), ()),
    "nxos": (
        "Ethernet1/1",
        ("no switchport",),
        ("ip address dhcp",),
        ("ipv6 address use-link-local-only", "ipv6 address dhcp"),
    ),
    "eos": ("Ethernet2", ("no switchport",), ("ip address dhcp",), ()),
    "vyos": ("eth0", (), ("address dhcp",), ("address dhcpv6",)),
}
MANAGEMENT = {
    "nxos": ("mgmt0", (), ("ip address dhcp",), PHYSICAL["nxos"][3]),
    "iosxr": ("MgmtEth0/RP0/CPU0/0", (), ("ipv4 address dhcp",), ("ipv6 address dhcp",)),
}
SVI = {"nxos": ("Vlan7", (), ("ip address dhcp",), PHYSICAL["nxos"][3])}


def native(profile, spec, families):
    name, setup, v4, v6 = spec
    commands = setup + (v4 if "4" in families else ()) + (v6 if "6" in families else ())
    if profile == "vyos":
        return "".join(f"set interfaces ethernet {name} {cmd}\n" for cmd in commands)
    return f"interface {name}\n" + "".join(f" {cmd}\n" for cmd in commands) + "!\n"


@pytest.mark.parametrize(
    "group,families,source,target",
    [
        pytest.param(group, families, a, b, id=f"{kind}-{families}-{a}-{b}")
        for kind, group in (("ethernet", PHYSICAL), ("management", MANAGEMENT), ("svi", SVI))
        for families in ("4", "6", "46")
        for a in group
        for b in group
        if "6" not in families or (group[a][3] and group[b][3])
    ],
)
def test_request_survives_translation_in_both_directions(group, families, source, target):
    port, dest = group[source][0], group[target][0]
    raw = native(source, group[source], families)
    data = to_openconfig(parse(source, raw), platform=source)
    interface = data[INTERFACES]["interface"][0]
    if group is SVI:
        unit = interface["openconfig-vlan:routed-vlan"]
        assert unit["config"] == {"vlan": 7}
        assert interface["config"]["type"] == "iana-if-type:l3ipvlan"
        assert "subinterfaces" not in interface
    else:
        unit = interface["subinterfaces"]["subinterface"][0]
        assert unit["index"] == 0
    assert {k: v for k, v in unit.items() if k.startswith("openconfig-if-ip:")} == {
        f"openconfig-if-ip:ipv{family}": {"config": {"dhcp-client": True}} for family in families
    }
    candidate = from_openconfig(data, platform=target, interface_map={port: dest})
    rendered = translate(target, candidate)
    assert rendered == native(target, group[target], families)
    restored = to_openconfig(parse(target, rendered), platform=target)
    assert restored == _rename_oc(data, port, dest)
    back = from_openconfig(restored, platform=source, interface_map={dest: port})
    assert translate(source, back) == raw


@pytest.mark.parametrize(
    "source,native,port,target",
    [
        (
            "vyos",
            "set interfaces ethernet eth0 address 192.0.2.1/24\nset interfaces ethernet eth0 address dhcp\nset interfaces ethernet eth0 address 2001:db8:51::1/64\nset interfaces ethernet eth0 address dhcpv6\n",
            "eth0",
            "eth1",
        ),
        (
            "vyos",
            "set interfaces ethernet eth1 vif 221 address dhcp\n"
            "set interfaces ethernet eth1 vif 221 address dhcpv6\n"
            "set interfaces ethernet eth1 vif 221 address 192.0.2.1/24\n",
            "eth1",
            "eth2",
        ),
    ],
)
def test_dhcp_projection_renders_and_reparses_exact_openconfig(source, native, port, target):
    source_tree = parse(source, native)
    data = to_openconfig(source_tree, platform=source)
    candidate = from_openconfig(data, platform=source, interface_map={port: target})
    rendered = translate(source, candidate)
    restored = to_openconfig(parse(source, rendered), platform=source)
    assert restored == _rename_oc(data, port, target)


@pytest.mark.parametrize(
    "profile,native",
    [
        ("ios", "interface GigabitEthernet0/1\n ipv6 address dhcp rapid-commit\n"),
        ("iosxe", "interface GigabitEthernet1\n ipv6 address dhcp rapid-commit\n"),
    ],
)
def test_rapid_commit_is_rejected_by_openconfig(profile, native):
    with pytest.raises(ConfigError):
        to_openconfig(parse(profile, native), platform=profile)


def test_false_dhcp_client_and_unrenderable_options_are_rejected():
    data = to_openconfig(
        parse("ios", "interface GigabitEthernet0/1\n ip address dhcp\n"), platform="ios"
    )
    unit = data[INTERFACES]["interface"][0]["subinterfaces"]["subinterface"][0]
    unit["openconfig-if-ip:ipv4"]["config"]["dhcp-client"] = False
    with pytest.raises(ConfigError):
        from_openconfig(data, platform="ios")

    data = to_openconfig(
        parse("ios", "interface GigabitEthernet0/1\n ip address dhcp\n"), platform="ios"
    )
    unit = data[INTERFACES]["interface"][0]["subinterfaces"]["subinterface"][0]
    unit["openconfig-if-ip:ipv4"]["config"]["dhcp-client"] = "true"
    with pytest.raises(ConfigError):
        from_openconfig(data, platform="ios")


@pytest.mark.parametrize(
    "mapping",
    [
        {"Ethernet1/1": "Ethernet1"},
        {"Ethernet9/9": "Ethernet1/2"},
        {"Ethernet1/1": "mgmt0"},
    ],
)
def test_invalid_dhcp_interface_targeting_fails_closed(mapping):
    data = to_openconfig(
        parse("nxos", "interface Ethernet1/1\n no switchport\n ip address dhcp\n"), platform="nxos"
    )
    with pytest.raises(ConfigError):
        from_openconfig(data, platform="nxos", interface_map=mapping)


def test_eos_dhcp_client_readback_capture_projects_and_replays():
    capture = json.loads((BASE / "fixtures/captures/eos/dhcp-client/trial-1.json").read_text())
    native = "\n".join(capture["cases"][0]["readback"]) + "\n"
    data = to_openconfig(parse("eos", native), platform="eos")
    restored = to_openconfig(
        parse("eos", translate("eos", from_openconfig(data, platform="eos"))), platform="eos"
    )
    assert restored == data


@pytest.mark.parametrize("trial", (1, 2))
def test_iosxe_device_rapid_commit_cannot_silently_become_plain_dhcp(trial):
    captured = BASE / f"fixtures/captures/iosxe/c8000v-handoff/trial-{trial}/selected.cfg"
    section = (
        "interface GigabitEthernet2\n"
        + captured.read_text().split("interface GigabitEthernet2\n", 1)[1].split("!", 1)[0]
    )
    assert "ipv6 address dhcp rapid-commit" in section
    with pytest.raises(ConfigError, match="extra client options"):
        to_openconfig(parse("iosxe", section), platform="iosxe")


def test_nexus_routed_vlan_requires_matching_type_and_tag():
    from opennv_rosetta.openconfig import _check_schema

    data = to_openconfig(parse("nxos", native("nxos", SVI["nxos"], "46")), platform="nxos")
    with pytest.raises(ConfigError):
        from_openconfig(data, platform="eos")
    with pytest.raises(ConfigError):
        from_openconfig(data, platform="nxos", interface_map={"Vlan7": "Vlan8"})
    item = data[INTERFACES]["interface"][0]
    item["openconfig-vlan:routed-vlan"]["config"]["vlan"] = 8
    with pytest.raises(ConfigError, match="VLAN ID"):
        from_openconfig(data, platform="nxos")
    item["openconfig-vlan:routed-vlan"]["config"]["vlan"] = 7
    item["config"]["type"] = "iana-if-type:ethernetCsmacd"
    with pytest.raises(ConfigError, match="Invalid OpenConfig"):
        _check_schema(data)


@pytest.mark.parametrize(
    "target,name",
    [
        ("sonic", "Ethernet0"),
        ("iosxr", "GigabitEthernet0/0/0/0"),
        ("eos", "Ethernet1"),
        ("iosxe_sdwan", "GigabitEthernet1"),
        ("nxos", "mgmt0"),
    ],
)
def test_no_invented_dhcpv6_or_management_role(target, name):
    data = to_openconfig(parse("vyos", native("vyos", PHYSICAL["vyos"], "6")), platform="vyos")
    with pytest.raises(ConfigError):
        from_openconfig(data, platform=target, interface_map={"eth0": name})


def test_dhcp_requires_explicit_profile_and_correct_switchport_mode():
    candidate = parse("eos", native("eos", PHYSICAL["eos"], "4"))
    for platform in (None, "nxos"):
        with pytest.raises(ConfigError):
            to_openconfig(candidate, platform=platform)
    data = to_openconfig(candidate, platform="eos")
    with pytest.raises(ConfigError):
        from_openconfig(data)
    with pytest.raises(ConfigError):
        to_openconfig(parse("eos", "interface Ethernet2\n ip address dhcp\n"), platform="eos")
    with pytest.raises(ConfigError):
        to_openconfig(
            parse(
                "ios",
                "interface GigabitEthernet0/1\n ip address dhcp\n ipv6 address autoconfig default\n",
            ),
            platform="ios",
        )


def test_cli_vyos_dhcp_to_eos_example(tmp_path, monkeypatch, capsys):
    import sys

    from opennv_rosetta.cli import main

    monkeypatch.setattr(
        sys,
        "argv",
        ["rosetta", "parse", "vyos", str(BASE / "examples/vyos-dhcp.set"), "--openconfig"],
    )
    main()
    document = tmp_path / "dhcp.json"
    document.write_text(capsys.readouterr().out)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "rosetta",
            "translate",
            "eos",
            str(document),
            "--openconfig",
            "--rename-interface",
            "eth0=Ethernet2",
        ],
    )
    main()
    assert capsys.readouterr().out == (BASE / "examples/eos-dhcp.cfg").read_text()
