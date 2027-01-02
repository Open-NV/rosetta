"""Keep the ACL, routed exit, translation address and VRF independent on Cisco WANs."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate
from opennv_rosetta.references import check_references

BASE = Path(__file__).parents[2]
PROFILES = ("ios", "iosxe")
CASES = {
    r["id"]: r["native"]
    for p in PROFILES
    for r in json.loads((BASE / f"fixtures/research/{p}.json").read_text())
    if r["id"].endswith(
        ("-nat44-dual-wan-route-map", "-nat44-destination-pools", "-nat44-route-map-overlap")
    )
}
REVIEW = "nat44-route-map-selection-and-return-path-review-required"
MISMATCH = "nat44-match-and-address-interface-differ-review-required"


def verify(profile, case):
    raw = CASES[f"{profile}-nat44-{case}"]
    model = parse(profile, raw)
    assert not check_references(model)
    rendered = translate(profile, model)
    assert parse(profile, rendered) == model
    check = check_device(profile, raw, readback=rendered)
    assert check.comparison in ("identical", "equivalent-model")
    assert check.candidate.issues == check.readback.issues == (REVIEW,)
    assert not check.passed_offline_checks
    return raw, model, rendered


@pytest.mark.parametrize("profile", PROFILES)
def test_dual_wan_shared_numbered_acl_and_distinct_exit_selection(profile):
    raw, model, text = verify(profile, "dual-wan-route-map")
    device = model[ROOT]
    maps = device["routing-policy"]["route-map"]
    rules = device["nat44"]["dynamic-mapping"]
    assert len(maps) == len(rules) == 2
    for i, name in enumerate(("PRIMARY", "BACKUP"), 1):
        port = f"GigabitEthernet0/{i}"
        assert rules[i - 1] == {
            "position": i,
            "route-map": name,
            "interface": port,
            "overload": True,
        }
        assert maps[i - 1] == {
            "name": name,
            "statement": [
                {
                    "sequence": 10,
                    "action": "permit",
                    "nat-match": {"interface": port, "access-list": "101"},
                }
            ],
        }
        assert text.index(f"route-map {name} permit") < text.index(
            f"ip nat inside source route-map {name}"
        )
    drift = raw.replace("match interface GigabitEthernet0/1", "match interface GigabitEthernet0/2")
    result = check_device(profile, raw, readback=drift)
    assert result.comparison == "different" and MISMATCH in result.readback.issues
    assert parse(profile, translate(profile, parse(profile, drift))) == parse(profile, drift)
    with pytest.raises(ConfigError, match="forwarding policies"):
        merge(parse(profile, drift), model)
    inside = raw.replace(
        "PRIMARY interface GigabitEthernet0/1", "PRIMARY interface GigabitEthernet0/0"
    )
    issues = check_device(profile, inside).candidate.issues
    assert MISMATCH in issues and "nat44-overload-uses-inside-address-review-required" in issues


@pytest.mark.parametrize("profile", PROFILES)
def test_pool_rules_before_maps_preserve_exceptions_and_overload(profile):
    raw, model, text = verify(profile, "destination-pools")
    first, second = model[ROOT]["nat44"]["dynamic-mapping"]
    assert first == {"position": 1, "route-map": "TO-PARTNER", "pool": "PARTNER-POOL"}
    assert second == {
        "position": 2,
        "route-map": "TO-INTERNET",
        "pool": "INTERNET-POOL",
        "overload": True,
    }
    deny, permit = model[ROOT]["routing-policy"]["route-map"][1]["statement"]
    assert deny == {"action": "deny", "sequence": 10, "nat-match": {"access-list": "PARTNER"}}
    assert permit["nat-match"] == {"interface": "GigabitEthernet0/1", "access-list": "OFFICE"}
    assert text.index("route-map TO-INTERNET deny") < text.index("route-map TO-INTERNET permit")
    for changed in (
        raw.replace("TO-INTERNET deny", "TO-INTERNET permit"),
        raw.replace("pool PARTNER-POOL\n", "pool INTERNET-POOL\n"),
        raw.replace("INTERNET-POOL overload", "INTERNET-POOL"),
        raw.replace("match ip address OFFICE", "match ip address PARTNER"),
    ):
        assert check_device(profile, raw, readback=changed).comparison == "different"


def test_same_map_separate_vrfs_and_duplicate_rule_guard():
    raw, model, _ = verify("iosxe", "route-map-overlap")
    rules = model[ROOT]["nat44"]["dynamic-mapping"]
    assert [(r["route-map"], r["vrf"]) for r in rules] == [
        ("NAT-WAN", "BLUE"),
        ("NAT-WAN", "GREEN"),
    ]
    with pytest.raises(ConfigError):
        parse("iosxe", raw.replace("vrf GREEN overload", "vrf BLUE overload"))
    assert (
        check_device(
            "iosxe", raw, readback=raw.replace("vrf GREEN overload", "overload")
        ).comparison
        == "different"
    )


def test_route_map_and_acl_selectors_with_same_name_are_distinct():
    raw = """ip access-list standard LAN
 10 permit 192.0.2.0 0.0.0.255
