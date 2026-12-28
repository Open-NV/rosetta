"""Protocol scope, role and unit checks independent of the generated baselines."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate

FIXTURES = Path(__file__).parents[2] / "fixtures"


def research(platform, name):
    cases = json.loads((FIXTURES / "research" / f"{platform}.json").read_text())
    return next(row["native"] for row in cases if row["id"] == name)


def roundtrip(profile, native):
    candidate = parse(profile, native)
    assert parse(profile, translate(profile, candidate)) == candidate
    return candidate[ROOT]


def test_shared_address_has_separate_default_and_vrf_scopes():
    native = "ip pim rp-address 192.0.2.100 BLUE override\n" + research(
        "iosxe", "iosxe-multicast-vrf"
    )
    data = roundtrip("iosxe", native)
    assert data["multicast"] == {
        "profile": "iosxe",
        "multicast-instance": [
            {
                "vrf": "default",
                "family": "ipv4",
                "static-rp": [{"address": "192.0.2.100", "group-list": "BLUE", "override": True}],
            },
            {
                "vrf": "LAB-RED",
                "family": "ipv4",
                "routing": "enabled",
                "static-rp": [{"address": "192.0.2.100"}],
            },
        ],
    }
    with pytest.raises(ConfigError):
        translate("ios", {ROOT: data})


def test_multiple_sources_keep_group_and_interface_identity():
    data = roundtrip(
        "ios",
        """interface Vlan200
 ip pim sparse-mode
 ip igmp version 3
 ip igmp join-group 232.10.10.1 source 192.0.2.1
 ip igmp join-group 232.10.10.1 source 192.0.2.2
 ip igmp static-group 239.10.10.2
interface Vlan201
 ip igmp join-group 232.10.10.1 source 192.0.2.2
