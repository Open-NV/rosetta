from pathlib import Path

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.sonic_frr_link import check_link

FIXTURES = Path(__file__).resolve().parents[2] / "lab/sonic/split/interior"


def config(protocol, side):
    return (FIXTURES / f"{protocol}-{side}.cfg").read_text(encoding="utf-8")


@pytest.mark.parametrize("protocol", ["ospf6", "isis"])
def test_interior_fixture_pair_passes_on_selected_ethernet(protocol):
    result = check_link(
        protocol, config(protocol, "red"), "Ethernet0", config(protocol, "blue"), "Ethernet0"
    )
    assert result == {"protocol": protocol, "passed_offline_checks": True, "issues": []}


def test_ospf6_checks_only_selected_interfaces_and_reports_settings():
    red, blue = config("ospf6", "red"), config("ospf6", "blue")
    assert check_link("ospf6", red, "Loopback0", blue, "Ethernet0")["issues"] == [
        "network_unresolved",
        "passive_mismatch",
        "timer_unresolved",
    ]
    changed = blue.replace(" ipv6 ospf6 area 0.0.0.0", " ipv6 ospf6 area 0.0.0.1", 1)
    assert "area_mismatch" in check_link("ospf6", red, "Ethernet0", changed, "Ethernet0")["issues"]
    same_id = blue.replace("192.0.2.2", "192.0.2.1")
    assert check_link("ospf6", red, "Ethernet0", same_id, "Ethernet0")["issues"] == [
        "router_id_duplicate"
    ]


def test_ospf6_one_sided_explicit_values_are_unresolved():
    red, blue = config("ospf6", "red"), config("ospf6", "blue")
    stripped = (
        blue.replace(" ipv6 ospf6 area 0.0.0.0\n", "")
        .replace(" ipv6 ospf6 network point-to-point\n", "")
        .replace(" ipv6 ospf6 hello-interval 2\n", "")
    )
    issues = check_link("ospf6", red, "Ethernet0", stripped, "Ethernet0")["issues"]
    assert issues == ["area_unresolved", "network_unresolved", "timer_unresolved"]


def test_ospf6_missing_areas_and_two_passive_peers_do_not_pass():
    red, blue = config("ospf6", "red"), config("ospf6", "blue")
    missing = red.replace(" ipv6 ospf6 area 0.0.0.0\n", "")
    assert (
        "area_unresolved" in check_link("ospf6", missing, "Ethernet0", blue, "Ethernet0")["issues"]
    )
    assert (
        "area_unresolved"
        in check_link("ospf6", missing, "Ethernet0", missing, "Ethernet0")["issues"]
    )
    assert "both_passive" in check_link("ospf6", red, "Loopback0", blue, "Loopback0")["issues"]


def test_isis_checks_levels_area_families_and_topology():
    red, blue = config("isis", "red"), config("isis", "blue")
    # L2-only peers may have different area, process name and per-interface timers.
    alternate = (
        blue.replace("router isis LAB", "router isis OTHER")
        .replace("49.0001.", "49.0002.")
        .replace("isis hello-interval 2", "isis hello-interval 7")
    )
    assert check_link("isis", red, "Ethernet0", alternate, "Ethernet0")["issues"] == []
    l1 = red.replace("is-type level-2-only", "is-type level-1-2")
    other_area = alternate.replace("is-type level-2-only", "is-type level-1-2")
    assert "area_mismatch" in check_link("isis", l1, "Ethernet0", other_area, "Ethernet0")["issues"]
    family = blue.replace(" ipv6 router isis LAB\n", "")
    assert (
        "address_family_mismatch"
        in check_link("isis", red, "Ethernet0", family, "Ethernet0")["issues"]
    )


def test_isis_system_id_comparison_ignores_net_format_case_and_dots():
    red = config("isis", "red")
    changed = config("isis", "blue").replace(
        "49.0001.0000.0000.0002.00", "49.000a.0000.0000.0001.00"
    )
    assert (
        "system_id_duplicate"
        in check_link("isis", red, "Ethernet0", changed, "Ethernet0")["issues"]
    )


@pytest.mark.parametrize(
    "args",
    [
        ("ospf", "", "Ethernet0", "", "Ethernet0"),
        ("ospf6", "router ospf6\n ospf6 router-id invalid\n", "Ethernet0", "", "Ethernet0"),
        ("isis", config("isis", "red"), "Ethernet1", config("isis", "blue"), "Ethernet0"),
    ],
)
def test_invalid_or_unavailable_inputs_are_bounded(args):
    if args[0] == "ospf":
        with pytest.raises(ConfigError):
            check_link(*args)
    elif args[0] == "ospf6":
        with pytest.raises(ConfigError):
            check_link(*args)
    else:
        assert check_link(*args)["issues"] == ["interface_not_found"]


def test_invalid_interface_argument_raises_config_error():
    with pytest.raises(ConfigError):
        check_link("isis", config("isis", "red"), "Vlan4095", config("isis", "blue"), "Ethernet0")


def test_no_raw_config_is_returned_and_result_is_json_safe():
    import json

    result = check_link(
        "ospf6", config("ospf6", "red"), "Ethernet0", config("ospf6", "blue"), "Ethernet0"
    )
    assert json.loads(json.dumps(result)) == result
    assert "192.0.2." not in json.dumps(result)
