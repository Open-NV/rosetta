"""VyOS filter attachment, per-peer isolation and OpenConfig round trips."""

from copy import deepcopy
from pathlib import Path

import pytest

from lab.vyos.filter_review import preflight
from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.openconfig import INSTANCES, from_openconfig, to_openconfig
from opennv_rosetta.references import check_references
from opennv_rosetta.vyos_paths import require_valid

BASE = Path(__file__).resolve().parents[2]
NATIVE = (BASE / "lab/vyos/filter_review/candidate.set").read_text()
V4 = "set protocols bgp neighbor '192.0.2.102' address-family ipv4-unicast"
V6 = "set protocols bgp neighbor '2001:db8:1::2' address-family ipv6-unicast"
IN = V4 + " route-map import 'FROM-PARTNER'\n"
OUT = V4 + " route-map export 'TO-PARTNER'\n"


def export(text):
    return to_openconfig(parse("vyos", text), platform="vyos")


def neighbors(data):
    (table,) = data[INSTANCES]["network-instance"]
    (protocol,) = table["protocols"]["protocol"]
    return {p["neighbor-address"]: p for p in protocol["bgp"]["neighbors"]["neighbor"]}


def test_lab_plan_is_an_exact_reconstruction_of_both_examples():
    preflight.verify()
    model = parse("vyos", NATIVE)
    original = deepcopy(model)
    data = to_openconfig(model, platform="vyos")
    assert model == original
    assert not check_references(model)
    for target in ("vyos", "ios", "iosxe", "iosxe_sdwan", "nxos", "eos"):
        new = from_openconfig(data, platform=target)
        assert not check_references(new)
        text = translate(target, new)
        assert to_openconfig(parse(target, text), platform=target) == data
        if target == "vyos":
            require_valid(text)
            assert IN in text and OUT in text
            assert V4 + "\n" not in text
            assert V6 + " route-map import 'FROM-PARTNER-V6'" in text
            assert V6 + " route-map export 'TO-PARTNER-V6'" in text
    for target in ("iosxr", "sonic"):
        with pytest.raises(ConfigError):
            from_openconfig(data, platform=target)
    with pytest.raises(ConfigError):
        to_openconfig(model, platform="iosxe")


def test_explicit_family_parent_and_child_are_one_family():
    text = NATIVE + V4 + "\n" + V6 + "\n"
    assert export(text) == export(NATIVE)


def test_two_families_on_one_session_and_an_unfiltered_neighbor():
    text = NATIVE.replace(V6, V4.replace("ipv4-", "ipv6-"))
    text += V6 + "\n"
    data = export(text)
    peers = neighbors(data)
    scoped = peers["192.0.2.102"]["afi-safis"]["afi-safi"]
    assert len(scoped) == 2
    for af, suffix in zip(scoped, ["", "-V6"], strict=True):
        cfg = af["apply-policy"]["config"]
        assert cfg["import-policy"] == ["FROM-PARTNER" + suffix]
        assert cfg["export-policy"] == ["TO-PARTNER" + suffix]
        assert cfg["default-import-policy"] == cfg["default-export-policy"] == "REJECT_ROUTE"
    (other,) = peers["2001:db8:1::2"]["afi-safis"]["afi-safi"]
    assert "apply-policy" not in other
    assert export(translate("vyos", from_openconfig(data, platform="vyos"))) == data


def test_filtered_and_unfiltered_families_on_one_neighbor():
    text = NATIVE + V4.replace("ipv4-", "ipv6-") + "\n"
    data = export(text)
    model = from_openconfig(data, platform="vyos")[ROOT]
    peer = model["routing"]["bgp"]["neighbor"][0]
    assert [af["name"] for af in peer["neighbor-afi-safi"]] == ["ipv6-unicast"]
    assert len(model["vyos-bgp-policy"]["neighbor"][0]["vyos-af-policy"]) == 2
    assert export(translate("vyos", {ROOT: model})) == data


@pytest.mark.parametrize(
    "old,new",
    [
        (IN, ""),
        (OUT, ""),
        (IN, IN + IN),
        (IN, IN.replace("FROM-PARTNER", "FROM-PARTNER-V6")),
        (IN, IN.replace("FROM-PARTNER", "UNKNOWN")),
        (IN, IN.replace("route-map import 'FROM-PARTNER'", "prefix-list import 'PARTNER'")),
        (OUT, OUT + V4 + " prefix-list export 'LOCAL'\n"),
        (V4, V4.replace("192.0.2.102", "192.0.2.103")),
        (V4, V4.replace("192.0.2.102", "PEER-GROUP")),
        (IN, IN + "set protocols bgp neighbor 192.0.2.102 ttl-security hops 1\n"),
        (IN, IN + "set protocols bgp neighbor 192.0.2.102 graceful-restart enable\n"),
        (IN, IN + V4 + " maximum-prefix 25\n"),
        ("BLOCKED rule 10 action permit", "BLOCKED rule 10 action deny"),
        ("match ip address prefix-list PARTNER", "match ip address prefix-list MISSING"),
        ("match ip address prefix-list PARTNER", "set local-preference 200"),
    ],
)
def test_never_drop_an_unsupported_or_unresolved_binding(old, new):
    assert old in NATIVE
    with pytest.raises(ConfigError):
        export(NATIVE.replace(old, new))


@pytest.mark.parametrize(
    "error", ["one-way", "default", "additional", "family", "missing", "too-long"]
)
def test_openconfig_cannot_broaden_a_policy_on_import(error):
    data = export(NATIVE)
    (af,) = neighbors(data)["192.0.2.102"]["afi-safis"]["afi-safi"]
    cfg = af["apply-policy"]["config"]
    if error == "one-way":
        del cfg["export-policy"]
    elif error == "default":
        cfg["default-import-policy"] = "ACCEPT_ROUTE"
    elif error == "additional":
        cfg["import-policy"].append("TO-PARTNER")
    elif error == "family":
        cfg["import-policy"] = ["FROM-PARTNER-V6"]
    elif error == "too-long":
        cfg["import-policy"] = ["A" * 65]
    else:
        cfg["export-policy"] = ["UNDEFINED"]
    before = deepcopy(data)
    with pytest.raises(ConfigError):
        from_openconfig(data, platform="vyos")
    assert data == before
