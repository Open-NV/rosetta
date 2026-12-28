from types import SimpleNamespace

import pytest

from opennv_rosetta.ios_nat64 import Projection, render, validate
from opennv_rosetta.model import ConfigError


def stmt(command, *parents):
    return SimpleNamespace(command=command, parents=parents)


IOS_DYNAMIC = [
    "nat64 prefix stateful 2001:db8:64::/96",
    "nat64 v4 pool pool1 198.51.100.40 198.51.100.55",
    "nat64 v6v4 list NAT64-ACL pool pool1 overload",
]


def test_classic_ios_dynamic_pat_round_trip():
    p = Projection("ios")
    for command in IOS_DYNAMIC:
        assert p.consume(stmt(command))
    data = p.data()
    assert data == {
        "profile": "ios",
        "stateful-prefix": {"network": "2001:db8:64::/96"},
        "pool": [{"name": "pool1", "start": "198.51.100.40", "end": "198.51.100.55"}],
        "dynamic-mapping": [{"acl": "NAT64-ACL", "pool": "pool1", "overload": True}],
    }
    assert render("ios", data) == "\n".join(IOS_DYNAMIC) + "\n"


def test_classic_ios_dynamic_non_pat_and_static_mapping():
    p = Projection("ios")
    for command in [
        "nat64 prefix stateful 2001:db8:1::/96",
        "nat64 v4 pool POOL-A 198.51.100.8 198.51.100.9",
        "nat64 v6v4 list ACL-A pool POOL-A",
        "nat64 v6v4 static 2001:db8:2::100 198.51.100.10",
    ]:
        assert p.consume(stmt(command))
    data = p.data()
    assert "overload" not in data["dynamic-mapping"][0]
    assert data["static-mapping"] == [{"ipv6": "2001:db8:2::100", "ipv4": "198.51.100.10"}]


def test_xe_vrf_aware_pat_is_scoped_and_round_trips():
    commands = [
        "nat64 prefix stateful 2001:db8:77::/96 vrf 77",
        "nat64 v4 pool pool77 198.51.100.64 198.51.100.79",
        "nat64 v6v4 list ACL77 pool pool77 vrf 77 overload match-in-vrf",
    ]
    p = Projection("iosxe")
    for command in commands:
        assert p.consume(stmt(command))
    data = p.data()
    assert data["stateful-prefix"]["vrf"] == "77"
    assert data["dynamic-mapping"][0]["match-in-vrf"] is True
    assert render("iosxe", data) == "\n".join(commands) + "\n"


def test_xe_global_static_mapping():
    p = Projection("iosxe")
    assert p.consume(stmt("nat64 prefix stateful 2001:db8:9::/96"))
    assert p.consume(stmt("nat64 v6v4 static 2001:DB8:6100::77 198.51.100.1"))
    assert p.data()["static-mapping"][0] == {
        "ipv6": "2001:db8:6100::77",
        "ipv4": "198.51.100.1",
    }


def test_c8000v_uppercase_cli_prefix_and_static_host_normalize():
    p = Projection("iosxe")
    assert p.consume(stmt("nat64 prefix stateful 2001:DB8:64::/96"))
    assert p.consume(stmt("nat64 v4 pool LAB-V4 198.51.100.20 198.51.100.30"))
    assert p.consume(stmt("nat64 v6v4 list LAB-NAT64 pool LAB-V4 overload"))
    assert p.consume(stmt("nat64 v6v4 static 2001:DB8:6100::77 198.51.100.77"))
    assert p.data()["stateful-prefix"] == {"network": "2001:db8:64::/96"}
    assert p.data()["static-mapping"] == [{"ipv6": "2001:db8:6100::77", "ipv4": "198.51.100.77"}]


def test_native_cli_prefix_with_host_bits_cannot_silently_change():
    with pytest.raises(ConfigError):
        Projection("ios").consume(stmt("nat64 prefix stateful 2001:DB8:1::1/96"))


def test_overlapping_nat64_pool_ranges_are_not_rejected_without_documented_rule():
    p = Projection("ios")
    assert p.consume(stmt("nat64 v4 pool pool1 198.51.100.1 198.51.100.10"))
    assert p.consume(stmt("nat64 v4 pool pool2 198.51.100.10 198.51.100.20"))
    assert len(p.data()["pool"]) == 2


@pytest.mark.parametrize("profile", ["iosxr", "iosxe_sdwan", "nxos", "eos", "sonic", "vyos"])
def test_wrong_profiles_are_rejected(profile):
    with pytest.raises(ConfigError):
        Projection(profile)


@pytest.mark.parametrize(
    "profile,command",
    [
        ("ios", "nat64 prefix stateful 2001:db8:1::/96 vrf blue"),
        ("ios", "nat64 v6v4 list ACL1 pool pool1 vrf 1 overload match-in-vrf"),
        ("iosxe", "nat64 v6v4 list ACL1 pool pool1 vrf 1 overload"),
        ("iosxe", "nat64 v6v4 list ACL1 pool pool1 match-in-vrf"),
        ("ios", "nat64 v4 pool pool1 198.51.100.10 198.51.100.1"),
        ("ios", "nat64 v4 pool pool1 198.51.100.10 198.51.100.300"),
        ("ios", "nat64 prefix stateful 2001:db8::/95"),
        ("ios", "nat64 v6v4 static 2001:db8::1 198.51.100.1 extra"),
        ("ios", "nat64 service ftp"),
        ("ios", "nat64 v4 pool pool1 198.51.100.1 198.51.100.2 prefix-length 24"),
    ],
)
def test_malformed_or_wrong_scope_forms_fail_closed(profile, command):
    with pytest.raises(ConfigError):
        Projection(profile).consume(stmt(command))


