import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, merge, parse, translate
from opennv_rosetta.vyos_paths import require_valid

PLATFORMS = ["ios", "iosxe", "iosxe_sdwan", "nxos", "eos", "vyos", "sonic"]


@pytest.mark.parametrize("target", PLATFORMS)
@pytest.mark.parametrize("source", PLATFORMS)
def test_ordered_deny_plus_permit_translations(source, target):
    prefix = """ip prefix-list A seq 20 permit 192.0.2.0/24 ge 25 le 32
ip prefix-list A seq 10 deny 192.0.2.128/25 le 30
ipv6 prefix-list A seq 10 permit 2001:db8::/32 le 64"""
    doc = parse("ios", prefix)
    rules = doc[ROOT]["routing-policy"]["prefix-list"][0]["rule"]
    assert [r["sequence"] for r in rules] == [10, 20]
    from_source = parse(source, translate(source, doc))
    rendered = translate(target, from_source)
    assert parse(target, rendered) == doc
    if target == "vyos":
        assert require_valid(rendered).valid


@pytest.mark.parametrize(
    ("platform", "native"),
    [
        ("ios", "ip prefix-list A seq 0 permit 203.0.113.0/24"),
        ("ios", "ip prefix-list A seq 4294967295 permit 203.0.113.0/24"),
        ("ios", "ip prefix-list A seq 1 permit 203.0.113.0/24 ge 24"),
        ("ios", "ip prefix-list A seq 1 permit 203.0.113.0/24 le 23"),
        ("ios", "ip prefix-list A seq 1 permit 203.0.113.0/24 ge 26 le 25"),
        ("ios", "ip prefix-list A seq 1 permit 203.0.113.0/24 ge 26 le 33"),
        ("ios", "ip prefix-list A seq 1 permit 2001:db8::/32"),
        ("ios", "ipv6 prefix-list A seq 1 permit 2001:db8::/32 le 129"),
        ("ios", "ipv6 prefix-list A seq 1 permit 2001:db8::/32 ge 40 ge 48"),
        ("ios", "ip prefix-list A seq 1 permit 0.0.0.0/0\nip prefix-list A seq 1 deny 10.0.0.0/8"),
        ("nxos", "ip prefix-list A seq 1 permit 0.0.0.0/0 eq 24 le 25"),
        ("vyos", "set policy prefix-list A rule 1 action permit"),
        ("vyos", "set policy prefix-list A rule 1 prefix 203.0.113.0/24"),
        ("vyos", "set policy prefix-list A rule 65536 prefix 203.0.113.0/24"),
        ("iosxr", "prefix-set A\n 0.0.0.0/0"),
        ("iosxr", "prefix-set A\n 0.0.0.0/0,\nend-set"),
        ("iosxr", "prefix-set A\n 0.0.0.0/0\n 192.0.2.0/24\nend-set"),
        ("iosxr", "prefix-set A\n 0.0.0.0/0,\nhostname BAD\nend-set"),
        ("iosxr", "prefix-set A\nend-set"),
        ("iosxr", "end-set"),
        (
            "sonic",
            '{"PREFIX_LIST":{"A|2001:db8::/32":{"family":"IPv4","seq":"10","action":"permit"}}}',
        ),
    ],
)
def test_reject_incomplete_or_conflicting_prefix_sets(platform, native):
    with pytest.raises(ConfigError):
        parse(platform, native)


def test_no_conversion_between_set_membership_and_ordered_permit_deny():
    xr = parse("iosxr", "prefix-set A\n 192.0.2.0/24 eq 28, 198.51.100.0/24 le 30\nend-set")
    assert parse("iosxr", translate("iosxr", xr)) == xr
    with pytest.raises(ConfigError):
        translate("ios", xr)
    with pytest.raises(ConfigError):
        translate("iosxr", parse("ios", "ip prefix-list A seq 1 deny 0.0.0.0/0 le 32"))


def test_sonic_single_key_cannot_overwrite_duplicate_prefix():
    duplicate = (
        "ip prefix-list A seq 1 deny 0.0.0.0/0\nip prefix-list A seq 2 permit 0.0.0.0/0 le 32"
    )
    with pytest.raises(ConfigError):
        translate("sonic", parse("ios", duplicate))


