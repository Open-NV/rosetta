"""Check real protocol, logical interface and member references through the bundled schema."""

import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.cli import main
from opennv_rosetta.openconfig import INTERFACES, from_openconfig, to_openconfig
from opennv_rosetta.openconfig_lag import LACP, MEMBER
from opennv_rosetta.openconfig_switching import AGGREGATION, ETHERNET, SWITCHED

BASE = Path(__file__).resolve().parents[2]
CASES = {
    c["id"]: c for c in json.loads((BASE / "fixtures/openconfig-lag-sources.json").read_bytes())
}
TARGETS = {
    "ios": ("Port-channel20", "GigabitEthernet0/1", "GigabitEthernet0/2"),
    "iosxe": ("Port-channel20", "GigabitEthernet1/0/5", "GigabitEthernet1/0/6"),
    "iosxe_sdwan": ("Port-channel20", "GigabitEthernet0/1/0", "GigabitEthernet0/1/1"),
    "nxos": ("port-channel20", "Ethernet1/5", "Ethernet1/6"),
    "iosxr": ("Bundle-Ether20", "TenGigE0/0/0/1", "TenGigE0/0/0/2"),
    "eos": ("Port-Channel20", "Ethernet5", "Ethernet6"),
    "vyos": ("bond2", "eth1", "eth2"),
    "sonic": ("PortChannel20", "Ethernet8", "Ethernet12"),
}


def export(case):
    row = CASES[case]
    return to_openconfig(parse(row["platform"], row["native"]), platform=row["platform"])


def names(case, target):
    c = CASES[case]
    return dict(zip([c["aggregate"], *c["members"]], TARGETS[target], strict=True))


def ports(data):
    return {p["name"]: p for p in data[INTERFACES]["interface"]}


def test_coverage_and_examples():
    assert len(CASES) == 27 and {c["platform"] for c in CASES.values()} == TARGETS.keys()
    example = BASE / "examples"
    assert (example / "iosxe-lacp.cfg").read_text() == CASES["iosxe-active-fast-min2"]["native"]
    oc = export("iosxe-active-fast-min2")
    assert json.loads((example / "iosxe-lacp.json").read_bytes()) == oc
    xr = from_openconfig(
        oc, platform="iosxr", interface_map=names("iosxe-active-fast-min2", "iosxr")
    )
    assert translate("iosxr", xr) == (example / "iosxr-lacp.cfg").read_text()


@pytest.mark.parametrize("case", CASES)
def test_native_to_openconfig_and_back(case):
    row = CASES[case]
    profile = row["platform"]
    native = parse(profile, row["native"])
    original = deepcopy(native)
    data = to_openconfig(native, platform=profile)
    assert native == original
    before = deepcopy(data)
    member_map = {
        name: p[ETHERNET]["config"][MEMBER] for name, p in ports(data).items() if ETHERNET in p
    }
    assert member_map == dict.fromkeys(row["members"], row["aggregate"])
    if case == "sonic-lag-mode-static":
        assert LACP not in data
        assert ports(data)[row["aggregate"]][AGGREGATION]["config"] == {"lag-type": "STATIC"}
        with pytest.raises(ConfigError, match="team manager"):
            from_openconfig(data, platform=profile)
        assert parse(profile, translate(profile, native)) == native
        return
    target = from_openconfig(data, platform=profile)
    assert data == before
    assert parse(profile, translate(profile, target)) == native


@pytest.mark.parametrize("target", TARGETS)
@pytest.mark.parametrize(
    "case,unsupported",
    [
        ("iosxe-sdwan-active", set()),
        ("nxos-active-fast-min2", {"iosxe_sdwan"}),
        ("iosxe-passive", {"vyos", "sonic"}),
        ("iosxr-static", {"iosxe_sdwan", "vyos", "sonic"}),
    ],
)
def test_target_renames_every_reference_and_preserves_mode(case, unsupported, target):
    source = export(case)
    mapping = names(case, target)
    if target in unsupported:
        with pytest.raises(ConfigError):
            from_openconfig(source, platform=target, interface_map=mapping)
        return
    converted = from_openconfig(source, platform=target, interface_map=mapping)
    native = translate(target, converted)
    target_oc = to_openconfig(parse(target, native), platform=target)
    parent, first, second = TARGETS[target]
    target_ports = ports(target_oc)
    assert set(target_ports) == {parent, first, second}
    for member in (first, second):
        assert target_ports[member][ETHERNET]["config"] == {MEMBER: parent}
    source_group = ports(source)[CASES[case]["aggregate"]]
    assert target_ports[parent][AGGREGATION] == source_group[AGGREGATION]
    assert target_ports[parent]["config"]["description"] == "LAB-LAG"
    if case == "iosxr-static":
        assert LACP not in target_oc
        assert target_ports[parent][AGGREGATION]["config"] == {"lag-type": "STATIC"}
    else:
        cfg = target_oc[LACP]["interfaces"]["interface"]
        expected = {"name": parent, "lacp-mode": "PASSIVE" if case == "iosxe-passive" else "ACTIVE"}
        if "fast" in case:
            expected["interval"] = "FAST"
            assert target_ports[parent][AGGREGATION]["config"]["min-links"] == 2
        assert cfg == [{"name": parent, "config": expected}]
    if target == "nxos":
        assert ("feature lacp" in native) == (LACP in source)