!
route-map LAN permit 10
 match ip address LAN
!
ip nat inside source route-map LAN pool ONE
ip nat inside source list LAN pool TWO
"""
    model = parse("iosxe", raw)
    one, two = model[ROOT]["nat44"]["dynamic-mapping"]
    assert one["route-map"] == two["access-list"] == "LAN"
    assert "route-map" not in two and "access-list" not in one
    assert parse("iosxe", translate("iosxe", model)) == model
    assert [r.code for r in check_references(model)] == ["nat-address-pool"] * 2


def test_references_report_each_missing_dependency():
    raw = "ip nat inside source route-map NAT interface GigabitEthernet0/1 overload\n"
    assert {r.code for r in check_references(parse("iosxe", raw))} == {
        "nat-route-map",
        "nat-egress-interface",
    }
    raw += "route-map NAT permit 10\n match ip address LAN\n match interface GigabitEthernet0/2\n"
    assert {r.code for r in check_references(parse("iosxe", raw))} == {
        "nat-match-access-list",
        "nat-match-interface",
        "nat-egress-interface",
    }


@pytest.mark.parametrize("platform", ["iosxe_sdwan", "nxos", "eos", "iosxr", "sonic", "vyos"])
def test_no_implicit_retargeting_to_other_nat_dialects(platform):
    with pytest.raises(ConfigError):
        parse(platform, "ip nat inside source route-map WAN pool PUBLIC overload\n")
    with pytest.raises(ConfigError):
        translate(platform, parse("iosxe", CASES["iosxe-nat44-dual-wan-route-map"]))


@pytest.mark.parametrize(
    "body",
    [
        "",
        " match interface GigabitEthernet0/1\n",
        " match ip address prefix-list LAN\n",
        " match ip address LAN\n set ip next-hop 198.51.100.3\n",
        " match ip address LAN\n set local-preference 200\n",
        " match ip address LAN\n match ip address PARTNER\n",
        " match ip address LAN\n match interface GigabitEthernet0/1\n match interface GigabitEthernet0/2\n",
        " match ip address LAN\n match interface invalid\n",
    ],
)
def test_reject_ambiguous_or_unsupported_selector_bodies(body):
    raw = f"route-map WAN permit 10\n{body}!\nip nat inside source route-map WAN pool EXTERNAL\n"
    with pytest.raises(ConfigError):
        parse("iosxe", raw)


def test_structured_input_cannot_orphan_or_mix_nat_policy():
    model = parse("iosxe", CASES["iosxe-nat44-dual-wan-route-map"])
    for kind in ("orphan", "dual", "set", "empty", "attachment"):
        changed = deepcopy(model)
        device = changed[ROOT]
        statement = device["routing-policy"]["route-map"][0]["statement"][0]
        if kind == "orphan":
            del device["nat44"]
        elif kind == "dual":
            device["nat44"]["dynamic-mapping"][0]["access-list"] = "101"
        elif kind == "set":
            statement["local-preference"] = 300
        elif kind == "empty":
            del statement["nat-match"]["access-list"]
        else:
            device["interfaces"]["interface"][0]["config"]["pbr-attachment"] = [
                {"family": "ipv4", "profile": "iosxe", "route-map": "PRIMARY"}
            ]
        with pytest.raises(ConfigError):
            translate("iosxe", changed)
