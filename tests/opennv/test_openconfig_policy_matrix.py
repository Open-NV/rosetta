"""Cross-platform OpenConfig checks for IOS XE BGP prefix policies."""

from pathlib import Path

import pytest

from opennv_rosetta import parse, translate
from opennv_rosetta.openconfig import INSTANCES, from_openconfig, to_openconfig

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
IPV4 = (EXAMPLES / "iosxe-bgp-filters.cfg").read_text(encoding="utf-8")
IPV6 = """\
ipv6 prefix-list V6-DENY seq 10 permit 2001:db8:10::/48
ipv6 prefix-list V6-DENY seq 20 permit 2001:db8:20::/48 le 64
ipv6 prefix-list V6-ALLOW seq 10 permit 2001:db8:30::/48
ipv6 prefix-list V6-ALLOW seq 20 permit 2001:db8:40::/48
ipv6 prefix-list V6-LOCAL seq 10 permit 2001:db8:50::/48
ipv6 prefix-list V6-LOCAL seq 20 permit 2001:db8:60::/48 le 64
route-map V6-FROM deny 10
 match ipv6 address prefix-list V6-DENY
route-map V6-FROM permit 20
 match ipv6 address prefix-list V6-ALLOW
route-map V6-TO permit 10
 match ipv6 address prefix-list V6-LOCAL
router bgp 64512
 bgp router-id 192.0.2.101
 neighbor 192.0.2.102 remote-as 64513
 address-family ipv6
  neighbor 192.0.2.102 activate
  neighbor 192.0.2.102 route-map V6-FROM in
  neighbor 192.0.2.102 route-map V6-TO out
 exit-address-family
!
"""
DESTINATIONS = ("ios", "iosxe", "iosxe_sdwan", "nxos", "eos", "vyos", "iosxr", "sonic")


def _protocol(data):
    instance = next(row for row in data[INSTANCES]["network-instance"] if row["name"] == "default")
    return next(
        row
        for row in instance["protocols"]["protocol"]
        if row["config"]["identifier"] == "openconfig-policy-types:BGP"
    )


def _prefix_sets(data):
    sets = data["openconfig-routing-policy:routing-policy"]["defined-sets"]["prefix-sets"][
        "prefix-set"
    ]
    result = {}
    for prefix_set in sets:
        name = prefix_set["config"]["name"]
        result[name] = {
            (row["config"]["ip-prefix"], row["config"]["masklength-range"])
            for row in prefix_set["prefixes"]["prefix"]
        }
    return result


def _policy_statements(data):
    definitions = data["openconfig-routing-policy:routing-policy"]["policy-definitions"][
        "policy-definition"
    ]
    result = {}
    for definition in definitions:
        name = definition["config"]["name"]
        statements = {}
        for statement in definition["statements"]["statement"]:
            config = statement["config"]
            statement_name = config["name"]
            statements[statement_name] = (
                statement["conditions"]["match-prefix-set"]["config"]["prefix-set"],
                statement["actions"]["config"]["policy-result"],
            )
        result[name] = statements
    return result


def _assert_af_policy_names(data, afi_safi, imported, exported):
    bgp = _protocol(data)["bgp"]
    neighbor = bgp["neighbors"]["neighbor"][0]
    af = next(
        row
        for row in neighbor["afi-safis"]["afi-safi"]
        if row["config"]["afi-safi-name"] == afi_safi
    )
    applied = af["apply-policy"]["config"]
    assert applied["import-policy"] == [imported]
    assert applied["export-policy"] == [exported]
    assert applied["default-import-policy"] == applied["default-export-policy"] == "REJECT_ROUTE"


@pytest.mark.parametrize(
    ("native", "afi_safi", "imported", "exported", "prefix_sets", "statements"),
    [
        (
            IPV4,
            "openconfig-bgp-types:IPV4_UNICAST",
            "FROM-PARTNER",
            "TO-PARTNER",
            {
                "BLOCKED": {("203.0.113.128/25", "25..32")},
                "PARTNER": {("203.0.113.0/24", "25..26")},
                "LOCAL": {("198.51.100.0/25", "exact")},
            },
            {
                "FROM-PARTNER": {
                    "10": ("BLOCKED", "REJECT_ROUTE"),
                    "20": ("PARTNER", "ACCEPT_ROUTE"),
                },
                "TO-PARTNER": {"10": ("LOCAL", "ACCEPT_ROUTE")},
            },
        ),
        (
            IPV6,
            "openconfig-bgp-types:IPV6_UNICAST",
            "V6-FROM",
            "V6-TO",
            {
                "V6-DENY": {
                    ("2001:db8:10::/48", "exact"),
                    ("2001:db8:20::/48", "48..64"),
                },
                "V6-ALLOW": {
                    ("2001:db8:30::/48", "exact"),
                    ("2001:db8:40::/48", "exact"),
                },
                "V6-LOCAL": {
                    ("2001:db8:50::/48", "exact"),
                    ("2001:db8:60::/48", "48..64"),
                },
            },
            {
                "V6-FROM": {
                    "10": ("V6-DENY", "REJECT_ROUTE"),
                    "20": ("V6-ALLOW", "ACCEPT_ROUTE"),
                },
                "V6-TO": {"10": ("V6-LOCAL", "ACCEPT_ROUTE")},
            },
        ),
    ],
    ids=["ipv4", "ipv6"],
)
def test_iosxe_bgp_policy_openconfig_round_trips_to_all_supported_cli_targets(
    native, afi_safi, imported, exported, prefix_sets, statements
):
    source_data = to_openconfig(parse("iosxe", native), platform="iosxe")
    assert _prefix_sets(source_data) == prefix_sets
    assert _policy_statements(source_data) == statements
    _assert_af_policy_names(source_data, afi_safi, imported, exported)

    for target in DESTINATIONS:
        candidate = from_openconfig(source_data, platform=target)
        raw = translate(target, candidate)
        restored = to_openconfig(parse(target, raw), platform=target)
        assert restored == source_data, target

    source_candidate = from_openconfig(source_data, platform="iosxe")
    source_raw = translate("iosxe", source_candidate)
    assert to_openconfig(parse("iosxe", source_raw), platform="iosxe") == source_data
