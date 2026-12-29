"""Bounded EOS RSVP MVPN and multi-domain EVPN DCI projection tests."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.eos_interconnect import Projection, render, validate
from opennv_rosetta.native import inspect

ROOT = Path(__file__).parents[2]


def project(native):
    projection = Projection("eos")
    statements = inspect("eos", native).statements
    projection.prepare(statements)
    residual = [s.command for s in statements if not projection.consume(s)]
    return projection.data(), residual


def without_separators(text):
    return "\n".join(line for line in text.splitlines() if line.strip() != "!") + "\n"


@pytest.mark.parametrize("case_id", ["eos-mvpn-rsvp-p2mp", "eos-dci-multidomain-vrf"])
def test_research_examples_are_fully_consumed_and_round_trip(case_id):
    cases = json.loads((ROOT / "fixtures/research/eos.json").read_text())
    native = next(row["native"] for row in cases if row["id"] == case_id)
    data, residual = project(native)
    assert residual == []
    if case_id == "eos-dci-multidomain-vrf":
        assert set(data["evpn-dci"]) == {"bgp-as", "domain-identifier", "dci-neighbor", "dci-vrf"}
        assert set(data["evpn-dci"]["dci-vrf"][0]) == {
            "name",
            "rd",
            "remote-rd",
            "dci-route-target",
        }
    assert without_separators(render("eos", data)) == without_separators(native)


def test_reused_domain_identifiers_do_not_distinguish_remote_routes():
    rows = json.loads((ROOT / "fixtures/research/eos.json").read_text())
    native = next(row["native"] for row in rows if row["id"] == "eos-dci-multidomain-vrf")
    with pytest.raises(ConfigError, match="Duplicate EOS EVPN domain identifier"):
        project(
            native.replace("domain identifier 64513:1 remote", "domain identifier 64512:1 remote")
        )


def test_mvpn_peer_and_profile_variation_round_trips():
    native = """mpls rsvp
   p2mp
router traffic-engineering
   rsvp
      tree TREE-A dynamic
      tunnel profile PROFILE-A p2mp
         tree TREE-A
router bgp 64520
   neighbor 192.0.2.4 remote-as 64521
   neighbor 192.0.2.4 update-source Loopback0
   neighbor 192.0.2.4 send-community extended
   address-family mvpn-ipv4
      neighbor 192.0.2.4 activate
      neighbor default encapsulation mpls protocol rsvp p2mp
   address-family vpn-ipv4
      neighbor 192.0.2.4 activate
   vrf TENANT-A
      rd 64520:40
      route-target import vpn-ipv4 64520:40
      route-target export vpn-ipv4 64520:40
      network 198.51.100.0/25
      mvpn-ipv4
         rsvp p2mp tunnel profile PROFILE-A
"""
    data, residual = project(native)
    assert not residual
    assert data["vpn-multicast"]["peer"][0]["remote-as"] == 64521
    assert without_separators(render("eos", data)) == without_separators(native)


def test_mvpn_rejects_missing_p2mp_profile_binding_and_bad_peer_activation():
    cases = json.loads((ROOT / "fixtures/research/eos.json").read_text())
    native = next(row["native"] for row in cases if row["id"] == "eos-mvpn-rsvp-p2mp")
    with pytest.raises(ConfigError):
        project(native.replace("         tree LAB-MVPN-TREE\n", ""))
    with pytest.raises(ConfigError):
        project(native.replace("      neighbor 192.0.2.2 activate\n", "", 1))


def test_dci_rejects_missing_remote_rd_and_domain_route_target():
    rows = json.loads((ROOT / "fixtures/research/eos.json").read_text())
    native = next(row["native"] for row in rows if row["id"] == "eos-dci-multidomain-vrf")
    for changed in (
        native.replace("      rd evpn domain remote 192.0.2.2:1010\n", ""),
        native.replace("         route-target export evpn domain remote 64513:1000\n", ""),
    ):
        with pytest.raises(ConfigError):
            project(changed)


@pytest.mark.parametrize(
    "bad",
    ["203.0.113.999", "239.1.1.1", "192.0.2.2"],
)
def test_mvpn_data_validation_is_bounded(bad):
    rows = json.loads((ROOT / "fixtures/research/eos.json").read_text())
    native = next(row["native"] for row in rows if row["id"] == "eos-mvpn-rsvp-p2mp")
    data, _ = project(native)
    if bad == "192.0.2.2":
        data["vpn-multicast"]["peer"][0]["mvpn-active"] = False
    else:
        data["vpn-multicast"]["peer"][0]["address"] = bad
    with pytest.raises(ConfigError):
        validate(data)


def test_empty_projection_is_none():
    assert project("") == (None, [])


def test_unmarked_bgp_and_rsvp_configuration_remains_unclaimed():
    native = """mpls rsvp
   bandwidth 100
router traffic-engineering
   rsvp
      tree ORDINARY dynamic
router bgp 64512
   router-id 192.0.2.1
   address-family evpn
      neighbor PEERS activate
"""
    data, residual = project(native)
    assert data is None
    assert residual == [
        "mpls rsvp",
        "bandwidth 100",
        "router traffic-engineering",
        "rsvp",
        "tree ORDINARY dynamic",
        "router bgp 64512",
        "router-id 192.0.2.1",
        "address-family evpn",
        "neighbor PEERS activate",
    ]


def test_selected_interconnect_rejects_unsupported_command_in_its_bgp_instance():
    rows = json.loads((ROOT / "fixtures/research/eos.json").read_text())
    native = next(row["native"] for row in rows if row["id"] == "eos-dci-multidomain-vrf")
    native = native.replace("router bgp 64512\n", "router bgp 64512\n   router-id 192.0.2.1\n", 1)
    with pytest.raises(ConfigError):
        project(native)


@pytest.mark.parametrize(
    "compound",
    ["65535:4294967295", "65536:65535", "4294967295:65535", "192.0.2.1:65535"],
)
def test_valid_rd_rt_administrator_width_forms(compound):
    from opennv_rosetta.eos_interconnect import _rd

    assert _rd(compound) == compound


@pytest.mark.parametrize(
    "compound",
    ["65535:4294967296", "65536:65536", "4294967296:1", "192.0.2.1:65536", "192.0.2.999:1"],
)
def test_invalid_rd_rt_administrator_width_forms_reject(compound):
    from opennv_rosetta.eos_interconnect import _rd

    with pytest.raises(ConfigError):
        _rd(compound)
