"""Verify that the VNI, not the position in the configuration, selects each remote list."""

from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.references import check_references

BASE = Path(__file__).resolve().parents[2] / "examples"
NX = (BASE / "nxos-vxlan-static.cfg").read_text()
EOS = (BASE / "eos-vxlan-static.cfg").read_text()


@pytest.mark.parametrize("state", ["shutdown", "no shutdown"])
def test_layer_two_static_tunnel_converts_in_both_directions(state):
    nx = NX.replace("no shutdown", state)
    eos = EOS.replace("no shutdown", state)
    for profile, source, target, expected in (("nxos", nx, "eos", eos), ("eos", eos, "nxos", nx)):
        model = parse(profile, source)
        original = deepcopy(model)
        assert not check_references(model)
        result = translate(target, model)
        assert result == expected
        assert model == original
        returned = parse(target, result)
        assert translate(profile, returned) == source
        assert check_device(target, result, readback=expected).candidate.issues == (
            "fabric-underlay-and-forwarding-review-required",
        )


def test_reordered_vnis_keep_their_own_peers():
    model = parse("nxos", NX)
    model[ROOT]["cisco-nve"]["nve-interface"][0]["member-vni"].reverse()
    assert translate("eos", model) == EOS
    model = parse("eos", EOS)
    model[ROOT]["eos-vxlan"]["vxlan-interface"][0]["vlan-flood"].reverse()
    assert translate("nxos", model) == NX


def test_vlan_specific_flood_list_replaces_the_eos_default():
    eos = EOS.replace(" vxlan vlan 120 flood vtep", " vxlan flood vtep")
    assert translate("nxos", parse("eos", eos)) == NX


def test_vni_range_and_same_depth_peer_commands_expand_independently():
    text = (
        NX[: NX.index(" member vni")]
        + """ member vni 10120-10121
  ingress-replication protocol static
  peer-ip 192.0.2.99
  peer-ip 192.0.2.102
 no shutdown
!
"""
    )
    model = parse("nxos", text.replace("vn-segment 10130", "vn-segment 10121"))
    rows = model[ROOT]["cisco-nve"]["nve-interface"][0]["member-vni"]
    assert [r["vni"] for r in rows] == [10120, 10121]
    assert rows[0]["peer-ip"] == rows[1]["peer-ip"] == ["192.0.2.99", "192.0.2.102"]
    assert parse("nxos", translate("nxos", model)) == model
    assert "vxlan vlan 130 vni 10121" in translate("eos", model)


@pytest.mark.parametrize(
    "bad", ["0", "100-99", "1-16777215", "16777216", "10120-10130", "10-11-12"]
)
def test_vni_range_rejects_invalid_or_overlapping_members(bad):
    with pytest.raises(ConfigError):
        parse("nxos", NX.replace("member vni 10120", "member vni " + bad))


@pytest.mark.parametrize("bad", ["224.0.0.1", "127.0.0.1", "0.0.0.0", "255.255.255.255", "0.0.1.2"])
def test_static_peer_requires_a_unicast_address(bad):
    with pytest.raises(ConfigError):
        parse("nxos", NX.replace("192.0.2.102", bad))


@pytest.mark.parametrize(
    "source,profile,target",
    [
        (NX.replace("member vni 10120", "member vni 10121"), "nxos", "eos"),
        (NX.replace("192.0.2.102", "192.0.2.20"), "nxos", "eos"),
        (NX.replace("192.0.2.20/32", "192.0.2.20/24"), "nxos", "eos"),
        (EOS.replace("4789", "4788"), "eos", "nxos"),
        (EOS.replace(" no shutdown\n", ""), "eos", "nxos"),
        (EOS.replace(" vxlan vlan 120 flood vtep 192.0.2.99 192.0.2.102\n", ""), "eos", "nxos"),
        (EOS + "interface Ethernet1\n no switchport\n!\n", "eos", "nxos"),
    ],
)
def test_refuse_lossy_or_incomplete_overlay_conversions(source, profile, target):
    model = parse(profile, source)
    with pytest.raises(ConfigError):
        translate(target, model)


def test_static_routes_need_no_bgp_but_an_evpn_member_still_requires_the_family():
    text = NX.replace(
        " source-interface Loopback20",
        " source-interface Loopback20\n host-reachability protocol bgp",
    )
    bgp = (
        "\n".join(
            line.replace("protocol static", "protocol bgp")
            for line in text.splitlines()
            if "peer-ip" not in line
        )
        + "\n"
    )
    model = parse("nxos", bgp)
    assert "nve-bgp-evpn" in {issue.code for issue in check_references(model)}
    with pytest.raises(ConfigError):
        translate("eos", model)


@pytest.mark.parametrize("source,profile,target", [(NX, "nxos", "eos"), (EOS, "eos", "nxos")])
def test_empty_interfaces_are_reported_as_incomplete_input(source, profile, target):
    model = parse(profile, source)
    model[ROOT]["interfaces"] = {}
    with pytest.raises(ConfigError, match="source loopback"):
        translate(target, model)
