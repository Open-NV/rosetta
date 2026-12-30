"""Focused, offline tests for Cisco stack election action grammar."""

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.stack_election import parse, render, validate


@pytest.mark.parametrize(
    "profile,family,mode,member,priority",
    [
        ("ios", "catalyst-3750x", "global-configuration", 1, 1),
        ("ios", "catalyst-3750x", "global-configuration", 9, 15),
        ("iosxe", "catalyst-9300", "privileged-exec", 1, 1),
        ("iosxe", "catalyst-9300", "privileged-exec", 8, 15),
    ],
)
def test_parse_validate_render_boundaries(profile, family, mode, member, priority):
    command = f"switch {member} priority {priority}"
    expected = {
        "profile": profile,
        "family": family,
        "mode": mode,
        "member": [{"number": member, "priority": priority}],
    }
    assert parse(profile, family, command) == expected
    validate(expected)
    assert render(expected) == command + "\n"


def test_ordered_multi_member_plan_round_trips_without_reordering():
    data = parse(
        "iosxe",
        "catalyst-9300",
        "switch 3 priority 8\nswitch 1 priority 15\nswitch 2 priority 1",
    )
    assert [row["number"] for row in data["member"]] == [3, 1, 2]
    assert render(data) == ("switch 3 priority 8\nswitch 1 priority 15\nswitch 2 priority 1\n")
    assert parse("iosxe", "catalyst-9300", render(data)) == data


@pytest.mark.parametrize(
    "profile,family,text",
    [
        ("ios", "catalyst-9300", "switch 1 priority 8"),
        ("iosxe", "catalyst-3750x", "switch 1 priority 8"),
        ("ios", "catalyst-3750", "switch 1 priority 8"),
        ("ios", "catalyst-3750x", ""),
        ("ios", "catalyst-3750x", "switch 0 priority 8"),
        ("ios", "catalyst-3750x", "switch 10 priority 8"),
        ("ios", "catalyst-3750x", "switch 1 priority 0"),
        ("ios", "catalyst-3750x", "switch 1 priority 16"),
        ("iosxe", "catalyst-9300", "switch 0 priority 8"),
        ("iosxe", "catalyst-9300", "switch 9 priority 8"),
        ("iosxe", "catalyst-9300", "switch 1 priority 16"),
        ("iosxe", "catalyst-9300", "no switch 1 priority 8"),
        ("iosxe", "catalyst-9300", "switch 1 priority 8\nreload"),
        ("iosxe", "catalyst-9300", "switch 1 priority 8\n\nswitch 2 priority 9"),
        ("iosxe", "catalyst-9300", "switch 01 priority 08"),
        ("iosxe", "catalyst-9300", "switch 1 priority 8 extra"),
    ],
)
def test_rejects_malformed_inapplicable_or_out_of_range_text(profile, family, text):
    with pytest.raises(ConfigError):
        parse(profile, family, text)


def test_rejects_duplicate_members_and_typed_plan_errors():
    with pytest.raises(ConfigError):
        parse("iosxe", "catalyst-9300", "switch 2 priority 4\nswitch 2 priority 9")

    base = {
        "profile": "iosxe",
        "family": "catalyst-9300",
        "mode": "privileged-exec",
        "member": [{"number": 2, "priority": 8}],
    }
    for bad in (
        {**base, "mode": "global-configuration"},
        {**base, "member": [{"number": True, "priority": 8}]},
        {**base, "member": [{"number": 2, "priority": False}]},
        {**base, "member": [{"number": 2, "priority": 8}, {"number": 2, "priority": 9}]},
        {**base, "unexpected": True},
    ):
        with pytest.raises(ConfigError):
            validate(bad)


def test_3750x_rejects_9300_only_member_number():
    with pytest.raises(ConfigError):
        parse("ios", "catalyst-3750x", "switch 10 priority 5")
