"""Check that route options and routing table boundaries are never silently discarded."""

import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.cli import main
from opennv_rosetta.openconfig import INSTANCES, _check_schema, from_openconfig, to_openconfig

BASE = Path(__file__).resolve().parents[2]
SONIC = BASE / "examples/sonic-static.json"
EOS = BASE / "examples/eos-static.cfg"


def example():
    return to_openconfig(parse("sonic", SONIC.read_text()), platform="sonic")


def protocol(data, name="default"):
    table = next(t for t in data[INSTANCES]["network-instance"] if t["name"] == name)
    return table["protocols"]["protocol"][0]


def test_route_key_order_and_opaque_indices_carry_no_routing_semantics():
    data = example()
    data[INSTANCES]["network-instance"].reverse()
    rows = protocol(data)["static-routes"]["static"]
    rows.reverse()
    for row in rows:
        hops = row["next-hops"]["next-hop"]
        hops.reverse()
        for i, hop in enumerate(hops):
            hop["index"] = hop["config"]["index"] = str(i)
    before = deepcopy(data)
    model = from_openconfig(data, platform="eos")
    assert data == before
    assert sorted(translate("eos", model).splitlines()) == sorted(EOS.read_text().splitlines())


@pytest.mark.parametrize(
    "fault",
    [
        "state",
        "protocol",
        "name",
        "type",
        "index",
        "extra",
        "metric",
        "recursive-off",
        "implicit",
        "link-local",
        "duplicate",
        "no-paths",
        "wrong-family",
        "prefix",
        "vrf-type",
        "two-protocols",
        "tag",
        "drop",
        "duplicate-index",
    ],
)
def test_missing_or_unportable_values_stop_the_conversion(fault):
    data = example()
    proto = protocol(data)
    route = proto["static-routes"]["static"][0]
    paths = route["next-hops"]["next-hop"]
    hop = paths[0]
    cfg = hop["config"]
    if fault == "state":
        route["state"] = {"prefix": route["prefix"]}
    elif fault == "protocol":
        proto["identifier"] = proto["config"]["identifier"] = "openconfig-policy-types:BGP"
        with pytest.raises(ConfigError):
            _check_schema(data)
    elif fault == "name":
        proto["name"] = proto["config"]["name"] = "customer"
    elif fault == "type":
        cfg["recurse"] = "true"
    elif fault == "index":
        cfg["index"] = "other"
    elif fault == "extra":
        proto["config"]["enabled"] = False
    elif fault == "metric":
        cfg["metric"] = 180
    elif fault == "recursive-off":
        cfg["recurse"] = False
    elif fault == "implicit":
        del cfg["recurse"]
    elif fault == "link-local":
        route["prefix"] = route["config"]["prefix"] = "2001:db8:aa::/64"
        cfg["next-hop"] = "fe80::1"
        paths.pop()
    elif fault == "duplicate":
        paths[1]["config"]["next-hop"] = cfg["next-hop"]
    elif fault == "no-paths":
        paths.clear()
    elif fault == "wrong-family":
        cfg["next-hop"] = "2001:db8::1"
    elif fault == "prefix":
        route["config"]["prefix"] = "198.51.100.0/24"
    elif fault == "vrf-type":
        table = next(t for t in data[INSTANCES]["network-instance"] if t["name"] == "VrfRED")
        table["config"]["type"] = "openconfig-network-instance-types:DEFAULT_INSTANCE"
    elif fault == "two-protocols":
        another = deepcopy(proto)
        another["name"] = another["config"]["name"] = "other"
        for table in data[INSTANCES]["network-instance"]:
            if table["name"] == "default":
                table["protocols"]["protocol"].append(another)
    elif fault == "tag":
        route["config"]["set-tag"] = 101
    elif fault == "drop":
        cfg["next-hop"] = "openconfig-local-routing:DROP"
    elif fault == "duplicate-index":
        paths[1]["index"] = paths[1]["config"]["index"] = hop["index"]
    with pytest.raises(ConfigError):
        from_openconfig(data, platform="eos")


@pytest.mark.parametrize(
    "platform,native",
    [
        ("iosxe", "ip route 203.0.113.0 255.255.255.0 192.0.2.1 200"),
        ("ios", "ip route 203.0.113.0 255.255.255.0 192.0.2.1 track 10"),
        ("iosxe", "ip route vrf Missing 203.0.113.0 255.255.255.0 192.0.2.1"),
        (
            "iosxe",
            "vrf definition RED\n rd 64512:1\n!\nip route vrf RED 203.0.113.0 255.255.255.0 192.0.2.1",
        ),
        ("eos", "ip route 203.0.113.0/24 192.0.2.1 track bfd"),
        ("eos", "ip route 203.0.113.0/24 Null0"),
        ("nxos", "vrf context management\n ip route 0.0.0.0/0 192.0.2.1"),
        ("vyos", "set protocols static route 203.0.113.0/24 blackhole"),
        ("vyos", "set protocols static route 203.0.113.0/24 reject"),
        ("sonic", '{"STATIC_ROUTE":{"203.0.113.0/24":{"nexthop":"192.0.2.1","tag":"10"}}}'),
    ],
)
def test_native_route_options_need_an_exact_mapping(platform, native):
    model = parse(platform, native)
    with pytest.raises(ConfigError):
        to_openconfig(model, platform=platform)


def test_switch_vlans_and_routes_share_one_default_table():
    raw = "vlan 20\n name SALES\n!\nip route 203.0.113.0/24 192.0.2.1\n"
    source = parse("eos", raw)
    data = to_openconfig(source, platform="eos")
    (table,) = data[INSTANCES]["network-instance"]
    assert set(table) == {"name", "config", "protocols", "vlans"}
    assert from_openconfig(data, platform="eos") == source


