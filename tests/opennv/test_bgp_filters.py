"""Ordered list, unordered membership, route-map references and native dialect limits."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import PLATFORMS, ROOT, ConfigError, merge, parse, translate, validate

BASE = Path(__file__).resolve().parents[2] / "fixtures"
CLI = ("ios", "iosxe", "iosxe_sdwan", "nxos", "eos")


def groups(data):
    return data[ROOT]["routing-policy"]["bgp-filter"]


@pytest.mark.parametrize("platform", sorted(PLATFORMS))
def test_filter_research_roundtrips_cannot_change_native_dialect(platform):
    cases = json.loads((BASE / "research" / (platform + ".json")).read_text())
    seen = set()
    for item in cases:
        if item["feature"] not in {"community-sets", "as-path-lists"}:
            continue
        data = parse(platform, item["native"])
        for group in groups(data):
            assert group["profile"] == platform
            seen.add(group["kind"])
        assert parse(platform, translate(platform, data)) == data
        for other in set(PLATFORMS) - {platform}:
            with pytest.raises(ConfigError):
                translate(other, data)
    assert seen == {"community", "as-path"}


@pytest.mark.parametrize("platform", CLI)
def test_combined_match_kinds_with_synthetic_sequences(platform):
    name = "10" if platform in CLI[:3] else "PATH"
    text = f"""ip as-path access-list {name} deny _64514_
ip as-path access-list {name} permit ^64513$
ip community-list standard COMM permit 64512:100
route-map LAB permit 10
 match community COMM
 match as-path {name}
 set local-preference 200
route-map LAB deny 30
"""
    if platform == "eos":
        text = text.replace("community-list standard", "community-list")
    data = parse(platform, text)
    rules = groups(data)[0]["filter-rule"]
    assert [(r["position"], r["action"], r["member"]) for r in rules] == [
        (1, "deny", ["_64514_"]),
        (2, "permit", ["^64513$"]),
    ]
    statements = data[ROOT]["routing-policy"]["route-map"][0]["statement"]
    assert statements[0]["match-community"] == "COMM"
    assert statements[0]["match-as-path"] == name
    assert statements[0]["local-preference"] == 200
    assert parse(platform, translate(platform, data)) == data
    assert merge(data, data) == data
    changed = parse(platform, text.replace("_64514_", "_64515_"))
    with pytest.raises(ConfigError):
        merge(changed, data)
    rules[1]["position"] = 3
    with pytest.raises(ConfigError):
        validate(data)


@pytest.mark.parametrize("name", ["community", "aspath"])
def test_sonic_filter_database_readback(name):
    report = json.loads(
        (BASE / f"captures/sonic/campaigns/sonic-services-37/sonic-policy-{name}.json").read_text()
    )
    assert report["status"] == "passed"
    model = parse("sonic", json.dumps(report["sanitized_readback_config"]))
    rendered = json.loads(translate("sonic", model))
    assert rendered == report["expected_config"]


def test_xr_members_have_no_implied_route_action():
    text = """community-set LAB
 64512:1, 64512:2,
 64512:3
end-set
as-path-set LAB
 ios-regex '^64512$',
 ios-regex '_64513_'
end-set
"""
    data = parse("iosxr", text)
    first, second = groups(data)
    assert first["filter-rule"] == [{"position": 1, "member": ["64512:1", "64512:2", "64512:3"]}]
    assert second["filter-rule"] == [{"position": 1, "member": ["^64512$", "_64513_"]}]
    assert parse("iosxr", translate("iosxr", data)) == data
    first["filter-rule"][0]["action"] = "permit"
    with pytest.raises(ConfigError):
        validate(data)


def test_vyos_interleaved_rules_sort_numerically_and_quote_regex():
    text = """set policy as-path-list LAB rule 100 regex '^$'
