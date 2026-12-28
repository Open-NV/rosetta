"""Fail-closed scope checks for the offline IOS XR mLACP topology checker."""

import json
from pathlib import Path

import pytest

from opennv_rosetta.xr_iccp_pair import check_xr_iccp_pair

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures/hardware/iosxr.json"
CASES = {row["id"]: row["native"] for row in json.loads(FIXTURE.read_text())}
LEFT = CASES["iosxr-iccp-attachment-1"]
RIGHT = CASES["iosxr-iccp-attachment-2"]


def assert_rejected(left, right, issue):
    result = check_xr_iccp_pair(left, right)
    assert not result.passed_pair_checks
    assert issue in result.issues


@pytest.mark.parametrize("side", ["left", "right"])
@pytest.mark.parametrize(
    "gateway",
    [
        "router hsrp\n interface Bundle-Ether10\n  address-family ipv4\n"
        "   hsrp 10 version 2\n    address 198.51.100.1\n",
        "router vrrp\n interface Bundle-Ether10\n  address-family ipv4 vrrp 10\n"
        "   address 198.51.100.1\n",
    ],
)
def test_gateway_service_is_outside_the_checked_topology(side, gateway):
    left, right = LEFT, RIGHT
    if side == "left":
        left += gateway
    else:
        right += gateway
    assert_rejected(left, right, f"{side}-unsupported-device-service")


@pytest.mark.parametrize("side", ["left", "right"])
def test_unmodeled_bundle_l3_service_is_rejected(side):
    left, right = LEFT, RIGHT
    changed = (left if side == "left" else right).replace(
        "interface Bundle-Ether10\n",
        "interface Bundle-Ether10\n ipv4 address 198.51.100.1 255.255.255.0\n",
    )
    if side == "left":
        left = changed
    else:
        right = changed
    assert_rejected(left, right, f"{side}-unsupported-bundle-service")


@pytest.mark.parametrize("side", ["left", "right"])
def test_unmodeled_member_service_is_rejected(side):
    left, right = LEFT, RIGHT
    changed = (left if side == "left" else right).replace(
        "interface TenGigE0/0/0/0\n bundle id 10 mode active\n",
        "interface TenGigE0/0/0/0\n bundle id 10 mode active\n"
        " ipv4 address 198.51.100.1 255.255.255.0\n",
    )
    if side == "left":
        left = changed
    else:
        right = changed
    assert_rejected(left, right, f"{side}-invalid-configuration")


@pytest.mark.parametrize("side", ["left", "right"])
def test_extra_unmodeled_interface_is_rejected(side):
    left, right = LEFT, RIGHT
    changed = (left if side == "left" else right) + (
        "interface Loopback10\n ipv4 address 198.51.100.10 255.255.255.255\n"
    )
    if side == "left":
        left = changed
    else:
        right = changed
    assert_rejected(left, right, f"{side}-unsupported-interface")


@pytest.mark.parametrize("side", ["left", "right"])
def test_extra_ldp_backbone_attachment_is_rejected(side):
    left, right = LEFT, RIGHT
    changed = (left if side == "left" else right).replace(
        "mpls ldp\n router-id 192.0.2.1\n interface TenGigE0/0/0/9\n",
        "mpls ldp\n router-id 192.0.2.1\n interface TenGigE0/0/0/9\n interface TenGigE0/0/0/0\n",
    )
    if side == "right":
        changed = RIGHT.replace(
            "mpls ldp\n router-id 192.0.2.2\n interface TenGigE0/0/0/9\n",
            "mpls ldp\n router-id 192.0.2.2\n interface TenGigE0/0/0/9\n"
            " interface TenGigE0/0/0/0\n",
        )
    if side == "left":
        left = changed
    else:
        right = changed
    assert_rejected(left, right, f"{side}-backbone-ldp-identity")


def test_second_iccp_group_and_second_backbone_are_rejected():
    extra_group = "redundancy iccp group 11\n mlacp node 3\n!\n"
    assert_rejected(LEFT + extra_group, RIGHT, "left-requires-one-iccp-group")
    extra_backbone = LEFT.replace(
        " backbone interface TenGigE0/0/0/9\n",
        " backbone interface TenGigE0/0/0/9\n backbone interface TenGigE0/0/0/8\n",
    )
    assert_rejected(extra_backbone, RIGHT, "left-requires-one-backbone")


