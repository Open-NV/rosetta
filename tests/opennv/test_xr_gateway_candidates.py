import pytest

from opennv_rosetta import ConfigError, merge, parse, translate
from opennv_rosetta.model import ROOT

HSRP_BUNDLE = """interface Bundle-Ether10
 ipv4 address 192.0.2.2/24
interface Bundle-Ether11
 ipv4 address 198.51.100.2/29
router hsrp
 interface Bundle-Ether10
  address-family ipv4
   hsrp 20 version 2
    address 192.0.2.1
    priority 130
    preempt delay 30
    track Bundle-Ether11 30
"""

VRRP_BUNDLE_SUBINTERFACE = """interface Bundle-Ether10.100
 ipv4 address 192.0.2.3/24
interface GigabitEthernet0/0/0/1
 ipv4 address 198.51.100.3/29
router vrrp
 interface Bundle-Ether 10.100
  address-family ipv4 vrrp 20 version 3
   address 192.0.2.1
   priority 110
   preempt delay 30
   track interface GigabitEthernet 0/0/0/1 30
"""


@pytest.mark.parametrize("native", [HSRP_BUNDLE, VRRP_BUNDLE_SUBINTERFACE])
def test_xr_bundle_gateway_candidates_parse_translate_and_merge(native):
    candidate = parse("iosxr", native)
    rendered = translate("iosxr", candidate)
    assert parse("iosxr", rendered) == candidate

    gateway = candidate[ROOT]["routing"]["xr-gateway"][0]
    assert gateway["interface"].startswith("Bundle-Ether")
    assert gateway["xr-track"][0]["interface"]

    running = parse("iosxr", "hostname LAB-XR\n")
    combined = merge(candidate, running)
    assert parse("iosxr", translate("iosxr", combined)) == combined


@pytest.mark.parametrize(
    "interface",
    ["Bundle-Ether", "Bundle-Ether-1", "Bundle-Ether1/2", "Bundle-Ether1.2.3"],
)
def test_xr_gateway_rejects_unsupported_bundle_interface_shapes(interface):
    native = f"""router hsrp
 interface {interface}
  address-family ipv4
   hsrp 20 version 2
    address 192.0.2.1
"""
    with pytest.raises(ConfigError):
        parse("iosxr", native)


@pytest.mark.parametrize("proto", ["hsrp", "vrrp"])
@pytest.mark.parametrize("media", ["physical", "bundle"])
def test_documented_gateway_pairs_use_distinct_hosts_and_effective_decrements(proto, media):
    import json
    from ipaddress import IPv4Address, IPv4Interface
    from pathlib import Path

    from opennv_rosetta.references import check_references

    records = json.loads((Path(__file__).parents[2] / "fixtures/research/iosxr.json").read_text())
    examples = {r["id"]: r["native"] for r in records}
    peers = []
    for side in ("a", "b"):
        raw = examples[f"iosxr-gw-candidate-{proto}-{media}-{side}"]
        model = parse("iosxr", raw)
        assert not check_references(model)
        assert parse("iosxr", translate("iosxr", model)) == model
        gateway = model[ROOT]["routing"]["xr-gateway"][0]
        (track,) = gateway["xr-track"]
        ports = {row["name"]: row["config"] for row in model[ROOT]["interfaces"]["interface"]}
        assert all(row.get("enabled") is True for row in ports.values())
        lan, wan = (
            IPv4Interface(ports[port]["address"][0])
            for port in (gateway["interface"], track["interface"])
        )
        for host in (lan, wan):
            assert host.ip not in (host.network.network_address, host.network.broadcast_address)
        vip = IPv4Address(gateway["address"])
        assert vip in lan.network and vip != lan.ip
        assert track["interface"] != gateway["interface"]
        peers.append((gateway["priority"], track["decrement"], vip, lan, wan))
    a, b = peers
    assert a[0] > b[0] > a[0] - a[1]
    assert a[2] == b[2]
    for index in [3, 4]:
        assert a[index].network == b[index].network and a[index].ip != b[index].ip


def test_gateway_and_tracking_targets_have_independent_reference_checks():
    from opennv_rosetta.references import check_references

    model = parse("iosxr", "router hsrp" + HSRP_BUNDLE.split("router hsrp")[1])
    assert {i.code for i in check_references(model)} == {
        "xr-gateway-interface",
        "xr-gateway-track-interface",
    }


@pytest.mark.parametrize(
    "port", ["Bundle-Ether0", "Bundle-Ether01", "Bundle-Ether65536", "Bundle-Ether1.01"]
)
def test_gateway_bundle_ids_are_canonical_even_in_references(port):
    for name in ("Bundle-Ether10", "Bundle-Ether11"):
        source = "router hsrp" + HSRP_BUNDLE.split("router hsrp")[1]
        with pytest.raises(ConfigError):
            parse("iosxr", source.replace(name, port))