set policy as-path-list LAB rule 5 action permit
set policy as-path-list LAB rule 100 action deny
set policy as-path-list LAB rule 5 regex '_64512_'
"""
    data = parse("vyos", text)
    assert [row["sequence"] for row in groups(data)[0]["filter-rule"]] == [5, 100]
    assert "regex '^$'" in translate("vyos", data)
    assert parse("vyos", translate("vyos", data)) == data


@pytest.mark.parametrize(
    "native",
    [
        "ip community-list 1 permit 1",
        "ip community-list 99 deny 4294967200",
        "ip community-list standard LAB permit no-export no-advertise",
        "ip as-path access-list 500 deny ^$",
        "ip community-list standard LAB permit 0:0 65535:65535",
    ],
)
def test_ios_boundaries_preserve_spelling(native):
    assert translate("ios", parse("ios", native)).strip() == native


@pytest.mark.parametrize(
    "profile,text",
    [
        ("ios", "ip community-list 0 permit internet"),
        ("ios", "ip community-list 100 permit 64512:1"),
        ("ios", "ip community-list standard 15 permit 64512:1"),
        ("ios", "ip community-list 1 permit 4294967201"),
        ("ios", "ip community-list standard A deny 65536:1"),
        ("ios", "ip community-list standard A permit 64512:1 64512:1"),
        ("ios", "ip as-path access-list 0 permit .*"),
        ("iosxe", "ip as-path access-list 501 deny .*"),
        ("iosxe_sdwan", "ip as-path access-list NAME permit .*"),
        ("ios", "ip as-path access-list 3 permit ^1$ | REDACTME"),
        ("eos", "ip as-path access-list TEST deny ^$ unknown"),
        ("eos", "ip community-list standard TEST permit 64512:150"),
        ("nxos", "ip as-path access-list TEST deny ^$ any"),
        (
            "nxos",
            "ip community-list standard LAB seq 1 deny 64512:2\nip community-list standard LAB permit 64512:1",
        ),
        (
            "nxos",
            "ip community-list standard LAB seq 20 permit 1:1\nip community-list standard LAB seq 10 permit 2:2",
        ),
        ("eos", "route-map LAB permit 10\n match community REDACTME"),
        (
            "eos",
            "ip community-list A permit 1:1\nroute-map LAB permit 10\n match as-path A",
        ),
        ("iosxr", "community-set TEST\n 64512:1,\nend-set"),
        ("iosxr", "community-set TEST\n 64512:1\n 64512:2\nend-set"),
        ("iosxr", "community-set TEST\n 64512:1\n"),
        ("iosxr", "as-path-set TEST\n dfa-regex '_64512_'\nend-set"),
        (
            "iosxr",
            "as-path-set TEST\n ios-regex '^$'\nend-set\nas-path-set TEST\n ios-regex '^3$'\nend-set",
        ),
        ("vyos", "set policy community-list LAB rule 10 action deny"),
        ("vyos", "set policy community-list LAB rule 10 regex 1:1"),
        (
            "vyos",
            "set policy as-path-list LAB rule 10 regex '^1$'\nset policy as-path-list LAB rule 10 action permit\nset policy as-path-list LAB rule 10 action deny",
        ),
        (
            "sonic",
            '{"COMMUNITY_SET":{"A":{"action":"permit","match_action":"ANY","set_type":"EXPANDED","community_member":["1:1"]}}}',
        ),
        ("sonic", '{"AS_PATH_SET":{"A":{"action":"deny","as_path_set_member":"^$"}}}'),
        (
            "sonic",
            '{"AS_PATH_SET":{"A":{"action":"deny","as_path_set_member":["^$"],"other":"REDACTME"}}}',
        ),
    ],
)
def test_strict_profile_cannot_discard_matches_or_priorities(profile, text):
    with pytest.raises(ConfigError) as error:
        parse(profile, text)
    assert "REDACTME" not in str(error.value)


@pytest.mark.parametrize("origin", ["any", "igp", "egp", "incomplete"])
def test_eos_as_path_origin_and_current_community_form(origin):
    text = f"ip community-list LAB permit 64512:150\nip as-path access-list TEST deny ^$ {origin}\n"
    data = parse("eos", text)
    rules = groups(data)
    assert rules[1]["filter-rule"][0]["origin"] == origin
    assert rules[1]["filter-rule"][0]["member"] == ["^$"]
    native = translate("eos", data)
    assert "community-list standard" not in native
    assert f"ip as-path access-list TEST deny ^$ {origin}" in native
    assert parse("eos", native) == data
    rules[0]["filter-rule"][0]["origin"] = origin
    with pytest.raises(ConfigError):
        validate(data)