def test_two_trunks_can_swap_numbers_without_rebinding_the_wrong_members():
    a = CASES["eos-trunk-lacp"]["native"]
    b = (
        CASES["eos-trunk-static"]["native"]
        .replace("Channel10", "Channel20")
        .replace("group 10", "group 20")
    )
    b = b.replace("Ethernet1", "Ethernet3").replace("Ethernet2", "Ethernet4")
    oc = to_openconfig(parse("eos", a + b), platform="eos")
    oc[INTERFACES]["interface"].reverse()
    candidate = from_openconfig(
        oc,
        platform="eos",
        interface_map={"Port-Channel10": "Port-Channel20", "Port-Channel20": "Port-Channel10"},
    )
    rows = {r["name"]: r["config"] for r in candidate[ROOT]["interfaces"]["interface"]}
    for i in (1, 2, 3, 4):
        assert rows[f"Ethernet{i}"]["channel-group"] == (
            {"id": 20, "mode": "active"} if i <= 2 else {"id": 10, "mode": "on"}
        )
    assert "lacp" not in rows["Port-Channel10"]
    assert rows["Port-Channel20"]["lacp"]["min-links"] == 2
    for n in (10, 20):
        assert rows[f"Port-Channel{n}"]["mode"] == "trunk"


@pytest.mark.parametrize(
    "change",
    [
        "dangling",
        "self",
        "missing-mode",
        "protocol-lost",
        "extra-interval",
        "nonuniform",
        "boolean-minimum",
        "too-few",
        "member-vlan",
        "state",
        "static-with-lacp",
        "foreign-parent",
        "alias",
        "loopback",
    ],
)
def test_conflicts_and_loss_of_information_stop_translation(change):
    data = export("eos-active-fast-min2")
    rows = ports(data)
    g = rows["Port-Channel10"][AGGREGATION]["config"]
    member = rows["Ethernet1"][ETHERNET]
    protocol = data[LACP]["interfaces"]["interface"][0]["config"]
    rename = {}
    if change == "dangling":
        member["config"][MEMBER] = "Port-Channel9"
    elif change == "self":
        member["config"][MEMBER] = "Ethernet1"
    elif change == "missing-mode":
        del protocol["lacp-mode"]
    elif change == "protocol-lost":
        del data[LACP]
    elif change == "extra-interval":
        protocol["interval"] = "NONSTANDARD"
    elif change == "nonuniform":
        del rows["Ethernet2"][ETHERNET]
    elif change == "boolean-minimum":
        g["min-links"] = True
    elif change == "too-few":
        g["min-links"] = 3
    elif change == "member-vlan":
        member[SWITCHED] = {"config": {"interface-mode": "ACCESS", "access-vlan": 13}}
    elif change == "state":
        member["state"] = {MEMBER: "Port-Channel10"}
    elif change == "static-with-lacp":
        g["lag-type"] = "STATIC"
    elif change == "foreign-parent":
        rename["Port-Channel10"] = "Bundle-Ether50"
    elif change == "alias":
        rename["Ethernet2"] = "Ethernet1"
    elif change == "loopback":
        rename["Ethernet2"] = "Loopback2"
    with pytest.raises(ConfigError):
        from_openconfig(data, platform="eos", interface_map=rename)


