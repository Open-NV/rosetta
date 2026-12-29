"""Cisco IOS Ethernet range aliases expand to canonical, collision-safe ports."""

import pytest

from opennv_rosetta.ethernet_ranges import expand
from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import Statement


@pytest.mark.parametrize(
    "selector, expected",
    [
        ("Gi1/0/1 - 2", ("interface GigabitEthernet1/0/1", "interface GigabitEthernet1/0/2")),
        ("Te1/0/1 - 2", ("interface TenGigabitEthernet1/0/1", "interface TenGigabitEthernet1/0/2")),
        ("Twe1/0/1 - 2", ("interface TwentyFiveGigE1/0/1", "interface TwentyFiveGigE1/0/2")),
        (
            "Fo1/0/1 - 2",
            ("interface FortyGigabitEthernet1/0/1", "interface FortyGigabitEthernet1/0/2"),
        ),
        ("Hu1/0/1 - 2", ("interface HundredGigE1/0/1", "interface HundredGigE1/0/2")),
    ],
)
def test_common_ios_xe_aliases_expand_to_canonical_names(selector, expected):
    statements = (
        Statement(4, (), "interface range " + selector),
        Statement(5, ("interface range " + selector,), "channel-group 7 mode active"),
    )
    expanded = expand(statements)
    assert tuple(statement.command for statement in expanded[::2]) == expected
    assert tuple(statement.parents for statement in expanded[1::2]) == tuple(
        (name,) for name in expected
    )
    assert tuple(statement.index for statement in expanded) == (4, 5, 4, 5)


@pytest.mark.parametrize(
    "existing",
    [
        "interface Gi1/0/2",
        "interface GIGABITETHERNET1/0/2",
        "interface GigabitEthernet 1/0/2",
        "interface GigabitEthernet01/0/2",
    ],
)
def test_existing_alias_and_spaced_or_case_variant_port_blocks_collide(existing):
    statements = (
        Statement(1, (), "interface range gi1/0/1 - 2"),
        Statement(2, ("interface range gi1/0/1 - 2",), "shutdown"),
        Statement(3, (), existing),
        Statement(4, (existing,), "no shutdown"),
    )
    with pytest.raises(ConfigError, match="overlaps"):
        expand(statements)


@pytest.mark.parametrize(
    "selector",
    [
        "Gi1/0/1-2",  # Cisco requires whitespace before the hyphen.
        "Gi1/0/01 - 2",
        "Gi1/0/2 - 1",
        "Gi1/0/1 - 1",
        "Gi1/0/1 - 513",
    ],
)
def test_unsupported_or_invalid_alias_selectors_remain_rejected(selector):
    statements = (
        Statement(1, (), "interface range " + selector),
        Statement(2, ("interface range " + selector,), "shutdown"),
    )
    with pytest.raises(ConfigError):
        expand(statements)


def test_case_insensitive_range_header_is_expanded():
    statements = (
        Statement(8, (), "INTERFACE RANGE GI1/0/1 - 2"),
        Statement(9, ("INTERFACE RANGE GI1/0/1 - 2",), "channel-group 7 mode passive"),
    )
    assert [statement.command for statement in expand(statements)[::2]] == [
        "interface GigabitEthernet1/0/1",
        "interface GigabitEthernet1/0/2",
    ]


def test_only_ascii_aliases_and_bounded_conversion():
    from opennv_rosetta.ethernet_ranges import _interface_key, ports

    with pytest.raises(ConfigError):
        ports("interface range Gı1/0/1 - 2")
    assert (
        _interface_key("interface Gi" + "0" * 5000 + "1/00/02") == "interface gigabitethernet1/0/2"
    )
