import json
from dataclasses import replace
from pathlib import Path

import pytest

from opennv_rosetta.frr_split import (
    FrrSplitConfig,
    IsisInterface,
    IsisRouter,
    Ospf6Interface,
    parse_frr_split,
    render_frr_split,
    validate_frr_split,
)
from opennv_rosetta.model import ConfigError


def test_ospf6_interface_network_and_timers_round_trip():
    source = (
        "interface Ethernet0\n"
        " ipv6 ospf6 area 0.0.0.0\n"
        " ipv6 ospf6 network point-to-point\n"
        " ipv6 ospf6 hello-interval 5\n"
        " ipv6 ospf6 dead-interval 20\n"
        " exit\n"
        "router ospf6\n ospf6 router-id 192.0.2.1\n exit\n"
    )
    config = parse_frr_split(source)
    assert config.ospf6_interfaces == (
        Ospf6Interface(
            "Ethernet0", "0.0.0.0", network="point-to-point", hello_interval=5, dead_interval=20
        ),
    )
    assert parse_frr_split(render_frr_split(config)) == config


@pytest.mark.parametrize("network", ["broadcast", "point-to-point", "point-to-multipoint"])
def test_ospf6_network_modes_round_trip(network):
    source = (
        "interface Ethernet0\n ipv6 ospf6 area 0.0.0.0\n"
        f" ipv6 ospf6 network {network}\n!\n"
        "router ospf6\n ospf6 router-id 192.0.2.1\n!\n"
    )
    config = parse_frr_split(source)
    assert config.ospf6_interfaces[0].network == network
    assert parse_frr_split(render_frr_split(config)) == config


def test_isis_dual_stack_attachment_and_interface_controls_round_trip():
    source = (
        "interface Ethernet0\n"
        " ip router isis LAB\n ipv6 router isis LAB\n"
        " isis passive\n isis metric level-2 77\n"
        " isis hello-interval 3\n isis hello-multiplier 5\n"
        " exit\n"
        "router isis LAB\n net 49.0001.0000.0000.0001.00\n exit\n"
    )
    config = parse_frr_split(source)
    assert config.isis_interfaces == (
        IsisInterface(
            "Ethernet0",
            "LAB",
            ipv6=True,
            point_to_point=False,
            ipv4=True,
            passive=True,
            metric_level2=77,
            hello_interval=3,
            hello_multiplier=5,
        ),
    )
    assert parse_frr_split(render_frr_split(config)) == config


def test_isis_passive_without_ipv4_or_ipv6_attachment_is_rejected():
    with pytest.raises(ConfigError):
        parse_frr_split(
            "interface Ethernet0\n isis passive\n!\n"
            "router isis LAB\n net 49.0001.0000.0000.0001.00\n!\n"
        )


@pytest.mark.parametrize(
    "source",
    [
        "interface Ethernet0\n ipv6 ospf6 area 0.0.0.0\n ipv6 ospf6 hello-interval 0\n!\nrouter ospf6\n ospf6 router-id 192.0.2.1\n!\n",
        "interface Ethernet0\n ipv6 ospf6 area 0.0.0.0\n ipv6 ospf6 dead-interval 65536\n!\nrouter ospf6\n ospf6 router-id 192.0.2.1\n!\n",
        "interface Ethernet0\n ip router isis LAB\n isis metric level-2 16777216\n!\nrouter isis LAB\n net 49.0001.0000.0000.0001.00\n!\n",
        "interface Ethernet0\n ip router isis LAB\n isis metric 30 level-2\n!\nrouter isis LAB\n net 49.0001.0000.0000.0001.00\n!\n",
        "interface Ethernet0\n ip router isis LAB\n isis metric level-2 30\n isis metric level-2 40\n!\nrouter isis LAB\n net 49.0001.0000.0000.0001.00\n!\n",
        "interface Ethernet0\n ip router isis LAB\n isis metric 30\n isis metric level-2 40\n!\nrouter isis LAB\n net 49.0001.0000.0000.0001.00\n!\n",
        "interface Ethernet0\n ip router isis LAB\n isis hello-interval 601\n!\nrouter isis LAB\n net 49.0001.0000.0000.0001.00\n!\n",
        "interface Ethernet0\n ip router isis LAB\n isis hello-multiplier 1\n!\nrouter isis LAB\n net 49.0001.0000.0000.0001.00\n!\n",
        "interface Ethernet0\n ip router isis LAB\n ipv6 router isis OTHER\n!\nrouter isis LAB\n net 49.0001.0000.0000.0001.00\n!\n",
        "interface Ethernet0\n ip router isis LAB\n isis metric 7 level-1\n!\nrouter isis LAB\n net 49.0001.0000.0000.0001.00\n!\n",
        "interface Ethernet0\n ipv6 ospf6 area 0.0.0.0\n exit-address-family\n!\nrouter ospf6\n ospf6 router-id 192.0.2.1\n!\n",
    ],
)
def test_unsupported_duplicates_and_out_of_range_values_reject(source):
    with pytest.raises(ConfigError):
        parse_frr_split(source)