def test_prefix_merge_preserves_same_number_in_different_families():
    before = parse(
        "ios",
        "ip prefix-list A seq 10 permit 192.0.2.0/24\nipv6 prefix-list A seq 10 permit 2001:db8::/32",
    )
    after = parse("ios", "ip prefix-list A seq 10 deny 192.0.2.0/24")
    result = merge(after, before)
    assert translate("ios", result).splitlines() == [
        "ip prefix-list A seq 10 deny 192.0.2.0/24",
        "ipv6 prefix-list A seq 10 permit 2001:db8::/32",
    ]


def test_typed_vyos_prefix_paths():
    path = Path(__file__).parents[2] / "fixtures/typed/vyos.json"
    cases = [c for c in json.loads(path.read_text()) if c["id"].startswith("prefix-")]
    assert len(cases) >= 7
    for case in cases:
        assert require_valid(case["native"]).valid


@pytest.mark.parametrize("target", PLATFORMS)
@pytest.mark.parametrize("source", PLATFORMS)
def test_scalar_route_map_preserves_order_and_actions(source, target):
    doc = parse(
        "ios", "route-map EDGE permit 30\n set local-preference 200\nroute-map EDGE deny 20"
    )
    assert doc[ROOT]["routing-policy"]["route-map"][0]["statement"] == [
        {"sequence": 20, "action": "deny"},
        {"sequence": 30, "action": "permit", "local-preference": 200},
    ]
    native = translate(target, parse(source, translate(source, doc)))
    assert parse(target, native) == doc
    if target == "vyos":
        assert require_valid(native).valid


@pytest.mark.parametrize("target", [p for p in PLATFORMS if p != "sonic"])
def test_match_and_additive_community_stay_on_correct_clauses(target):
    doc = parse(
        "ios",
        "route-map FILTER deny 10\n match ip address prefix-list BLOCK\nroute-map FILTER permit 20\n match ipv6 address prefix-list V6\n set community 64512:1 additive\n set local-preference 150",
    )
    rendered = translate(target, doc)
    assert parse(target, rendered) == doc
    if target == "vyos":
        assert require_valid(rendered).valid
    for platform in ("iosxr", "sonic"):
        with pytest.raises(ConfigError):
            translate(platform, doc)


@pytest.mark.parametrize(
    "platform,native",
    [
        ("ios", "route-map A permit 0"),
        ("ios", "route-map A permit 65536"),
        ("nxos", "route-map A permit 001"),
        ("ios", "route-map A permit 10\nroute-map A deny 10"),
        ("ios", "route-map A deny 10\n set local-preference 1"),
        ("ios", "route-map A permit 10\n set local-preference 4294967296"),
        ("ios", "route-map A permit 10\n set community 65536:1 additive"),
        ("ios", "route-map A permit 10\n set community 10:0001 additive"),
        ("ios", "route-map A permit 10\n set community 10:1"),
        ("ios", "route-map A permit 10\n match ip address prefix-list A B"),
        (
            "ios",
            "route-map A permit 10\n match ip address prefix-list A\n match ipv6 address prefix-list B",
        ),
        ("ios", "route-map A permit 10\n continue 30"),
        ("vyos", "set policy route-map LAB rule 10 set local-preference 20"),
        ("sonic", '{"ROUTE_MAP":{"A|1":{"route_operation":"deny","match_prefix_set":"P"}}}'),
        ("sonic", '{"ROUTE_MAP":{"A|1|2":{"route_operation":"deny"}}}'),
        ("sonic", '{"ROUTE_MAP":{"A|1":{"route_operation":"allow"}}}'),
        ("sonic", '{"ROUTE_MAP":{"A|1":{"route_operation":"permit","set_local_pref":1}}}'),
        ("iosxr", "route-policy A\n pass"),
        ("iosxr", "route-policy A\n pass\n set local-preference 20\nend-policy"),
        ("iosxr", "route-policy A\n if destination in S then\n  pass\n else\n  drop\nend-policy"),
        (
            "iosxr",
            "route-policy A\n if destination in S then\n  apply CHILD\n  pass\n else\n  drop\n endif\nend-policy",
        ),
        ("iosxr", "route-policy A\n set local-preference 5\nhostname OOPS\n pass\nend-policy"),
        ("iosxr", "route-policy A\n pass\nend-policy\nroute-policy A\n pass\nend-policy"),
        ("iosxr", "route-policy A\n set community (64512:1)\n pass\nend-policy"),
        ("iosxr", "end-policy"),
    ],
)
def test_incomplete_unsupported_or_ambiguous_map(platform, native):
    with pytest.raises(ConfigError):
        parse(platform, native)


