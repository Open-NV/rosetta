"""Check isolation and reciprocal route-target policy between EOS EVPN peers."""

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta.cli import main
from opennv_rosetta.peer_check import check_evpn_pair

ROOT = Path(__file__).resolve().parents[2]
LEFT = (ROOT / "examples/eos-evpn-tenants.cfg").read_text()
RIGHT = (ROOT / "examples/eos-evpn-peer.cfg").read_text()


def test_matching_reciprocal_policies_pass_and_vlan_ids_may_differ():
    assert check_evpn_pair(LEFT, RIGHT).passed_pair_checks
    renumbered = RIGHT.replace("vlan 120", "vlan 220")
    assert check_evpn_pair(LEFT, renumbered).passed_pair_checks


@pytest.mark.parametrize(
    "right",
    [
        RIGHT.replace("route-target import 64512:20120", "route-target export 64512:20120").replace(
            "route-target export 64512:10120", "route-target import 64512:10120"
        ),
        RIGHT.replace("  redistribute learned\n", "", 1),
        RIGHT.replace("vxlan vlan 120 vni 10120", "vxlan vlan 120 vni 10121"),
        RIGHT.replace("rd 192.0.2.21:120", "rd 192.0.2.20:120"),
        RIGHT.replace("vxlan udp-port 4789", "vxlan udp-port 4790"),
        RIGHT.replace("interface Loopback20\n", "interface Loopback20\n shutdown\n"),
    ],
)
def test_policy_drift_or_missing_prerequisite_fails(right):
    result = check_evpn_pair(LEFT, right)
    assert not result.passed_pair_checks
    assert result.issues


def test_explicit_direct_evpn_neighbor_as_must_match_the_other_switch():
    right = RIGHT.replace("remote-as 64512", "remote-as 64513")
    assert "right-evpn-peer-as-mismatch" in check_evpn_pair(LEFT, right).issues
    assert "left-evpn-peer-as-mismatch" in check_evpn_pair(right, LEFT).issues


def test_an_intermediate_peer_requires_review_instead_of_comparing_leaf_as_numbers():
    right = RIGHT.replace("192.0.2.101", "192.0.2.107").replace(
        "remote-as 64512", "remote-as 64513"
    )
    left = LEFT.replace("192.0.2.102", "192.0.2.107").replace("remote-as 64512", "remote-as 64513")
    result = check_evpn_pair(left, right)
    assert result.passed_pair_checks
    assert "evpn-intermediate-peer-routing-review-required" in result.reviews


def test_additional_import_is_unsafe_even_when_the_intended_routes_still_match():
    right = RIGHT.replace(
        "  route-target import 64512:20120",
        "  route-target import 64512:20120\n  route-target import 64512:20130",
    )
    assert check_evpn_pair(LEFT, right).issues == ("left-to-right-cross-vni-import",)
    assert check_evpn_pair(right, LEFT).issues == ("right-to-left-cross-vni-import",)


def test_extended_communities_are_needed_for_route_targets():
    right = RIGHT.replace(" send-community", " send-community standard")
    assert "right-evpn-extended-communities-excluded" in check_evpn_pair(LEFT, right).issues


def test_shared_targets_and_implicit_port_review():
    def shared(config):
        for vlan in (120, 130):
            config = config.replace(
                f"route-target export 64512:20{vlan}", f"route-target both 64512:10{vlan}"
            ).replace(f"route-target import 64512:20{vlan}", f"route-target both 64512:10{vlan}")
            config = config.replace(f"  route-target import 64512:10{vlan}\n", "").replace(
                f"  route-target export 64512:10{vlan}\n", ""
            )
        return config

    result = check_evpn_pair(shared(LEFT), shared(RIGHT).replace(" vxlan udp-port 4789\n", ""))
    assert result.passed_pair_checks
    assert "evpn-default-udp-port-review-required" in result.reviews


def test_missing_evpn_activation_fails():
    right = RIGHT.replace(" address-family evpn\n  neighbor 192.0.2.101 activate\n", "")
    result = check_evpn_pair(LEFT, right)
    assert not result.passed_pair_checks
    assert "right-no-active-evpn-neighbor" in result.issues


def test_cli_emits_redacted_pair_report(tmp_path, monkeypatch, capsys):
    left = tmp_path / "left.cfg"
    right = tmp_path / "right.cfg"
    left.write_text(LEFT)
    right.write_text(RIGHT)
    monkeypatch.setattr(sys, "argv", ["rosetta", "check-evpn-pair", str(left), str(right)])
    main()
    report = capsys.readouterr().out
    assert json.loads(report)["passed_pair_checks"] is True
    for secret in (
        "192.0.2.20",
        "192.0.2.21",
        "192.0.2.101",
        "192.0.2.102",
        "64512:10120",
        "64512:20120",
    ):
        assert secret not in report

    right.write_text(
        RIGHT.replace("route-target export 64512:10120", "route-target export 64512:10121")
    )
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 1
    report = capsys.readouterr().out
    assert json.loads(report)["passed_pair_checks"] is False
    for secret in (
        "192.0.2.20",
        "192.0.2.21",
        "192.0.2.101",
        "192.0.2.102",
        "64512:10120",
        "64512:10121",
        "64512:20120",
    ):
        assert secret not in report

    right.write_text(RIGHT + "unsupported-command PRIVATE-VALUE\n")
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2
    output = capsys.readouterr()
    assert "PRIVATE-VALUE" not in output.err + output.out
    assert "Cannot read or validate a device input" in output.err