@pytest.mark.parametrize(
    "tables", [{}, {"VrfRED": True}, {"Other": 101}, {"VrfRED": 0}, {"VrfRED": 2**32}]
)
def test_invalid_table_number_or_vrf_name(tables):
    with pytest.raises(ConfigError):
        from_openconfig(example(), platform="vyos", vrf_tables=tables)


def test_table_and_vpn_scope():
    data = example()
    with pytest.raises(ConfigError):
        from_openconfig(data, platform="iosxe_sdwan")
    with pytest.raises(ConfigError):
        from_openconfig(data, platform="iosxe", vrf_tables={"VrfRED": 101})
    with pytest.raises(ConfigError, match="vrf-table"):
        from_openconfig(data, platform="vyos")
    model = from_openconfig(data, platform="vyos", vrf_tables={"VrfRED": 101})
    before = deepcopy(model)
    assert model[ROOT]["network-instances"]["network-instance"][0]["config"]["table"] == 101
    with pytest.raises(ConfigError):
        to_openconfig(model, platform="vyos")
    with pytest.raises(ConfigError):
        to_openconfig(model, platform="vyos", vrf_tables={"VrfRED": 102})
    assert to_openconfig(model, platform="vyos", vrf_tables={"VrfRED": 101}) == data
    assert model == before


def test_cli_sonic_to_eos_and_vyos_with_explicit_table(tmp_path, monkeypatch, capsys):
    def run(*args):
        monkeypatch.setattr(sys, "argv", ["rosetta", *map(str, args)])
        main()
        return capsys.readouterr().out

    document = tmp_path / "routes.json"
    document.write_text(run("parse", "sonic", SONIC, "--openconfig"))
    assert run("translate", "eos", document, "--openconfig") == EOS.read_text()
    vyos = tmp_path / "routes.set"
    args = ["--openconfig", "--vrf-table", "VrfRED=101"]
    vyos.write_text(run("translate", "vyos", document, *args))
    assert json.loads(run("parse", "vyos", vyos, *args)) == json.loads(document.read_text())
    for bad in (
        [],
        ["--openconfig"],
        [*args, "--vrf-table", "VrfRED=102"],
        ["--vrf-table", "VrfRED=101"],
        ["--openconfig", "--vrf-table", "VrfRED=001"],
    ):
        with pytest.raises(SystemExit):
            run("translate", "vyos", document, *bad)
        assert not capsys.readouterr().out


@pytest.mark.parametrize("folder", ["mgmt", "mgmt/trial-2"])
def test_saved_vyos_port_and_both_routes_stay_in_mgmt_across_xr(folder):
    # Project only the VRF, membership, both addresses and both route commands.
    lines = (
        (BASE / "fixtures/captures/vyos" / folder / "running-readback.set").read_text().splitlines()
    )
    selected = [
        cmd
        for cmd in lines
        if cmd.startswith(
            (
                "set vrf name MGMT ",
                "set interfaces ethernet eth0 vrf ",
                "set interfaces ethernet eth0 address ",
            )
        )
    ]
    assert len(selected) == 6
    candidate = parse("vyos", "\n".join(selected))
    data = to_openconfig(candidate, platform="vyos", vrf_tables={"MGMT": 1001})
    (vrf,) = data[INSTANCES]["network-instance"]
    assert vrf["name"] == "MGMT"
    assert vrf["interfaces"]["interface"][0]["config"]["interface"] == "eth0"
    port = "GigabitEthernet0/0/0/0"
    xr = from_openconfig(data, platform="iosxr", interface_map={"eth0": port})
    output = translate("iosxr", xr)
    assert (
        "router static\n vrf MGMT\n  address-family ipv4 unicast\n   203.0.113.0/24 192.0.2.2"
        in output
    )
    assert "  address-family ipv6 unicast\n   2001:db8:200::/64 2001:db8:100::2" in output
    restored = to_openconfig(parse("iosxr", output), platform="iosxr")
    assert (
        from_openconfig(
            restored, platform="vyos", interface_map={port: "eth0"}, vrf_tables={"MGMT": 1001}
        )
        == candidate
    )


@pytest.mark.parametrize(
    "source,path,starts",
    [
        ("vyos", "vyos/running-readback.set", "set protocols static "),
        ("eos", "eos/rip-static/trial-4/selected-24.cfg", "ip route "),
        ("eos", "eos/rip-static/trial-4/selected-25.cfg", "ip route "),
    ],
)
def test_saved_global_address_routes_round_trip_through_config_db(source, path, starts):
    raw = (BASE / "fixtures/captures" / path).read_text()
    rows = [cmd for cmd in raw.splitlines() if cmd.startswith(starts)]
    assert len(rows) == (2 if source == "vyos" else 1)
    model = parse(source, "\n".join(rows))
    oc = to_openconfig(model, platform=source)
    db = translate("sonic", from_openconfig(oc, platform="sonic"))
    assert parse("sonic", db) == model
    assert to_openconfig(parse("sonic", db), platform="sonic") == oc


def test_sonic_stored_interface_cannot_be_lost_in_an_ip_only_route():
    sample = json.loads((BASE / "fixtures/captures/sonic/sonic-static-route.json").read_text())
    native = sample["sanitized_readback_config"]
    assert native["STATIC_ROUTE"]["192.0.2.0/24"]["ifname"] == "Ethernet8"
    model = parse("sonic", json.dumps(native))
    with pytest.raises(ConfigError, match="static route options"):
        to_openconfig(model, platform="sonic")
