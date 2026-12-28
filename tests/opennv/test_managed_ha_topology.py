import pytest

from opennv_rosetta.managed_ha import validate
from opennv_rosetta.managed_ha_pair import check_managed_ha_pair
from opennv_rosetta.model import ConfigError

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
vrf definition 3
 address-family ipv4
 exit-address-family
interface GigabitEthernet6
 no shutdown
interface GigabitEthernet7
 no shutdown
 redundancy rii 350
"""
RIGHT = LEFT.replace("init-role active", "init-role standby")
TOPOLOGY = {
    "rii": {"GigabitEthernet7": 350},
    "trackers": {"950": "ha-wan-tracker"},
}


def test_without_topology_passes_but_calls_out_unchecked_inventory():
    result = check_managed_ha_pair(LEFT, RIGHT)
    assert result.passed_pair_checks
    assert "rii-topology-coverage-not-checked" in result.reviews
    assert "tracker-definitions-not-checked" in result.reviews


def test_exact_external_topology_inventory_passes():
    result = check_managed_ha_pair(LEFT, RIGHT, topology=TOPOLOGY)
    assert result.passed_pair_checks
    assert "rii-live-interface-mapping-not-verified" in result.reviews
    assert "tracker-live-state-not-verified" in result.reviews
    assert "rii-topology-coverage-not-checked" not in result.reviews


@pytest.mark.parametrize(
    "left,right,expected_issue",
    [
        (LEFT.replace("rii 350", "rii 351"), RIGHT, "left-rii-topology-mismatch"),
        (LEFT, RIGHT.replace("rii 350", "rii 351"), "right-rii-topology-mismatch"),
        (
            LEFT.replace("ha-wan-tracker", "other-tracker"),
            RIGHT,
            "left-tracker-inventory-mismatch",
        ),
        (
            LEFT,
            RIGHT.replace("ha-wan-tracker", "other-tracker"),
            "right-tracker-inventory-mismatch",
        ),
    ],
)
def test_topology_mismatch_to_either_peer_blocks_success(left, right, expected_issue):
    result = check_managed_ha_pair(left, right, topology=TOPOLOGY)
    assert not result.passed_pair_checks
    assert expected_issue in result.issues


@pytest.mark.parametrize(
    "topology",
    [
        {"rii": {"GigabitEthernet7": 350}},
        {"rii": {"GigabitEthernet7": 350}, "trackers": {"0950": "ha-wan-tracker"}},
        {"rii": {"GigabitEthernet07": 350}, "trackers": {"950": "ha-wan-tracker"}},
        {"rii": {"GigabitEthernet7": True}, "trackers": {"950": "ha-wan-tracker"}},
        {"rii": {"GigabitEthernet7": 350}, "trackers": {"950": "not a tracker"}},
        {
            "rii": {"GigabitEthernet7": 350, "GigabitEthernet8": 350},
            "trackers": {"950": "ha-wan-tracker"},
        },
        {
            "rii": {"GigabitEthernet7": 350},
            "trackers": {"950": "ha-wan-tracker", "951": "unused-tracker"},
        },
        {
            "rii": {"GigabitEthernet7": 350, "unexpected": 351},
            "trackers": {"950": "ha-wan-tracker"},
        },
    ],
)
def test_invalid_or_nonexact_topology_inventory_fails_without_echo(topology):
    result = check_managed_ha_pair(LEFT, RIGHT, topology=topology)
    assert not result.passed_pair_checks
    assert result.issues == ("topology-inventory-invalid",) or any(
        issue.endswith("topology-mismatch") or issue.endswith("inventory-mismatch")
        for issue in result.issues
    )
    assert "unused-tracker" not in repr(result)


def test_malformed_profile_is_a_config_error():
    with pytest.raises(ConfigError, match="Invalid managed HA profile"):
        validate({"profile": [], "group": [{"id": 1, "preempt": True}]})


def test_bad_expected_tracker_inventory_does_not_echo_input():
    secret = "private inventory marker"
    result = check_managed_ha_pair(
        LEFT,
        RIGHT,
        topology={"rii": {"GigabitEthernet7": 350}, "trackers": {"950": secret}},
    )
    assert not result.passed_pair_checks
    assert result.issues == ("topology-inventory-invalid",)
    assert secret not in repr(result)