def test_non_global_statements_are_not_consumed():
    p = Projection("ios")
    assert not p.consume(stmt("nat64 enable", "interface GigabitEthernet0/0"))
    assert not p.consume(stmt("permit ipv6 2001:db8::/96 any", "ipv6 access-list ACL1"))


def test_duplicate_pool_prefix_mapping_and_static_conflicts_rejected():
    p = Projection("ios")
    assert p.consume(stmt("nat64 prefix stateful 2001:db8::/96"))
    with pytest.raises(ConfigError):
        p.consume(stmt("nat64 prefix stateful 2001:db8:1::/96"))
    assert p.consume(stmt("nat64 v4 pool pool1 198.51.100.1 198.51.100.4"))
    with pytest.raises(ConfigError):
        p.consume(stmt("nat64 v4 pool pool1 198.51.100.10 198.51.100.11"))
    assert p.consume(stmt("nat64 v6v4 list ACL1 pool pool1"))
    with pytest.raises(ConfigError):
        p.consume(stmt("nat64 v6v4 list ACL1 pool pool1 overload"))
    assert p.consume(stmt("nat64 v6v4 static 2001:db8::1 198.51.100.20"))
    with pytest.raises(ConfigError):
        p.consume(stmt("nat64 v6v4 static 2001:db8::1 198.51.100.21"))


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "ios", "stateful-prefix": {"network": "2001:db8::1/96"}},
        {"profile": "ios", "pool": [{"name": "p", "start": "198.51.100.2", "end": "198.51.100.1"}]},
        {
            "profile": "ios",
            "pool": [{"name": "p", "start": "198.51.100.1", "end": "198.51.100.2"}],
            "dynamic-mapping": [{"acl": "A", "pool": "missing"}],
        },
        {"profile": "ios", "stateful-prefix": {"network": "2001:db8::/96", "vrf": "blue"}},
        {
            "profile": "iosxe",
            "pool": [{"name": "p", "start": "198.51.100.1", "end": "198.51.100.2"}],
            "dynamic-mapping": [{"acl": "A", "pool": "p", "vrf": "blue"}],
        },
        {
            "profile": "iosxe",
            "stateful-prefix": {"network": "2001:db8::/96", "vrf": "blue"},
            "pool": [{"name": "p", "start": "198.51.100.1", "end": "198.51.100.2"}],
            "dynamic-mapping": [
                {"acl": "A", "pool": "p", "vrf": "red", "overload": True, "match-in-vrf": True}
            ],
        },
        {
            "profile": "ios",
            "stateful-prefix": {"network": "2001:db8:1::/96"},
            "static-mapping": [{"ipv6": "2001:db8:1::1", "ipv4": "198.51.100.1"}],
        },
        {
            "profile": "ios",
            "static-mapping": [
                {"ipv6": "2001:db8::1", "ipv4": "198.51.100.1"},
                {"ipv6": "2001:db8::2", "ipv4": "198.51.100.1"},
            ],
        },
        {"profile": {}, "pool": []},
        {
            "profile": "ios",
            "pool": [{"name": "p", "start": "198.51.100.1", "end": "198.51.100.2"}],
            "dynamic-mapping": [{"acl": "A", "pool": []}],
        },
    ],
)
def test_direct_model_validation_rejects_invalid_data(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_static_mapping_requires_exactly_canonical_address_text():
    with pytest.raises(ConfigError):
        validate(
            {"profile": "ios", "static-mapping": [{"ipv6": "2001:0db8::1", "ipv4": "198.51.100.1"}]}
        )


def test_static_mapping_outside_synthesis_prefix_is_required():
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": "ios",
                "stateful-prefix": {"network": "2001:db8:64::/96"},
                "static-mapping": [{"ipv6": "2001:db8:64::1", "ipv4": "198.51.100.1"}],
            }
        )


def test_vrf_mapping_requires_matching_vrf_prefix_and_static_mapping_is_forbidden():
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": "iosxe",
                "pool": [{"name": "p", "start": "198.51.100.1", "end": "198.51.100.2"}],
                "dynamic-mapping": [
                    {"acl": "A", "pool": "p", "vrf": "77", "overload": True, "match-in-vrf": True}
                ],
            }
        )
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": "iosxe",
                "stateful-prefix": {"network": "2001:db8::/96", "vrf": "77"},
                "static-mapping": [{"ipv6": "2001:db9::1", "ipv4": "198.51.100.1"}],
            }
        )


def test_render_rejects_cross_profile_data():
    data = {
        "profile": "iosxe",
        "pool": [{"name": "pool1", "start": "198.51.100.1", "end": "198.51.100.2"}],
    }
    with pytest.raises(ConfigError):
        render("ios", data)
