"""Offline pair checks for managed Catalyst SD-WAN firewall HA intent."""

from dataclasses import FrozenInstanceError

import pytest

from opennv_rosetta.managed_ha_pair import check_managed_ha_pair

LEFT = """redundancy
 application redundancy
  group 1
   control GigabitEthernet6 protocol 1
   data GigabitEthernet6
   asymmetric-routing interface GigabitEthernet6
   asymmetric-routing always-divert enable
   track 950 ha-wan-tracker
   vpn 3
   track-enable 32763
   init-role active
   path-optimization
vrf definition 3
 address-family ipv4
 exit-address-family
!
vrf definition 4
 address-family ipv4
 exit-address-family
!
interface GigabitEthernet6
 no shutdown
interface GigabitEthernet7
 no shutdown
 redundancy rii 350
"""
RIGHT = LEFT.replace("init-role active", "init-role standby")


def two_group_pair():
    second = """  group 2
   control GigabitEthernet6 protocol 1
   data GigabitEthernet6
   asymmetric-routing interface GigabitEthernet6
   asymmetric-routing always-divert enable
   track 951 ha-wan-tracker
   vpn 4
   track-enable 32764
   init-role standby
   path-optimization
"""
    left = LEFT.replace("\nvrf definition 3\n", "\n" + second + "vrf definition 3\n", 1)
    right = left.replace("init-role active", "init-role standby", 1)
    # Group 2 is the complementary role on the right endpoint.
    marker = "group 2\n   control"
    head, tail = right.split(marker, 1)
    right = head + marker + tail.replace("init-role standby", "init-role active")
    return left, right


def test_complementary_active_standby_pair_passes_offline_checks():
    result = check_managed_ha_pair(LEFT, RIGHT)
    assert result.passed_pair_checks
    assert result.issues == ()
    assert "controller-deployment-not-tested" in result.reviews
    assert "forwarding-and-failover-not-tested" in result.reviews
    with pytest.raises(FrozenInstanceError):
        result.passed_pair_checks = False


def test_group_ids_and_service_vpns_must_match():
    result = check_managed_ha_pair(LEFT, RIGHT.replace("vpn 3", "vpn 4"))
    assert not result.passed_pair_checks
    assert result.issues == ("service-vpn-assignment-mismatch",)
    result = check_managed_ha_pair(LEFT, RIGHT.replace("group 1", "group 2"))
    assert "redundancy-group-set-mismatch" in result.issues


def test_roles_must_be_complementary_for_each_group():
    result = check_managed_ha_pair(LEFT, LEFT)
    assert not result.passed_pair_checks
    assert result.issues == ("group-roles-not-complementary",)


def test_control_protocol_and_tracking_settings_must_match():
    result = check_managed_ha_pair(LEFT, RIGHT.replace("protocol 1", "protocol 2"))
    assert result.issues == ("control-protocol-mismatch",)
    result = check_managed_ha_pair(LEFT, RIGHT.replace("track 950", "track 951"))
    assert result.issues == ("tracking-settings-mismatch",)


def test_rii_mapping_must_match_including_interface_labels():
    result = check_managed_ha_pair(LEFT, RIGHT.replace("rii 350", "rii 351"))
    assert result.issues == ("rii-mapping-mismatch",)
    result = check_managed_ha_pair(
        LEFT, RIGHT.replace("\ninterface GigabitEthernet7", "\ninterface GigabitEthernet8")
    )
    assert result.issues == ("rii-mapping-mismatch",)


def test_each_group_needs_complete_tracking_roles_and_diversion():
    for right in (
        RIGHT.replace("track-enable 32763\n", ""),
        RIGHT.replace("track 950 ha-wan-tracker\n", ""),
        RIGHT.replace("asymmetric-routing always-divert enable\n", ""),
        RIGHT.replace("vpn 3\n", ""),
        RIGHT.replace("init-role standby\n", ""),
        RIGHT.replace(" redundancy rii 350\n", ""),
    ):
        result = check_managed_ha_pair(LEFT, right)
        assert not result.passed_pair_checks
        assert result.issues == ("right-configuration-invalid-or-incomplete",)


def test_track_enable_values_are_distinct_across_groups():
    left, right = two_group_pair()
    assert check_managed_ha_pair(left, right).passed_pair_checks
    bad = left.replace("track-enable 32764", "track-enable 32763")
    result = check_managed_ha_pair(bad, right)
    assert not result.passed_pair_checks
    assert result.issues == ("left-configuration-invalid-or-incomplete",)


def test_invalid_input_and_malformed_config_fail_closed_without_values():
    assert check_managed_ha_pair(None, RIGHT).issues == ("configuration-input-invalid",)
    marker = "private-marker"
    result = check_managed_ha_pair(LEFT.replace("GigabitEthernet7", marker), RIGHT)
    assert not result.passed_pair_checks
    assert marker not in repr(result)
    assert result.issues == ("left-configuration-invalid-or-incomplete",)


def test_application_parent_scope_is_not_a_working_pair():
    parent_only = "redundancy\n application redundancy\n"
    result = check_managed_ha_pair(parent_only, parent_only)
    assert not result.passed_pair_checks
    assert result.issues == ("left-configuration-invalid-or-incomplete",)


@pytest.mark.parametrize("kind", ["control", "data"])
def test_synchronization_interfaces_match(kind):
    other = RIGHT.replace(kind + " GigabitEthernet6", kind + " GigabitEthernet3")
    other += "interface GigabitEthernet3\n no shutdown\n"
    result = check_managed_ha_pair(LEFT, other)
    assert "synchronization-interface-mismatch" in result.issues


@pytest.mark.parametrize("port", [6, 7])
def test_known_disabled_member_is_never_a_valid_active_standby_pair(port):
    right = (
        RIGHT + " shutdown\n" if port == 7 else RIGHT + "interface GigabitEthernet6\n shutdown\n"
    )
    assert not check_managed_ha_pair(LEFT, right).passed_pair_checks
