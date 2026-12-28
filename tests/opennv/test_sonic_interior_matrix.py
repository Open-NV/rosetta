from dataclasses import replace
from pathlib import Path

import pytest

from opennv_rosetta.frr_split import (
    IsisInterface,
    Ospf6Interface,
    parse_frr_split,
    render_frr_split,
    validate_frr_split,
)
from opennv_rosetta.model import ConfigError

FIXTURES = Path(__file__).resolve().parents[2] / "lab/sonic/split/interior"
SIDES = ("red", "blue")


def load_config(proto, side):
    source = (FIXTURES / f"{proto}-{side}.cfg").read_text(encoding="utf-8")
    return source, parse_frr_split(source)


def replace_interface(config, interface):
    interfaces = tuple(
        interface if current.name == interface.name else current
        for current in (config.ospf6_interfaces or config.isis_interfaces)
    )
    if config.ospf6_router is not None:
        return replace(config, ospf6_interfaces=interfaces)
    return replace(config, isis_interfaces=interfaces)


def test_red_blue_fixtures_have_expected_typed_models_and_crlf_round_trip():
    for side in SIDES:
        ospf_source, ospf = load_config("ospf6", side)
        assert ospf.ospf6_router.router_id == f"192.0.2.{1 if side == 'red' else 2}"
        assert ospf.ospf6_interfaces == (
            Ospf6Interface("Ethernet0", "0.0.0.0", 30, False, "point-to-point", 2, 8),
            Ospf6Interface("Loopback0", "0.0.0.0", None, True),
        )
        assert parse_frr_split(ospf_source.replace("\n", "\r\n")) == ospf
        assert parse_frr_split(render_frr_split(ospf)) == ospf

        isis_source, isis = load_config("isis", side)
        assert isis.isis_router.name == "LAB"
        assert isis.isis_router.net.endswith(f"{1 if side == 'red' else 2:04d}.00")
        assert isis.isis_router.level == "level-2-only"
        assert isis.isis_router.ipv6_unicast is True
        assert isis.isis_router.lsp_gen_interval == 2
        assert isis.isis_interfaces == (
            IsisInterface(
                "Ethernet0",
                "LAB",
                ipv6=True,
                point_to_point=True,
                ipv4=True,
                metric_level1=10,
                metric_level2=30,
                hello_interval=2,
                hello_multiplier=4,
            ),
            IsisInterface("Loopback0", "LAB", ipv6=True, ipv4=True, passive=True),
        )
        assert parse_frr_split(isis_source.replace("\n", "\r\n")) == isis
        assert parse_frr_split(render_frr_split(isis)) == isis


def test_ospfv3_generated_network_cost_timer_and_passive_matrix():
    networks = ("broadcast", "point-to-point", "point-to-multipoint")
    costs = (1, 30, 65535)
    timer_pairs = ((1, 4), (2, 8), (10, 40), (100, 400))
    inputs = set()

    for side in SIDES:
        _, base = load_config("ospf6", side)
        base_eth = next(item for item in base.ospf6_interfaces if item.name == "Ethernet0")
        for network in networks:
            for cost in costs:
                for hello, dead in timer_pairs:
                    for passive in (False, True):
                        expected = replace(
                            base_eth,
                            network=network,
                            cost=cost,
                            hello_interval=hello,
                            dead_interval=dead,
                            passive=passive,
                        )
                        candidate = replace_interface(base, expected)
                        validate_frr_split(candidate)
                        rendered = render_frr_split(candidate)
                        inputs.add(rendered)
                        parsed = parse_frr_split(rendered)
                        assert parsed.ospf6_interfaces == candidate.ospf6_interfaces
                        assert parsed.ospf6_router == candidate.ospf6_router
                        assert parse_frr_split(rendered.replace("\n", "\r\n")) == candidate

    assert len(inputs) == 144


