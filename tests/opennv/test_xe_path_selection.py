"""A route count, an SD-WAN flow key and a transport selector have different scopes."""

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.device_check import check_device
from opennv_rosetta.model import merge, validate


@pytest.mark.parametrize("count", [1, 2, 4, 8, 16])
@pytest.mark.parametrize("vrf", ["", " vrf RED"])
def test_xe_ospf_limit_remains_in_process(count, vrf):
    native = f"router ospf 23{vrf}\n maximum-paths {count}\n router-id 192.0.2.23\n!\nrouter ospf 42\n maximum-paths 2\n"
    model = parse("iosxe", native)
    first, second = model[ROOT]["routing"]["ospfv2-process"]
    assert first["iosxe-maximum-paths"] == count and first["router-id"] == "192.0.2.23"
    assert first.get("vrf") == ("RED" if vrf else None)
    assert second == {"id": "42", "iosxe-maximum-paths": 2}
    assert parse("iosxe", translate("iosxe", model)) == model
    assert (
        "iosxe-ospf-platform-path-limit-review-required"
        in check_device("iosxe", native).candidate.issues
    )
    for target in ("ios", "iosxe_sdwan", "iosxr", "nxos", "eos", "sonic", "vyos"):
        with pytest.raises(ConfigError):
            translate(target, model)


@pytest.mark.parametrize(
    "setting", ["0", "17", "32", "999999", "1 paths", "01", "1\n maximum-paths 8"]
)
def test_bad_ospf_limits(setting):
    with pytest.raises(ConfigError):
        parse("iosxe", "router ospf 1\n maximum-paths " + setting)


def test_ospf_limit_merge_keeps_router_id_and_profile():
    source = parse("iosxe", "router ospf 700\n router-id 192.0.2.1\n maximum-paths 2")
    delta = parse("iosxe", "router ospf 700\n maximum-paths 4")
    updated = merge(delta, source)
    assert "router-id 192.0.2.1\n maximum-paths 4" in translate("iosxe", updated)
    delta[ROOT]["routing"]["ospfv2-process"][0]["iosxe-maximum-paths"] = 17
    with pytest.raises(ConfigError):
        validate(delta)


@pytest.mark.parametrize("mode", ["ip-and-ports", "src-ip-only", "src-dst-ip"])
@pytest.mark.parametrize(("family", "leaf"), [("ip", "ipv4-algorithm"), ("ipv6", "ipv6-algorithm")])
@pytest.mark.parametrize("transport", [False, True])
def test_managed_family_key_independent_of_transport_hash(mode, family, leaf, transport):
    prefix = "port-channel load-balance-hash-algo sdwan\n" if transport else ""
    text = f"{prefix}sdwan\n {family} load-sharing algorithm {mode}\n"
    model = parse("iosxe_sdwan", text)
    expected = {leaf: mode}
    if transport:
        expected["port-channel-hash"] = "sdwan"
    assert model[ROOT] == {"sd-wan": expected}
    assert parse("iosxe_sdwan", translate("iosxe_sdwan", model)) == model
    assert (
        "sdwan-load-sharing-release-and-path-review-required"
        in check_device("iosxe_sdwan", text).candidate.issues
    )
    with pytest.raises(ConfigError):
        translate("iosxe", model)
    with pytest.raises(ConfigError):
        parse("iosxe", text)


def test_family_keys_and_omp_keep_their_own_values():
    text = "sdwan\n ipv6 load-sharing algorithm src-ip-only\n ip load-sharing algorithm ip-and-ports\n omp\n  no shutdown"
    model = parse("iosxe_sdwan", text)
    assert model[ROOT]["sd-wan"] == {
        "ipv4-algorithm": "ip-and-ports",
        "ipv6-algorithm": "src-ip-only",
        "omp": {"enabled": True},
    }
    assert parse("iosxe_sdwan", translate("iosxe_sdwan", model)) == model
    model[ROOT]["sd-wan"]["ipv6-algorithm"] = "layer4"
    with pytest.raises(ConfigError):
        validate(model)


@pytest.mark.parametrize(
    "bad",
    [
        "ip load-sharing algorithm src-ip-only",
        "sdwan\n ip load-sharing algorithm ip-and-ports\n ip load-sharing algorithm src-ip-only",
        "sdwan\n omp\n  ip load-sharing algorithm src-dst-ip",
        "sdwan\n ecmp-hash-key layer4",
        "sdwan\n port-channel load-balance-hash-algo sdwan",
        "port-channel load-balance-hash-algo sdwan\nport-channel load-balance-hash-algo sdwan",
        "port-channel load-balance-hash-algo sdwan\n ipv6 load-sharing algorithm ip-and-ports",
        "sdwan\n ipv6 load-sharing algorithm universal",
    ],
)
def test_unsupported_managed_syntax_or_scope(bad):
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", bad)
