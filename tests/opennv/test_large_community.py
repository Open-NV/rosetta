"""Public API coverage for native RFC 8092 policy, boundaries and dialect isolation."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import (
    PLATFORMS,
    ROOT,
    ConfigError,
    check_device,
    merge,
    parse,
    translate,
    validate,
)

ROOT_DIR = Path(__file__).resolve().parents[2]
DIALECTS = ("iosxe", "nxos", "iosxr", "eos", "vyos")
CASES = {
    item["id"]: (profile, item["native"])
    for profile in DIALECTS
    for item in json.loads((ROOT_DIR / f"fixtures/research/{profile}.json").read_text())
    if item["id"].startswith(profile + "-largecomm-")
}


def statement(model):
    return model[ROOT]["routing-policy"]["route-map"][0]["statement"][0]


@pytest.mark.parametrize("case", CASES)
def test_policy_fixtures_preserve_scope_and_require_review(case):
    profile, text = CASES[case]
    model = parse(profile, text)
    assert parse(profile, translate(profile, model)) == merge(model, model) == model
    check = check_device(profile, text, readback=text)
    assert check.candidate.round_trip and not check.candidate.unresolved
    assert not check.passed_offline_checks
    if "neighbor-send-large" not in case:
        assert (
            "bgp-large-community-policy-and-advertisement-review-required" in check.candidate.issues
        )
    for target in set(PLATFORMS) - {profile}:
        with pytest.raises(ConfigError):
            translate(target, model)


@pytest.mark.parametrize("profile", ["iosxe", "nxos", "eos"])
@pytest.mark.parametrize("field", [0, 1, 2])
@pytest.mark.parametrize("bad", ["00", "01", "-1", "+2", "4294967296", "123456789012345", "*", "١"])
def test_overflow_and_noncanonical_values_never_reach_the_renderer(profile, field, bad):
    fields = ["4200000001", "0", "4294967295"]
    head = "route-map SITE permit 10\n set large-community "
    model = parse(profile, head + ":".join(fields))
    fields[field] = bad
    with pytest.raises(ConfigError):
        parse(profile, head + ":".join(fields))
    statement(model)["set-large-community"]["member"] = [":".join(fields)]
    with pytest.raises(ConfigError):
        translate(profile, model)


@pytest.mark.parametrize(
    "platform,native",
    [
        ("ios", "ip large-community-list 12 permit 1:2:3"),
        ("iosxe_sdwan", "route-map SITE permit 10\n set large-community 1:2:3"),
        (
            "sonic",
            '{"ROUTE_MAP":{"SITE|10":{"route_operation":"permit","set_large_community_inline":["1:2:3"]}}}',
        ),
        ("iosxe", "ip large-community-list 0 permit 1:2:3"),
        ("iosxe", "ip large-community-list 501 permit ^1:2:3$"),
        ("iosxe", "ip large-community-list standard 20 permit 1:2:3"),
        (
            "iosxe",
            "ip large-community-list standard SITE permit 1:2:3\nip large-community-list expanded SITE deny ^1:2:3$",
        ),
        (
            "iosxe",
            "ip large-community-list expanded SITE permit ^1:2:3$\nroute-map R permit 10\n match large-community SITE exact-match",
        ),
        (
            "iosxe",
            "ip large-community-list 20 permit 1:2:3\nroute-map R permit 10\n set large-community-list 20 delete",
        ),
        (
            "iosxe",
            "ip community-list 20 permit 425984001\nroute-map R permit 10\n match large-community 20",
        ),
        ("iosxe", "route-map R deny 10\n set large-community none"),
        ("iosxe", "route-map R permit 10\n set large-community none\n set large-community 1:2:3"),
        ("iosxe", "route-map R permit 10\n set large-community 1:2:3 1:2:3"),
        ("iosxe", "route-map R permit 10\n set large-community 1:2:3 delete"),
        ("iosxe", "route-map R permit 10\n set largecomm-list 50 delete"),
        ("iosxe", "ip large-community-list 100 permit ^1:2:3$;other"),
        ("nxos", 'ip large-community-list expanded REGEX seq 5 permit "^64512:20:3$" extra'),
        (
            "nxos",
            "ip large-community-list standard SITE seq 20 permit 1:2:3\nip large-community-list standard SITE seq 10 deny 2:3:4",
        ),
        ("nxos", "ip large-community-list standard SITE seq 10 permit 4294967295:2:3"),
        (
            "nxos",
            "route-map R permit 10\n set large-community "
            + " ".join(f"1:2:{n}" for n in range(33)),
        ),
        ("iosxr", "large-community-set SITE\n 1:2:3,\nend-set"),
        ("iosxr", "route-policy R\n set large-community none\n pass\nend-policy"),
        ("iosxr", "route-policy R\n delete large-community in SITE\n pass\nend-policy"),
        ("iosxr", "route-policy R\n set large-community (*:2:3)\n pass\nend-policy"),
        (
            "iosxr",
            "route-policy R\n if large-community matches-any (1:2:3) then\n  pass\n endif\nend-policy",
        ),
        (
            "eos",
            "ip large-community-list SITE permit 1:2:3\nroute-map R permit 10\n set large-community large-community-list SITE MISSING additive",
        ),
        (
            "eos",
            "ip large-community-list regexp REG permit ^1:.*$\nroute-map R permit 10\n set large-community large-community-list REG",
        ),
        ("eos", "route-map R permit 10\n set large-community 65536.1:2:3"),
        ("eos", "route-map R permit 10\n set large-community 1.65536:2:3"),
        ("eos", "route-map R permit 10\n set large-community 1.1:2:3 65537:2:3"),
        (
            "vyos",
            "set policy route-map R rule 10 action permit\nset policy route-map R rule 10 set large-community add '1:2:3 1:2:4'",
        ),
        (
            "vyos",
            "set policy route-map R rule 10 action permit\nset policy route-map R rule 10 set large-community add '1:2:3'\nset policy route-map R rule 10 set large-community replace '1:2:4'",
        ),
        (
            "vyos",
            "set policy route-map R rule 10 action permit\nset policy route-map R rule 10 set large-community delete UNKNOWN",
        ),
    ],
)
def test_reject_unqualified_forms(platform, native):
    with pytest.raises(ConfigError):
        parse(platform, native + "\n")


@pytest.mark.parametrize(
    "case",
    [
        "iosxe-largecomm-autonomous-policy",
        "nxos-largecomm-ordered-members",
        "eos-largecomm-list-match-exact-multiple",
        "vyos-largecomm-policy",
        "iosxr-largecomm-named-match",
    ],
)
def test_no_silent_overlay_or_rule_style_change(case):
    profile, text = CASES[case]
    model = parse(profile, text)
    policy = model[ROOT]["routing-policy"]
    changed = parse(profile, text)
    alternate = changed[ROOT]["routing-policy"]
    if profile == "iosxr":
        alternate["route-policy"][0]["set-large-community"]["operation"] = "replace"
    else:
        statement(changed)["set-large-community"] = {
            "profile": profile,
            "operation": "replace",
            "member": ["64512:42:7"],
        }
    validate(changed)
    with pytest.raises(ConfigError):
        merge(changed, model)
    policy["bgp-filter"][0]["profile"] = "ios"
    with pytest.raises(ConfigError):
        validate(model)


def test_xr_does_not_merge_prefix_and_large_community_conditions():
    _, text = CASES["iosxr-largecomm-within"]
    model = parse("iosxr", text)
    policy = model[ROOT]["routing-policy"]["route-policy"][0]
    assert policy["match-large-community"]["member"] == ["64512:*:*", "64513:*:*"]
    assert policy["set-large-community"]["member"] == ["64512:10:*"]
    policy["prefix-set-ref"] = "SITE"
    with pytest.raises(ConfigError):
        validate(model)


@pytest.mark.parametrize("family", ["ipv4", "ipv6"])
@pytest.mark.parametrize("suffix", ["", " extended", " standard", " both"])
def test_xe_community_export_is_native_and_scoped(family, suffix):
    base = "router bgp 64512\n neighbor 192.0.2.12 remote-as 64513\n"
    af = f" address-family {family}\n"
    cmd = "  neighbor 192.0.2.12 send-community" + suffix + "\n"
    native = base + af + cmd + " exit-address-family\n"
    model = parse("iosxe", native)
    assert cmd in translate("iosxe", model)
    assert (
        "iosxe-bgp-community-advertisement-review-required"
        in check_device("iosxe", native).candidate.issues
    )
    for text in [
        native.replace(af, ""),
        base + af + cmd + cmd,
        base + af + "  neighbor 192.0.2.12 send-community large",
    ]:
        with pytest.raises(ConfigError):
            parse("iosxe", text)
    if suffix != " both":
        with pytest.raises(ConfigError):
            parse("iosxe_sdwan", native)
    for target in set(PLATFORMS) - {"iosxe"}:
        with pytest.raises(ConfigError):
            translate(target, model)


@pytest.mark.parametrize("profile", DIALECTS)
def test_same_ethernet_extranet_export_keeps_prefix_guard_and_full_triples(profile):
    directory = ROOT_DIR / "fixtures/devices/large-communities"
    native = next(directory.glob(profile + ".*")).read_text()
    model = parse(profile, native)
    assert parse(profile, translate(profile, model)) == model
    result = check_device(profile, native).candidate
    assert result.round_trip and not result.unresolved
    assert "bgp-large-community-policy-and-advertisement-review-required" in result.issues
    policy = model[ROOT]["routing-policy"]
    if profile == "iosxr":
        row = policy["route-policy"][0]
        assert row["prefix-set-ref"] == "LAB-EXPORT"
        assert " else\n  drop\n" in translate(profile, model)
    else:
        row, deny = policy["route-map"][0]["statement"]
        assert row["match-ipv4-prefix-list"] == "LAB-EXPORT"
        assert deny == {"action": "deny", "sequence": 100}
    assert row["set-large-community"] == {
        "operation": "add",
        "profile": profile,
        "member": ["4200000001:120:7", "64512:0:4294967295"],
    }
    assert "198.51.100.0/24" in translate(profile, model)
    assert "192.0.2.2" in translate(profile, model)


@pytest.mark.parametrize("family", ["ipv4", "ipv6"])
@pytest.mark.parametrize("suffix", ["", " inheritance-disable"])
def test_iosxr_transmission_is_distinct_from_nxos_and_implicit_internal_behavior(family, suffix):
    header = "router bgp 64512\n neighbor 192.0.2.5\n  remote-as 64513\n"
    cmd = "   send-community-ebgp" + suffix + "\n"
    text = header + f"  address-family {family} unicast\n" + cmd
    model = parse("iosxr", text)
    assert cmd in translate("iosxr", model)
    assert (
        "iosxr-community-native-release-and-peer-review-required"
        in check_device("iosxr", text).candidate.issues
    )
    for bad in [
        text.replace("64513", "64512"),
        text + cmd,
        text.replace(family, "vpnv4"),
        text.replace("ebgp", "ibgp"),
    ]:
        with pytest.raises(ConfigError):
            parse("iosxr", bad)
    with pytest.raises(ConfigError):
        parse("nxos", text)
    with pytest.raises(ConfigError):
        translate("nxos", model)


@pytest.mark.parametrize(
    ("family", "subnet", "other"),
    [
        ("ipv4", "198.51.100.0/25", "198.51.100.128/25"),
        ("ipv6", "2001:db8:10::/48", "2001:db8:20::/48"),
    ],
)
def test_network_policy_keeps_attachment_and_scoped_references(family, subnet, other):
    head = f"router bgp 64512\n address-family {family}\n"
    body = f"  network {subnet} route-map SEED\n  network {other}\n"
    m = parse("eos", head + body)
    assert parse("eos", translate("eos", m)) == m
    assert "bgp-network-route-map" in str(check_device("eos", head + body).candidate.unresolved)
    for platform in set(PLATFORMS) - {"eos"}:
        with pytest.raises(ConfigError):
            translate(platform, m)
    unguarded = parse("eos", head + body.replace(" route-map SEED", ""))
    for a, b in ((unguarded, m), (m, unguarded)):
        with pytest.raises(ConfigError):
            merge(a, b)
    with pytest.raises(ConfigError):
        parse("eos", head + body + f"  network {subnet}\n")
    af = m[ROOT]["routing"]["bgp"]["afi-safi"][0]
    af["network"] = [other]
    with pytest.raises(ConfigError):
        validate(m)