""",
    )
    first, second = data["multicast"]["multicast-instance"][0]["multicast-link"]
    assert first["multicast-group"] == [
        {"address": "232.10.10.1", "kind": "join-group", "source": ["192.0.2.1", "192.0.2.2"]},
        {"address": "239.10.10.2", "kind": "static-group"},
    ]
    assert second["interface"] == "Vlan201"
    assert second["multicast-group"][0]["source"] == ["192.0.2.2"]


def test_mdt_selector_and_group_have_distinct_owners():
    native = research("ios", "ios-mvpn-default-mdt")
    data = roundtrip("ios", native)
    assert (
        data["network-instances"]["network-instance"][0]["config"]["ios-mdt-default"] == "239.1.1.1"
    )
    assert data["routing"]["bgp"]["config"] == {"local-as": 64512, "ios-ipv4-mdt": True}
    with pytest.raises(ConfigError):
        parse("ios", native.replace("239.1.1.1", "192.0.2.10"))
    with pytest.raises(ConfigError):
        translate("iosxe", {ROOT: data})
    xr = roundtrip("iosxr", research("iosxr", "iosxr-vpn-multicast-mdt-data"))
    assert xr["multicast"]["multicast-instance"] == [
        {
            "vrf": "LAB-CUSTOMER-A",
            "family": "ipv4",
            "mdt-data": "232.200.10.0/24",
            "all-interfaces": True,
            "mdt-source": "Loopback0",
            "immediate-switch": True,
        }
    ]


def test_xr_mld_and_igmp_limits_do_not_overwrite_each_other():
    text = research("iosxr", "iosxr-igmp-group-cap") + research(
        "iosxr", "iosxr-mld-interface-group-cap"
    )
    igmp, mld = roundtrip("iosxr", text)["multicast"]["multicast-instance"]
    assert (igmp["family"], igmp["max-groups"], igmp["multicast-link"][0]["max-groups"]) == (
        "ipv4",
        4000,
        3000,
    )
    assert (mld["family"], mld["max-groups"], mld["multicast-link"][0]["max-groups"]) == (
        "ipv6",
        2000,
        1500,
    )


def test_nxos_multiword_features_are_explicit_and_ordered():
    data = roundtrip("nxos", research("nxos", "nxos-mvpn-enable"))
    assert data["system"]["config"]["nxos-feature"] == ["bgp", "pim", "mvpn", "mpls l3vpn"]
    with pytest.raises(ConfigError):
        parse("nxos", "feature mpls l3vpn extra\n")
    tree = roundtrip("nxos", "vlan configuration 140\n no ip igmp snooping\n")
    assert tree["multicast"]["snooping-vlan"] == [{"vlan-id": 140, "enabled": False}]


def test_managed_xe_does_not_inherit_unqualified_iosxe_forms():
    data = roundtrip("iosxe_sdwan", "ip igmp ssm-map query dns\n")
    assert data["multicast"]["multicast-instance"] == [
        {"family": "ipv4", "vrf": "default", "ssm-map-query-dns": True}
    ]
    with pytest.raises(ConfigError):
        translate("iosxe", {ROOT: data})
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", research("iosxe", "iosxe-pim-rp"))


def test_catalyst_querier_ranges_and_scope():
    data = roundtrip("iosxe", research("iosxe", "iosxe-igmp-snooping-two-vlans"))
    one, two = data["multicast"]["snooping-vlan"]
    assert one == {
        "vlan-id": 121,
        "querier": True,
        "querier-version": 1,
        "querier-address": "192.0.2.1",
        "querier-max-response-time": 25,
        "querier-query-interval": 120,
        "querier-expiry": 255,
    }
    assert two == {
        "vlan-id": 122,
        "querier": True,
        "querier-version": 2,
        "querier-address": "192.0.2.2",
        "querier-tcn-count": 4,
        "querier-tcn-interval": 10,
    }
    assert (
        roundtrip("iosxe", research("iosxe", "iosxe-igmp-snooping-querier-off"))["multicast"][
            "snooping-vlan"
        ][0]["querier"]
        is False
    )


@pytest.mark.parametrize(
    "tail",
    [
        "address 239.1.1.1",
        "max-response-time 26",
        "query-interval 18001",
        "timer expiry 59",
        "timer expiry 301",
        "version 3",
        "tcn query interval 0",
        "tcn query count 11",
        "192.0.2.5",
    ],
)
def test_bad_querier_does_not_fall_back_to_enable(tail):
    with pytest.raises(ConfigError):
        parse("iosxe", "ip igmp snooping vlan 130 querier " + tail + "\n")


def test_proxy_and_static_rpf_are_separate_from_unicast():
    text = research("vyos", "vyos-igmp-proxy-upstream-downstream")
    text += "set protocols static mroute 203.0.113.0/24 interface eth1 distance 90\n"
    data = roundtrip("vyos", text)["multicast"]
    assert data["proxy-interface"][0]["alt-subnet"] == ["198.51.100.0/24"]
    assert data["multicast-route"] == [
        {"prefix": "203.0.113.0/24", "via": "interface", "next-hop": "eth1", "distance": 90}
    ]
    with pytest.raises(ConfigError):
        parse("vyos", text.replace("downstream", "upstream"))


def test_mld_milliseconds_and_igmp_deciseconds_are_distinct():
    text = "set protocols pim interface eth1 igmp query-max-response-time 120\nset protocols pim6 interface eth1 mld max-response-time 12000\n"
    data = roundtrip("vyos", text)
    v4, v6 = data["multicast"]["multicast-instance"]
    assert v4["multicast-link"][0]["response-deciseconds"] == 120
    assert v6["multicast-link"][0]["response-milliseconds"] == 12000
    with pytest.raises(ConfigError):
        parse("vyos", research("vyos", "vyos-pim6-mld-listener"))
    assert "vyos-mld-response-time-commit-risk" in check_device("vyos", text).candidate.issues


@pytest.mark.parametrize(
    ("profile", "text"),
    [
        ("ios", "ip pim rp-address 239.1.1.1"),
        ("ios", "ip pim rp-address 0.0.0.0"),
        ("ios", "ip pim vrf default rp-address 192.0.2.1"),
        ("ios", "ip pim rp-address 192.0.2.1\nip pim rp-address 192.0.2.1 SCOPED"),
        ("ios", "ip msdp peer 239.10.1.1 connect-source Loopback0"),
        ("ios", "interface Vlan10\n ip igmp static-group 192.0.2.1"),
        (
            "ios",
            "interface Vlan10\n ip igmp version 2\n ip igmp join-group 232.1.2.3 source 192.0.2.1",
        ),
        ("ios", "interface Vlan10\n ip igmp join-group 232.1.2.3 source 239.1.1.2"),
        (
            "ios",
            "interface Vlan10\n ip igmp join-group 232.1.2.3\n ip igmp join-group 232.1.2.3 source 192.0.2.1",
        ),
        ("iosxr", "router mld\n interface Loopback0\n  static-group 239.1.1.1"),
        ("iosxr", "router mld\n interface Loopback0\n  version 3"),
        ("iosxr", "multicast-routing\n vrf RED\n  address-family ipv4\n   mdt data 192.0.2.0/24"),
        ("nxos", "vlan configuration 4095\n ip igmp snooping"),
        ("iosxe", "ip igmp snooping vlan 1003 querier"),
        ("eos", "router multicast\n   ipv4"),
        (
            "eos",
            "router pim sparse-mode\n   ipv4\n      rp address 192.0.2.2\n      rp address 192.0.2.2 239.10.0.0/16",
        ),
        ("eos", "router multicast\n   ipv6\n      routing"),
        ("vyos", "set protocols pim6 interface eth0 mld max-response-time 6553501"),
        ("vyos", "set protocols pim6 interface eth0 mld last-member-query-interval 99"),
        (
            "vyos",
            "set protocols pim6 interface eth0 mld version 1\nset protocols pim6 interface eth0 mld join ff3e::12 source 2001:db8::10",
        ),
        ("vyos", "set protocols pim rp address 192.0.2.10 group 224.0.0.0/3"),
        ("vyos", "set protocols pim rp address 2001:db8::10 group 239.1.0.0/16"),
        ("vyos", "set protocols pim interface eth0 igmp query-interval 1801"),
        ("vyos", "set protocols pim interface eth0 igmp query-max-response-time 9"),
        ("vyos", "set protocols pim interface eth0 igmp version 1"),
        (
            "vyos",
            "set protocols pim interface eth0 igmp join 232.10.10.1 source-address 192.0.2.10\nset protocols pim interface eth0 igmp join 232.10.10.1 source-address 192.0.2.10",
        ),
    ],
)
def test_invalid_multicast_scope_values_and_conflicts(profile, text):
    with pytest.raises(ConfigError):
        parse(profile, text + "\n")


def test_profile_loss_and_ambiguous_partial_merge_are_rejected():
    model = parse("iosxe", research("iosxe", "iosxe-pim-rp"))
    bad = deepcopy(model)
    bad[ROOT]["multicast"]["multicast-instance"][0]["static-rp"][0]["group-prefix"] = [
        "239.1.0.0/16"
    ]
    with pytest.raises(ConfigError):
        validate(bad)
    with pytest.raises(ConfigError):
        merge(parse("iosxe", "ip pim ssm default\n"), model)
    assert merge(model, model) == model


def test_console_guard_even_when_live_comparison_is_identical():
    native = "line vty 0 4\n transport input ssh\n exec-timeout 5 0\n"
    report = check_device("ios", native, readback=native)
    assert report.comparison == "identical"
    assert report.candidate.issues == ("console-access-review-required",)
    assert not report.passed_offline_checks
