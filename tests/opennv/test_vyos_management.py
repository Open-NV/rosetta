"""Bounded VyOS dual-stack routing, SSH ownership and IPv6 advertisement behavior."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate
from opennv_rosetta.vyos_paths import require_valid

BASE = Path(__file__).parents[2]
CONFIG = (BASE / "lab/vyos/mgmt/candidate.set").read_text()
RA = "set service router-advert interface eth0 "
PREFIX = RA + "prefix 2001:db8::/64 "


@pytest.mark.parametrize(
    "name",
    [
        "vyos-ssh-limited-listener",
        "vyos-more-vrf-admin-ssh",
        "vyos-more-ip-no-forwarding",
        "vyos-more-ipv6-no-forwarding",
        "vyos-more-neighbor-discovery-ra",
        "vyos-ipv6-ra-zero-router-lifetime",
    ],
)
def test_stored_management_fragments(name):
    source = next(
        r["native"]
        for r in json.loads((BASE / "fixtures/research/vyos.json").read_text())
        if r["id"] == name
    )
    require_valid(source)
    tree = parse("vyos", source)
    rendered = translate("vyos", tree)
    require_valid(rendered)
    assert parse("vyos", rendered) == tree


def test_vrf_routes_bound_listener_and_explicit_forwarding_state():
    tree = parse("vyos", CONFIG)
    rows = tree[ROOT]["routing"]["vrf-static-route"]
    assert rows == [
        {"vrf": "MGMT", "prefix": "203.0.113.0/24", "next-hop": "192.0.2.2"},
        {"vrf": "MGMT", "prefix": "2001:db8:200::/64", "next-hop": "2001:db8:100::2"},
    ]
    assert all(
        tree[ROOT]["vyos-management"][name] is True
        for name in ["ipv4-forwarding-disabled", "ipv6-forwarding-disabled"]
    )
    result = check_device("vyos", CONFIG, readback=translate("vyos", tree))
    assert result.comparison == "equivalent-model" and not result.passed_offline_checks
    assert not result.candidate.unresolved
    assert set(result.candidate.issues) >= {
        "vyos-forwarding-disabled-review-required",
        "vyos-ssh-listener-and-access-review-required",
        "vyos-ipv6-discovery-and-link-review-required",
    }
    assert "vyos-ssh-vrf-unverified" not in result.candidate.issues
    assert "vyos-ssh-listener-ownership-unverified" not in result.candidate.issues
    for before, after in (
        ("ssh vrf MGMT", "ssh vrf OTHER"),
        ("ssh listen-address 192.0.2.1", "ssh listen-address 192.0.2.88"),
    ):
        mismatch = check_device("vyos", CONFIG, readback=CONFIG.replace(before, after))
        assert mismatch.comparison == "different"
        assert "vyos-ssh-listener-ownership-unverified" in mismatch.readback.issues
    with pytest.raises(ConfigError):
        merge(tree, parse("vyos", CONFIG.replace("accept-dad 1", "accept-dad 0")))
    with pytest.raises(ConfigError):
        translate("iosxe", tree)


@pytest.mark.parametrize(
    "command",
    [
        "set interfaces ethernet eth4 ipv6 accept-dad 3",
        "set interfaces ethernet eth4 ipv6 accept-dad -1",
        "set interfaces ethernet eth4 ipv6 accept-dad 01",
        "set interfaces ethernet eth4 ipv6 address autoconf extra",
        "set service ssh listen-address 192.0.2.4/24",
        "set service ssh vrf ../test",
        "set service ssh vrf default\nset service ssh vrf default",
        "set service ssh listen-address 2001:db8::1\nset service ssh listen-address 2001:db8:0::1",
        "set vrf name LAB protocols static route 2001:db8::/64 next-hop 2001:db8::1",
        "set vrf name LAB protocols static route6 2001:db8::/64 next-hop 192.0.2.2",
        "set vrf name LAB protocols static route 192.0.2.0/24 next-hop Null0",
        "set vrf name LAB protocols static route 192.0.2.44 next-hop 192.0.2.1",
        "set system ipv6 disable-forwarding\nset system ipv6 disable-forwarding",
        RA + "interval min 3\n" + RA + "interval max 3",
        RA + "interval min 31\n" + RA + "interval max 40",
        RA + "default-lifetime 39\n" + RA + "interval max 40",
        RA + "default-lifetime 9001",
        RA + "default-lifetime 1",
        RA + "interval min 2",
        RA + "interval max 1801",
        RA + "prefix 192.0.2.0/24",
        RA + "prefix 2001:db8::1/64",
        RA + "prefix 2001:db8::/64\n" + RA + "prefix 2001:db8::/64",
        PREFIX + "valid-lifetime 0",
        PREFIX + "valid-lifetime 4294967296",
        PREFIX + "valid-lifetime 500\n" + PREFIX + "preferred-lifetime 501",
        PREFIX + "valid-lifetime 100\n" + PREFIX + "preferred-lifetime infinity",
        PREFIX + "valid-lifetime 20\n" + PREFIX + "valid-lifetime 20",
    ],
)
def test_unqualified_or_conflicting_statements(command):
    with pytest.raises(ConfigError):
        parse("vyos", command)


@pytest.mark.parametrize(
    "command",
    [
        "set interfaces ethernet eth1 ipv6 accept-dad 0",
        "set interfaces ethernet eth1 ipv6 accept-dad 2",
        "set service ssh listen-address 2001:db8::1\nset service ssh listen-address 192.0.2.1",
        RA + "interval min 3\n" + RA + "interval max 4\n" + RA + "default-lifetime 4",
        RA + "interval max 1800\n" + RA + "interval min 1350\n" + RA + "default-lifetime 9000",
        RA + "prefix 2001:db8::/64",
        PREFIX + "valid-lifetime infinity\n" + PREFIX + "preferred-lifetime infinity",
        PREFIX + "valid-lifetime 4294967295\n" + PREFIX + "preferred-lifetime 0",
    ],
)
def test_limits_and_explicit_defaults_survive_translation(command):
    tree = parse("vyos", command)
    assert parse("vyos", translate("vyos", tree)) == tree
    require_valid(translate("vyos", tree))


def test_external_model_validates_before_rendering():
    tree = parse("vyos", CONFIG)
    ra = tree[ROOT]["vyos-management"]["ipv6-port"][0]["router-advert"]
    ra["interval-min"] = 27
    with pytest.raises(ConfigError):
        validate(tree)


@pytest.mark.parametrize(
    ("family", "key"), [("ip", "ipv4-forwarding-disabled"), ("ipv6", "ipv6-forwarding-disabled")]
)
def test_forwarding_switches_do_not_imply_other_family_or_global_routing(family, key):
    text = f"set system {family} disable-forwarding\n"
    tree = parse("vyos", text)
    assert tree[ROOT] == {"vyos-management": {"profile": "vyos", key: True}}
    assert translate("vyos", tree) == text
    for target in ("ios", "iosxe", "eos"):
        with pytest.raises(ConfigError):
            translate(target, tree)
    tree[ROOT]["vyos-management"][key] = False
    with pytest.raises(ConfigError):
        translate("vyos", tree)