def test_typed_profiles_reject_unbound_or_invalid_new_fields():
    base = parse_frr_split(
        "interface Ethernet0\n ipv6 ospf6 area 0.0.0.0\n!\n"
        "router ospf6\n ospf6 router-id 192.0.2.1\n!\n"
    )
    with pytest.raises(ConfigError):
        validate_frr_split(
            replace(base, ospf6_interfaces=(replace(base.ospf6_interfaces[0], network="bogus"),))
        )
    with pytest.raises(ConfigError):
        validate_frr_split(
            FrrSplitConfig(
                isis_interfaces=(IsisInterface("Ethernet0", "LAB", ipv4=False, passive=True),),
                isis_router=IsisRouter("LAB", "49.0001.0000.0000.0001.00"),
            )
        )


@pytest.mark.parametrize(
    "commands, expected",
    [
        ("isis metric 30", IsisInterface("Ethernet0", "LAB", ipv4=True, metric=30)),
        ("isis metric level-1 30", IsisInterface("Ethernet0", "LAB", ipv4=True, metric_level1=30)),
        ("isis metric level-2 30", IsisInterface("Ethernet0", "LAB", ipv4=True, metric_level2=30)),
        (
            "isis metric level-1 10\n isis metric level-2 30",
            IsisInterface("Ethernet0", "LAB", ipv4=True, metric_level1=10, metric_level2=30),
        ),
        (
            "isis metric level-2 16777215",
            IsisInterface("Ethernet0", "LAB", ipv4=True, metric_level2=16777215),
        ),
    ],
)
def test_valid_isis_metric_forms_round_trip(commands, expected):
    source = f"interface Ethernet0\n ip router isis LAB\n {commands}\n!\nrouter isis LAB\n net 49.0001.0000.0000.0001.00\n!\n"
    config = parse_frr_split(source)
    assert config.isis_interfaces == (expected,)
    assert parse_frr_split(render_frr_split(config)) == config


def test_scoped_isis_hello_levels_and_lsp_generation_interval_round_trip():
    source = (
        "interface Ethernet0\n ip router isis LAB\n"
        " isis hello-interval level-1 5\n isis hello-interval level-2 10\n"
        " isis hello-multiplier level-1 2\n isis hello-multiplier level-2 3\n!\n"
        "router isis LAB\n net 49.0001.0000.0000.0001.00\n lsp-gen-interval 120\n!\n"
    )
    config = parse_frr_split(source)
    interface = config.isis_interfaces[0]
    assert interface.hello_interval_level1 == 5
    assert interface.hello_interval_level2 == 10
    assert interface.hello_multiplier_level1 == 2
    assert interface.hello_multiplier_level2 == 3
    assert config.isis_router.lsp_gen_interval == 120
    assert parse_frr_split(render_frr_split(config)) == config


