"""Keep the role of each internal peer across native dialects and OpenConfig."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.openconfig import INSTANCES, _ordered, from_openconfig, to_openconfig

BASE = Path(__file__).resolve().parents[2]
EXAMPLE = BASE / "examples/iosxe-bgp-reflector.cfg"
EXPECTED = json.loads(EXAMPLE.with_suffix(".json").read_text())
CLIENT = "route-reflector-client"
TARGETS = ("ios", "iosxe", "iosxr", "nxos", "eos", "sonic", "vyos")
FIXTURES = {
    p: {
        r["id"].split("-interchange-")[1]: r["native"]
        for r in json.loads((BASE / f"fixtures/research/{p}.json").read_text())
        if r["id"].startswith(p + "-rr-interchange-")
    }
    for p in TARGETS
}


def neighbors(data):
    (instance,) = data[INSTANCES]["network-instance"]
    (protocol,) = instance["protocols"]["protocol"]
    return protocol["bgp"]["neighbors"]["neighbor"]


def export(p, raw):
    return to_openconfig(parse(p, raw), platform=p)


def test_example_has_two_ibgp_clients_and_no_family_role():
    assert export("iosxe", EXAMPLE.read_text()) == EXPECTED
    assert len(neighbors(EXPECTED)) == 2
    for n in neighbors(EXPECTED):
        assert n["config"]["peer-as"] == 64512
        assert n["route-reflector"] == {"config": {CLIENT: True}}
        (af,) = n["afi-safis"]["afi-safi"]
        assert af["config"] == {
            "afi-safi-name": "openconfig-bgp-types:IPV4_UNICAST",
            "enabled": True,
        }
        assert "route-reflector" not in af


@pytest.mark.parametrize("platform,case", [(p, k) for p, rows in FIXTURES.items() for k in rows])
def test_translation_preserves_role_for_every_family_and_peer(platform, case):
    raw = FIXTURES[platform][case]
    original = parse(platform, raw)
    before = deepcopy(original)
    model = to_openconfig(original, platform=platform)
    assert original == before
    peers = neighbors(model)
    assert len(peers) == 2
    if case == "disabled":
        assert peers[1]["route-reflector"]["config"][CLIENT] is False
    else:
        assert _ordered(model) == _ordered(export("iosxe", FIXTURES["iosxe"][case]))
        assert ("route-reflector" in peers[1]) == (case != "mixed")
    assert peers[0]["route-reflector"]["config"][CLIENT] is True
    if case == "dual":
        assert all(len(r["afi-safis"]["afi-safi"]) == 2 for r in peers)
    if case == "limit":
        assert peers[0]["afi-safis"]["afi-safi"][0]["ipv4-unicast"]["prefix-limit"]["config"] == {
            "max-prefixes": 407
        }
    snapshot = deepcopy(model)
    target = from_openconfig(model, platform=platform)
    output = translate(platform, target)
    assert model == snapshot
    assert parse(platform, output) == original
    assert _ordered(export(platform, output)) == _ordered(model)


@pytest.mark.parametrize("platform", TARGETS)
def test_partial_role_must_never_spread_to_another_family(platform):
    if platform == "eos":
        model = deepcopy(EXPECTED)
        af = neighbors(model)[0]["afi-safis"]["afi-safi"][0]
        af["config"]["afi-safi-name"] = af["afi-safi-name"] = "openconfig-bgp-types:IPV6_UNICAST"
        with pytest.raises(ConfigError):
            from_openconfig(model, platform=platform)
        return
    device = parse(platform, FIXTURES[platform]["dual"])
    bgp = device[ROOT]["routing"]["bgp"]
    if platform in {"ios", "iosxe"}:
        cfg = bgp["afi-safi"][1]["peer"][0]["config"]
    else:
        cfg = bgp["neighbor"][0]["neighbor-afi-safi"][1]["config"]
    del cfg["peer-controls"]
    # This asymmetry is legal on the source and cannot fit a single neighbor leaf.
    assert translate(platform, device)
    with pytest.raises(ConfigError, match="different reflector roles"):
        to_openconfig(device, platform=platform)


@pytest.mark.parametrize("platform", [None, "iosxe_sdwan"])
def test_managed_qualification_and_unspecified_target_stay_closed(platform):
    with pytest.raises(ConfigError):
        from_openconfig(EXPECTED, platform=platform)


@pytest.mark.parametrize(
    "change",
    [
        "external",
        "missing-role",
        "cluster",
        "string",
        "false",
        "state",
        "no-family",
        "disabled-family",
        "missing-as",
    ],
)
def test_role_requires_the_right_session_and_scope(change):
    data = deepcopy(EXPECTED)
    row = neighbors(data)[0]
    block = row["route-reflector"]
    if change == "external":
        row["config"]["peer-as"] = 64513
    elif change == "missing-role":
        block["config"] = {}
    elif change == "cluster":
        block["config"]["route-reflector-cluster-id"] = "192.0.2.8"
    elif change == "string":
        block["config"][CLIENT] = "true"
    elif change == "false":
        block["config"][CLIENT] = False
    elif change == "state":
        block["state"] = {CLIENT: True}
    elif change == "no-family":
        del row["afi-safis"]
    elif change == "disabled-family":
        row["afi-safis"]["afi-safi"][0]["config"]["enabled"] = False
    else:
        del row["config"]["peer-as"]
    with pytest.raises(ConfigError):
        from_openconfig(data, platform="iosxe")


def test_eos_neighbor_scope_without_activation_does_not_create_an_implicit_target_family():
    raw = "router bgp 64512\n neighbor 192.0.2.99 remote-as 64512\n neighbor 192.0.2.99 route-reflector-client\n!\n"
    model = export("eos", raw)
    assert "afi-safis" not in neighbors(model)[0]
    assert translate("eos", from_openconfig(model, platform="eos")) == raw
    for platform in set(TARGETS) - {"eos"}:
        with pytest.raises(ConfigError):
            from_openconfig(model, platform=platform)
