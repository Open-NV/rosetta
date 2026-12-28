"""Dual-stack extranet policies in the isolated FRR configuration model."""

from pathlib import Path

import pytest

from opennv_rosetta.frr_rip import parse_frr_rip, render_frr_rip
from opennv_rosetta.model import ConfigError

ROOT = Path(__file__).resolve().parents[2]
PARTNER = ROOT / "lab" / "sonic" / "rip" / "dual-stack-partner.cfg"


def test_partner_config_round_trips_with_explicit_family_scoped_directions():
    source = PARTNER.read_text(encoding="utf-8")
    cfg = parse_frr_rip(source)
    # Renderer emits canonical syntax and may omit the optional ! separator.
    assert parse_frr_rip(render_frr_rip(cfg)) == cfg

    rip, ripng = cfg.protocols
    assert (rip.kind, rip.version) == ("rip", 2)
    assert rip.networks == ("Ethernet0", "Ethernet4")
    assert rip.passive_interfaces == ("Ethernet4",)
    assert rip.timers == (30, 180, 120)
    assert [(f.family, f.prefix_list, f.direction, f.interface) for f in rip.filters] == [
        ("ipv4", "PARTNER-IN", "in", "Ethernet0"),
        ("ipv4", "PARTNER-OUT", "out", "Ethernet0"),
    ]

    assert (ripng.kind, ripng.version) == ("ripng", None)
    assert ripng.networks == ("Ethernet0", "Ethernet4")
    assert ripng.passive_interfaces == ("Ethernet4",)
    assert ripng.timers == (30, 180, 120)
    assert [(f.family, f.prefix_list, f.direction, f.interface) for f in ripng.filters] == [
        ("ipv6", "PARTNER-IN", "in", "Ethernet0"),
        ("ipv6", "PARTNER-OUT", "out", "Ethernet0"),
    ]


def test_prefix_list_permits_and_denies_stay_family_scoped_and_ordered():
    source = (
        "ip prefix-list PARTNER-IN seq 10 permit 192.0.2.0/24\n"
        "ip prefix-list PARTNER-IN seq 20 deny 192.0.2.128/25\n"
        "ip prefix-list PARTNER-OUT seq 10 deny 198.51.100.0/24\n"
        "ip prefix-list PARTNER-OUT seq 30 permit 198.51.100.128/25\n"
        "ipv6 prefix-list PARTNER-IN seq 10 deny 2001:db8:1::/64\n"
        "ipv6 prefix-list PARTNER-IN seq 20 permit 2001:db8:1:8000::/65\n"
        "ipv6 prefix-list PARTNER-OUT seq 10 permit 2001:db8:2::/64\n"
        "ipv6 prefix-list PARTNER-OUT seq 40 deny 2001:db8:2:8000::/65\n"
        "router rip\n version 2\n network Ethernet0\n network Ethernet4\n"
        " timers basic 31 181 121\n"
        " distribute-list prefix PARTNER-IN in Ethernet0\n"
        " distribute-list prefix PARTNER-OUT out Ethernet4\n"
        "!\n"
        "router ripng\n network Ethernet0\n network Ethernet4\n"
        " timers basic 32 182 122\n"
        " ipv6 distribute-list prefix PARTNER-IN out Ethernet0\n"
        " ipv6 distribute-list prefix PARTNER-OUT in Ethernet4\n"
    )
    cfg = parse_frr_rip(source)
    lists = {(item.family, item.name): item.entries for item in cfg.prefix_lists}
    assert [(e.sequence, e.action, e.prefix) for e in lists[("ipv4", "PARTNER-IN")]] == [
        (10, "permit", "192.0.2.0/24"),
        (20, "deny", "192.0.2.128/25"),
    ]
    assert [(e.sequence, e.action) for e in lists[("ipv4", "PARTNER-OUT")]] == [
        (10, "deny"),
        (30, "permit"),
    ]
    assert [(e.sequence, e.action) for e in lists[("ipv6", "PARTNER-IN")]] == [
        (10, "deny"),
        (20, "permit"),
    ]
    assert [(e.sequence, e.action) for e in lists[("ipv6", "PARTNER-OUT")]] == [
        (10, "permit"),
        (40, "deny"),
    ]
    rip, ripng = cfg.protocols
    assert rip.timers == (31, 181, 121)
    assert ripng.timers == (32, 182, 122)
    assert [(f.direction, f.interface) for f in rip.filters] == [
        ("in", "Ethernet0"),
        ("out", "Ethernet4"),
    ]
    assert [(f.direction, f.interface) for f in ripng.filters] == [
        ("out", "Ethernet0"),
        ("in", "Ethernet4"),
    ]
    assert parse_frr_rip(render_frr_rip(cfg)) == cfg


def test_same_named_dual_stack_lists_do_not_cross_resolve():
    source = (
        "ip prefix-list PARTNER seq 10 permit 192.0.2.0/24\n"
        "ipv6 prefix-list PARTNER seq 10 deny 2001:db8::/32\n"
        "router rip\n version 2\n network Ethernet0\n"
        " distribute-list prefix PARTNER in Ethernet0\n"
        "!\nrouter ripng\n network Ethernet0\n"
        " ipv6 distribute-list prefix PARTNER out Ethernet0\n"
    )
    cfg = parse_frr_rip(source)
    assert cfg.protocols[0].filters[0].family == "ipv4"
    assert cfg.protocols[1].filters[0].family == "ipv6"
    assert parse_frr_rip(render_frr_rip(cfg)) == cfg


@pytest.mark.parametrize(
    "source",
    [
        # Duplicate list sequence, including an identical duplicate line.
        "ip prefix-list P seq 10 permit 192.0.2.0/24\n"
        "ip prefix-list P seq 10 permit 192.0.2.0/24\n"
        "router rip\n version 2\n network Ethernet0\n"
        " distribute-list prefix P in Ethernet0\n",
        # Duplicate enabled network.
        "router rip\n version 2\n network Ethernet0\n network Ethernet0\n",
        # Duplicate passive declaration.
        "router rip\n version 2\n network Ethernet0\n"
        " passive-interface Ethernet0\n passive-interface Ethernet0\n",
        # Same direction and interface cannot be attached twice, even to another list.
        "ip prefix-list A seq 10 permit 192.0.2.0/24\n"
        "ip prefix-list B seq 10 deny 198.51.100.0/24\n"
        "router rip\n version 2\n network Ethernet0\n"
        " distribute-list prefix A in Ethernet0\n"
        " distribute-list prefix B in Ethernet0\n",
        # Duplicate protocol block.
        "router rip\n version 2\n network Ethernet0\n"
        "!\nrouter rip\n version 2\n network Ethernet4\n",
    ],
)
def test_duplicate_declarations_fail_closed(source):
    with pytest.raises(ConfigError):
        parse_frr_rip(source)


def test_import_and_export_are_independent_even_on_one_interface():
    source = (
        "ip prefix-list INBOUND seq 10 permit 192.0.2.0/24\n"
        "ip prefix-list OUTBOUND seq 10 deny 198.51.100.0/24\n"
        "router rip\n version 2\n network Ethernet0\n"
        " distribute-list prefix INBOUND in Ethernet0\n"
        " distribute-list prefix OUTBOUND out Ethernet0\n"
    )
    cfg = parse_frr_rip(source)
    filters = cfg.protocols[0].filters
    assert [(f.prefix_list, f.direction, f.interface) for f in filters] == [
        ("INBOUND", "in", "Ethernet0"),
        ("OUTBOUND", "out", "Ethernet0"),
    ]
    assert parse_frr_rip(render_frr_rip(cfg)) == cfg
