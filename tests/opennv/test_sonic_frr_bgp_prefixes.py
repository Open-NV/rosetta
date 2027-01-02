"""Focused checks for FRR BGP unicast prefix lists."""

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta import sonic_frr_bgp as bgp

ROOT = "opennv-sonic-frr-bgp:bgp-config"

SOURCE = """ip prefix-list IN4 seq 20 permit 198.51.100.0/25 le 32
ip prefix-list IN4 seq 10 deny 0.0.0.0/0 le 32
ip prefix-list OUT4 seq 15 permit 203.0.113.0/24 ge 25 le 28
ipv6 prefix-list IN4 seq 30 permit ::/0 le 128
ipv6 prefix-list OUT6 seq 10 deny 2001:db8::/32 ge 48
router bgp 64512
 neighbor 192.0.2.2 remote-as 64513
 neighbor 2001:db8::2 remote-as 64514
 address-family ipv4 unicast
  neighbor 192.0.2.2 activate
  neighbor 192.0.2.2 prefix-list IN4 in
  neighbor 192.0.2.2 prefix-list OUT4 out
 exit-address-family
 address-family ipv6 unicast
  neighbor 2001:db8::2 activate
  neighbor 2001:db8::2 prefix-list IN4 in
  neighbor 2001:db8::2 prefix-list OUT6 out
 exit-address-family
exit
"""


def test_prefix_lists_parse_render_sorted_and_keep_families_separate():
    candidate = bgp.parse(SOURCE)
    assert [
        (row["family"], row["name"], [entry["seq"] for entry in row["entry"]])
        for row in candidate[ROOT]["prefix-list"]
    ] == [
        ("ipv4", "IN4", [10, 20]),
        ("ipv4", "OUT4", [15]),
        ("ipv6", "IN4", [30]),
        ("ipv6", "OUT6", [10]),
    ]
    rendered = bgp.render(candidate)
    assert rendered.index("seq 10 deny") < rendered.index("seq 20 permit")
    assert bgp.parse(rendered) == candidate


@pytest.mark.parametrize(
    "line",
    [
        "ip prefix-list P seq 0 permit 198.51.100.0/24",
        "ip prefix-list P seq 1 permit any le 32",
        "ip prefix-list P seq 1 permit 198.51.100.1/24",
        "ip prefix-list P seq 1 permit 2001:db8::/32",
        "ip prefix-list P seq 1 permit 198.51.100.0/24 ge 24",
        "ip prefix-list P seq 1 permit 198.51.100.0/24 le 23",
        "ip prefix-list P seq 1 permit 198.51.100.0/24 ge 28 le 27",
        "ip prefix-list unsafe/name seq 1 deny 0.0.0.0/0 le 32",
        "ip prefix-list P seq 1 permit 0.0.0.0/0 le 33",
    ],
)
def test_reject_noncanonical_or_invalid_prefix_list_entries(line):
    with pytest.raises(ConfigError):
        bgp.parse(line + "\n" + SOURCE)


def test_reject_duplicate_sequences_and_dangling_or_wrong_family_refs():
    with pytest.raises(ConfigError):
        bgp.parse("ip prefix-list IN4 seq 20 permit 192.0.2.0/24\n" + SOURCE)
    invalid = SOURCE.replace("prefix-list IN4 in", "prefix-list ABSENT in", 1)
    with pytest.raises(ConfigError):
        bgp.parse(invalid)
    invalid = SOURCE.replace("prefix-list IN4 in", "prefix-list OUT6 in", 1)
    with pytest.raises(ConfigError):
        bgp.parse(invalid)


def test_prefix_filter_requires_activated_peer_and_rejects_conflicting_direction():
    inactive = SOURCE.replace("  neighbor 192.0.2.2 activate\n", "")
    with pytest.raises(ConfigError):
        bgp.parse(inactive)
    conflict = SOURCE.replace(
        "  neighbor 192.0.2.2 prefix-list IN4 in\n",
        "  neighbor 192.0.2.2 prefix-list IN4 in\n  neighbor 192.0.2.2 prefix-list OUT4 in\n",
    )
    with pytest.raises(ConfigError):
        bgp.parse(conflict)


def test_running_config_may_place_definitions_last_and_use_any():
    lists, router = SOURCE.split("router bgp ")
    moved = (
        "router bgp "
        + router
        + lists.replace("0.0.0.0/0 le 32", "any").replace("::/0 le 128", "any")
    )
    assert bgp.parse(moved) == bgp.parse(SOURCE)


def test_mutated_candidate_is_validated_before_rendering():
    candidate = bgp.parse(SOURCE)
    candidate[ROOT]["afi-safi"][0]["prefix-list-in"][0]["name"] = "MISSING"
    with pytest.raises(ConfigError):
        bgp.render(candidate)