@pytest.mark.parametrize("side", ["left", "right"])
def test_duplicate_bundle_mac_within_one_peer_is_rejected(side):
    extra = (
        "interface Bundle-Ether11\n mac-address 0200.0000.0010\n mlacp iccp-group 10\n"
        " mlacp port-priority 30\n bundle wait-while 100\n"
        " lacp switchover suppress-flaps 300\n no shutdown\n"
        "interface TenGigE0/0/0/1\n bundle id 11 mode active\n no shutdown\n"
    )
    left, right = LEFT, RIGHT
    if side == "left":
        left += extra
    else:
        right += extra
    assert_rejected(left, right, f"{side}-duplicate-mlacp-mac")


@pytest.mark.parametrize("side", ["left", "right"])
def test_bundle_mtu_must_match_between_peers(side):
    left, right = LEFT, RIGHT
    changed = (left if side == "left" else right).replace(
        "interface Bundle-Ether10\n", "interface Bundle-Ether10\n mtu 9000\n"
    )
    if side == "left":
        left = changed
    else:
        right = changed
    assert_rejected(left, right, "bundle-mtu-mismatch")


def test_backbone_mtu_and_optional_isolation_delay_must_be_symmetric():
    left = LEFT.replace(
        "interface TenGigE0/0/0/9\n ipv4 address",
        "interface TenGigE0/0/0/9\n mtu 9000\n ipv4 address",
    )
    assert_rejected(left, RIGHT, "backbone-mtu-mismatch")
    assert_rejected(
        LEFT.replace(" isolation recovery-delay 30\n", ""), RIGHT, "iccp-isolation-delay-mismatch"
    )


@pytest.mark.parametrize("side", ["left", "right"])
def test_bundle_minimum_active_bandwidth_must_match_when_explicit_on_one_peer(side):
    left, right = LEFT, RIGHT
    changed = (left if side == "left" else right).replace(
        "bundle wait-while 100\n",
        "bundle minimum-active bandwidth 1000000\n bundle wait-while 100\n",
    )
    if side == "left":
        left = changed
    else:
        right = changed
    assert_rejected(left, right, "bundle-minimum-active-bandwidth-mismatch")


def test_equal_bundle_minimum_active_bandwidth_is_accepted():
    left = LEFT.replace(
        "bundle wait-while 100\n",
        "bundle minimum-active bandwidth 1000000\n bundle wait-while 100\n",
    )
    right = RIGHT.replace(
        "bundle wait-while 100\n",
        "bundle minimum-active bandwidth 1000000\n bundle wait-while 100\n",
    )
    result = check_xr_iccp_pair(left, right)
    assert result.passed_pair_checks
    assert result.issues == ()


def test_multiple_complete_mlacp_bundles_are_supported():
    extra_left = (
        "interface Bundle-Ether11\n mac-address 0200.0000.0012\n mlacp iccp-group 10\n"
        " mlacp port-priority 30\n bundle wait-while 100\n"
        " lacp switchover suppress-flaps 300\n no shutdown\n"
        "interface TenGigE0/0/0/1\n bundle id 11 mode active\n no shutdown\n"
    )
    extra_right = extra_left.replace("priority 30", "priority 40")
    result = check_xr_iccp_pair(LEFT + extra_left, RIGHT + extra_right)
    assert result.passed_pair_checks
    assert not result.issues


def test_multiple_bundle_mac_and_service_mtu_mismatches_are_detected():
    extra = (
        "interface Bundle-Ether11\n mac-address 0200.0000.0012\n mlacp iccp-group 10\n"
        " mlacp port-priority 30\n bundle wait-while 100\n"
        " lacp switchover suppress-flaps 300\n no shutdown\n"
        "interface TenGigE0/0/0/1\n bundle id 11 mode active\n no shutdown\n"
    )
    right = RIGHT + extra.replace("0012", "0013")
    assert_rejected(LEFT + extra, right, "bundle-mac-mismatch")
    right = RIGHT + extra.replace(
        "no shutdown\ninterface TenGigE0/0/0/1", "mtu 9000\n no shutdown\ninterface TenGigE0/0/0/1"
    )
    assert_rejected(LEFT + extra, right, "bundle-mtu-mismatch")