@pytest.mark.parametrize(
    "old,new",
    [
        ("mode active", "mode passive"),
        ("mode active", "mode on"),
        ("lacp timer fast", "lacp timer normal"),
        (" lacp timer fast\n", ""),
        ("lacp timer fast", "lacp port-priority 4000"),
        ("port-channel min-links 2", "port-channel min-links 3"),
        ("Port-Channel10", "Port-Channel11"),
        ("channel-group 10", "channel-group 20"),
        ("channel-group 10", "ip address 192.0.2.1/24\n channel-group 10"),
    ],
)
def test_native_inconsistencies_do_not_disappear(old, new):
    source = CASES["eos-active-fast-min2"]["native"]
    assert old in source
    with pytest.raises(ConfigError):
        to_openconfig(parse("eos", source.replace(old, new, 1)), platform="eos")


def test_unstated_protocol_does_not_turn_into_static_or_active():
    data = export("sonic-portchannel-min2")
    assert LACP not in data
    assert ports(data)["PortChannel10"][AGGREGATION]["config"] == {"min-links": 2}
    with pytest.raises(ConfigError):
        from_openconfig(data, platform="eos", interface_map=names("sonic-portchannel-min2", "eos"))
    with pytest.raises(ConfigError):
        from_openconfig(data)


def test_target_validation_uses_the_same_names_and_limits_as_translation(monkeypatch, capsys):
    source = str(BASE / "examples/iosxe-lacp.json")

    def invoke(*args):
        monkeypatch.setattr(sys, "argv", ["rosetta", *args])
        main()
        return capsys.readouterr().out

    names_xr = names("iosxe-active-fast-min2", "iosxr")
    flags = ["--openconfig", *(f"--rename-interface={a}={b}" for a, b in names_xr.items())]
    assert json.loads(invoke("validate", source, "--target", "iosxr", *flags)) == export(
        "iosxe-active-fast-min2"
    )
    assert (
        invoke("translate", "iosxr", source, *flags)
        == (BASE / "examples/iosxr-lacp.cfg").read_text()
    )
    for invalid in (
        ["--target", "iosxr"],
        ["--target", "iosxr", "--openconfig"],
        flags,
        ["--target", "iosxr", *flags, flags[-1]],
        ["--target", "iosxe_sdwan", *flags],
    ):
        with pytest.raises(SystemExit) as err:
            invoke("validate", source, *invalid)
        assert err.value.code == 2
        assert not capsys.readouterr().out


@pytest.mark.parametrize("target", ["ios", "iosxe", "nxos", "eos"])
def test_routed_bundle_converts_all_three_ports_to_layer_three(target):
    key = "iosxr-active-short-min2"
    text = CASES[key]["native"].replace(
        " description LAB-LAG", " description LAB-LAG\n ipv4 address 192.0.2.1 255.255.255.252"
    )
    oc = to_openconfig(parse("iosxr", text), platform="iosxr")
    mapping = names(key, target)
    native = translate(target, from_openconfig(oc, platform=target, interface_map=mapping))
    assert native.count(" no switchport\n") == 3
    exported = to_openconfig(parse(target, native), platform=target)
    xr = from_openconfig(
        exported, platform="iosxr", interface_map={v: k for k, v in mapping.items()}
    )
    assert xr == parse("iosxr", text)
    with pytest.raises(ConfigError):
        to_openconfig(parse(target, native.replace(" no switchport\n", "", 1)), platform=target)


def test_missing_managed_parent_never_invents_a_physical_bundle():
    native = CASES["iosxe-sdwan-active"]["native"].split("!\n", 1)[1]
    with pytest.raises(ConfigError, match="aggregate interface"):
        to_openconfig(parse("iosxe_sdwan", native), platform="iosxe_sdwan")


def test_missing_nexus_feature_and_unsupported_settings_require_review():
    native = CASES["nxos-active-fast-min2"]["native"]
    with pytest.raises(ConfigError):
        to_openconfig(parse("nxos", native.replace("feature lacp\n", "")), platform="nxos")
    fallback = CASES["eos-active-fast-min2"]["native"].replace(
        " port-channel min-links 2", " port-channel lacp fallback static"
    )
    with pytest.raises(ConfigError):
        to_openconfig(parse("eos", fallback), platform="eos")
    for mode in ("802.3ad", "active-backup"):
        text = CASES["vyos-8023ad"]["native"].replace("802.3ad", mode)
        if mode == "802.3ad":
            text += "set interfaces bonding bond0 hash-policy layer2+3\n"
        with pytest.raises(ConfigError):
            to_openconfig(parse("vyos", text), platform="vyos")