def test_combined_lsp_timers_are_preserved_without_inferred_defaults():
    source = (
        "interface Ethernet0\n ip router isis LAB\n!\n"
        "router isis LAB\n net 49.0001.0000.0000.0001.00\n"
        " lsp-timers gen-interval 2 refresh-interval 900 max-lifetime 1200\n!\n"
    )
    config = parse_frr_split(source)
    assert config.isis_router.lsp_gen_interval == 2
    assert config.isis_router.lsp_refresh_interval == 900
    assert config.isis_router.max_lsp_lifetime == 1200
    assert render_frr_split(config) == source


@pytest.mark.parametrize(
    "timer_line",
    [
        "lsp-gen-interval 2\n lsp-timers gen-interval 2 refresh-interval 900 max-lifetime 1200",
        "lsp-timers gen-interval 2 refresh-interval 900 max-lifetime 1200\n lsp-gen-interval 2",
        "lsp-timers gen-interval 2 refresh-interval 900 max-lifetime 1200\n lsp-timers gen-interval 3 refresh-interval 901 max-lifetime 1201",
        "lsp-timers gen-interval 2 refresh-interval 900 max-lifetime 1200 unsupported",
        "lsp-timers gen-interval 0 refresh-interval 900 max-lifetime 1200",
        "lsp-timers gen-interval 2 refresh-interval 0 max-lifetime 1200",
        "lsp-timers gen-interval 2 refresh-interval 900 max-lifetime 349",
        "lsp-timers gen-interval 2 refresh-interval 1200 max-lifetime 1200",
    ],
)
def test_invalid_lsp_timer_forms_reject(timer_line):
    source = (
        "interface Ethernet0\n ip router isis LAB\n!\n"
        "router isis LAB\n net 49.0001.0000.0000.0001.00\n "
        f"{timer_line}\n!\n"
    )
    with pytest.raises(ConfigError):
        parse_frr_split(source)


def test_interior_fixture_cases_match_parser_boundary():
    fixture = Path(__file__).resolve().parents[2] / "lab/sonic/split/interior/cases.json"
    for case in json.loads(fixture.read_text(encoding="utf-8")):
        if case["expect_syntax"]:
            config = parse_frr_split(case["native"])
            assert parse_frr_split(render_frr_split(config)) == config, case["id"]
        else:
            with pytest.raises(ConfigError):
                parse_frr_split(case["native"])


@pytest.mark.parametrize(
    "source",
    [
        "interface Ethernet0\n ip router isis LAB\n isis hello-interval 10\n isis hello-interval level-2 10\n!\nrouter isis LAB\n net 49.0001.0000.0000.0001.00\n!\n",
        "interface Ethernet0\n ip router isis LAB\n isis hello-multiplier level-1 2\n isis hello-multiplier level-1 3\n!\nrouter isis LAB\n net 49.0001.0000.0000.0001.00\n!\n",
        "router isis LAB\n net 49.0001.0000.0000.0001.00\n lsp-gen-interval 0\n!\ninterface Ethernet0\n ip router isis LAB\n!\n",
        "router isis LAB\n net 49.0001.0000.0000.0001.00\n lsp-gen-interval 121\n!\ninterface Ethernet0\n ip router isis LAB\n!\n",
    ],
)
def test_invalid_scoped_hello_combinations_and_lsp_interval_reject(source):
    with pytest.raises(ConfigError):
        parse_frr_split(source)


@pytest.mark.parametrize("ipv6", [False, True])
def test_original_single_family_constructor_selects_only_one_family(ipv6):
    interface = IsisInterface("Ethernet0", "LAB", ipv6, True)
    assert interface.ipv4 is not ipv6 and interface.ipv6 is ipv6
    cfg = FrrSplitConfig(
        isis_interfaces=(interface,), isis_router=IsisRouter("LAB", "49.0001.0000.0000.0001.00")
    )
    assert parse_frr_split(render_frr_split(cfg)) == cfg