def test_xr_control_flow_and_audit_boundaries():
    from opennv_rosetta.audit import audit

    payload = """prefix-set LAB
 192.0.2.0/24
end-set
route-policy EDGE
 if destination in LAB then
  set local-preference 250
  set community (64512:40) additive
  pass
 else
  drop
 endif
end-policy
hostname LAB"""
    doc = parse("iosxr", payload)
    assert doc[ROOT]["routing-policy"]["route-policy"] == [
        {
            "name": "EDGE",
            "prefix-set-ref": "LAB",
            "local-preference": 250,
            "add-community": "64512:40",
        }
    ]
    assert parse("iosxr", translate("iosxr", doc)) == doc
    result = audit("iosxr", payload)
    assert result.accepted
    assert [(r.start, r.end) for r in result.stanzas] == [(1, 3), (4, 12), (13, 13)]
    with pytest.raises(ConfigError):
        translate("ios", parse("iosxr", "route-policy A\n pass\nend-policy"))


@pytest.mark.parametrize(
    "native",
    [
        "policy",
        "policy\n lists",
        "policy\n lists\n  prefix-list A",
        "policy\n lists\n  prefix-list A\n   ip-prefix 2001:db8::/32",
        "policy\n lists\n  data-prefix-list A\n   ip-prefix 192.0.2.0/24 ge 25",
        "policy\n lists\n  ipv6-prefix-list A\n   ip-prefix 192.0.2.0/24",
        "policy\n lists\n  prefix-list A\n   ip-prefix 192.0.2.0/24\n  prefix-list A\n   ip-prefix 203.0.113.0/24",
    ],
)
def test_managed_prefix_boundaries(native):
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", native)


def test_managed_prefix_objects_do_not_become_route_filters():
    native = "policy\n lists\n  prefix-list A\n   ip-prefix 192.0.2.0/24 ge 26 le 29\n  data-prefix-list A\n   ip-prefix 192.0.2.0/24"
    parsed = parse("iosxe_sdwan", native)
    assert parse("iosxe_sdwan", translate("iosxe_sdwan", parsed)) == parsed
    assert "routing-policy" not in parsed[ROOT]
    with pytest.raises(ConfigError):
        translate("iosxe", parsed)


def test_eos_ipv6_rule_uses_list_submode_for_all_sequences():
    failed = "ipv6 prefix-list CAMPAIGN-V6 seq 10 permit 2001:db8:110::/64"
    with pytest.raises(ConfigError):
        parse("eos", failed)
    model = parse("iosxe", failed + "\nipv6 prefix-list CAMPAIGN-V6 seq 20 deny ::/0 le 128")
    native = translate("eos", model)
    assert native.splitlines() == [
        "ipv6 prefix-list CAMPAIGN-V6",
        "   seq 10 permit 2001:db8:110::/64",
        "   seq 20 deny ::/0 le 128",
    ]
    assert parse("eos", native) == model


@pytest.mark.parametrize(
    "platform,native",
    [
        ("iosxr", "route-policy A\n if destination in S then\n  pass\n endif\nend-policy"),
        (
            "iosxr",
            "route-policy A\n if destination in S then\n  pass\n else\n  pass\n endif\nend-policy",
        ),
    ],
)
def test_pure_xr_destination_branches_keep_their_fallback(platform, native):
    from opennv_rosetta.references import check_references

    candidate = parse(platform, native)
    assert translate(platform, candidate).rstrip() == native
    assert [issue.code for issue in check_references(candidate)] == ["route-policy-prefix-set"]