def test_isis_generated_attachment_metric_timer_passive_and_lsp_matrix():
    attachment_modes = ((True, False), (False, True), (True, True))
    metric_modes = (
        (50, None, None),
        (None, 10, 30),
        (None, 20, None),
        (None, None, 30),
    )
    timer_modes = (
        (5, 2, None, None, None, None),
        (None, None, 5, None, 2, None),
        (None, None, None, 10, None, 3),
        (None, None, 5, 10, 2, 3),
    )
    lsp_modes = (
        (1, None, None),
        (120, None, None),
        (2, 100, 1200),
    )
    inputs = set()

    for side in SIDES:
        _, base = load_config("isis", side)
        base_eth = next(item for item in base.isis_interfaces if item.name == "Ethernet0")
        for ipv4, ipv6 in attachment_modes:
            for metric, metric_l1, metric_l2 in metric_modes:
                for (
                    hello,
                    multiplier,
                    hello_l1,
                    hello_l2,
                    multiplier_l1,
                    multiplier_l2,
                ) in timer_modes:
                    for passive in (False, True):
                        for gen, refresh, lifetime in lsp_modes:
                            expected = replace(
                                base_eth,
                                ipv4=ipv4,
                                ipv6=ipv6,
                                passive=passive,
                                metric=metric,
                                metric_level1=metric_l1,
                                metric_level2=metric_l2,
                                hello_interval=hello,
                                hello_multiplier=multiplier,
                                hello_interval_level1=hello_l1,
                                hello_interval_level2=hello_l2,
                                hello_multiplier_level1=multiplier_l1,
                                hello_multiplier_level2=multiplier_l2,
                            )
                            candidate = replace_interface(base, expected)
                            router = replace(
                                candidate.isis_router,
                                lsp_gen_interval=gen,
                                lsp_refresh_interval=refresh,
                                max_lsp_lifetime=lifetime,
                            )
                            candidate = replace(candidate, isis_router=router)
                            validate_frr_split(candidate)
                            rendered = render_frr_split(candidate)
                            inputs.add(rendered)
                            parsed = parse_frr_split(rendered)
                            assert parsed.isis_interfaces == candidate.isis_interfaces
                            assert parsed.isis_router == candidate.isis_router
                            assert parse_frr_split(rendered.replace("\n", "\r\n")) == candidate

    assert len(inputs) == 576


def negative_inputs():
    for proto in ("ospf6", "isis"):
        for side in SIDES:
            source, _ = load_config(proto, side)
            if proto == "ospf6":
                additions = (
                    " ipv6 ospf6 network broadcast\n",  # duplicate network type
                    " ipv6 ospf6 hello-interval 3\n",  # duplicate Hello timer
                    " ipv6 ospf6 dead-interval 0\n",  # timer out of range
                    " ipv6 ospf6 network bogus\n",  # unsupported network tail
                )
                needle = " ipv6 ospf6 network point-to-point\n"
            else:
                additions = (
                    " isis metric 30\n",  # unscoped metric alongside scoped values
                    " isis metric level-2 40\n",  # duplicate level metric
                    " isis hello-interval level-2 601\n",  # timer out of range
                    " isis unsupported-tail\n",  # unsupported command tail
                    " ipv6 router isis OTHER\n",  # wrong process scope on interface
                )
                needle = " isis network point-to-point\n"
            for addition in additions:
                yield proto, source.replace(needle, needle + addition, 1)


def test_duplicate_wrong_scope_and_unsupported_generated_inputs_reject():
    cases = tuple(negative_inputs())
    assert len(cases) == 18
    assert len({source for _, source in cases}) == 18
    for _, source in cases:
        with pytest.raises(ConfigError):
            parse_frr_split(source)


def test_incompatible_typed_scope_combinations_reject():
    _, ospf = load_config("ospf6", "red")
    eth = next(item for item in ospf.ospf6_interfaces if item.name == "Ethernet0")
    with pytest.raises(ConfigError):
        validate_frr_split(replace_interface(ospf, replace(eth, network="invalid")))
    with pytest.raises(ConfigError):
        validate_frr_split(replace_interface(ospf, replace(eth, hello_interval=0)))

    _, isis = load_config("isis", "red")
    eth = next(item for item in isis.isis_interfaces if item.name == "Ethernet0")
    invalid_scopes = (
        replace(eth, metric=30, metric_level2=40),
        replace(eth, hello_interval=5, hello_interval_level2=10),
        replace(eth, ipv4=False, ipv6=False),
    )
    for invalid in invalid_scopes:
        with pytest.raises(ConfigError):
            validate_frr_split(replace_interface(isis, invalid))
