import copy

import pytest

from opennv_rosetta import PLATFORMS, ROOT, ConfigError, merge, parse, translate, validate

CLI = ["ios", "iosxe", "iosxe_sdwan", "nxos", "iosxr", "eos"]
PROFILES = {
    "ios": ("ip access-list extended", "ip", "ip access-group IN in"),
    "iosxe": ("ip access-list extended", "ip", "ip access-group IN in"),
    "iosxe_sdwan": ("ip access-list extended", "ip", "ip access-group IN in"),
    "nxos": ("ip access-list", "ip", "ip access-group IN in"),
    "iosxr": ("ipv4 access-list", "ipv4", "ipv4 access-group IN ingress"),
    "eos": ("ip access-list", "ip", "ip access-group IN in"),
}


def acl(platform):
    header, proto, attachment = PROFILES[platform]
    return f"""{header} IN
 5 remark lab ports
 10 permit tcp host 192.0.2.1 gt 1023 any range 443 445 established
 20 deny {proto} any any log
interface Loopback100
 {attachment}
"""


@pytest.mark.parametrize("platform", CLI)
def test_native_rule_order_terms_and_direction(platform):
    doc = parse(platform, acl(platform))
    group = doc[ROOT]["access-lists"]["cli-acl"][0]
    assert group["platform"] == platform
    assert group["access-entry"] == [
        {"position": 1, "sequence": 5, "remark": "lab ports"},
        {
            "position": 2,
            "sequence": 10,
            "action": "permit",
            "protocol": "tcp",
            "source": {"host": "192.0.2.1"},
            "source-port": {"operator": "gt", "first": 1023},
            "destination": {"any": True},
            "destination-port": {"operator": "range", "first": 443, "last": 445},
            "established": True,
        },
        {
            "position": 3,
            "sequence": 20,
            "action": "deny",
            "protocol": PROFILES[platform][1],
            "source": {"any": True},
            "destination": {"any": True},
            "log": True,
        },
    ]
    assert doc[ROOT]["interfaces"]["interface"][0]["config"]["access-group"] == [
        {"family": "ipv4", "direction": "in", "platform": platform, "name": "IN"}
    ]
    assert parse(platform, translate(platform, doc)) == doc


@pytest.mark.parametrize("platform,target", [(a, b) for a in CLI for b in PLATFORMS if a != b])
def test_force_review_across_security_boundaries(platform, target):
    doc = parse(platform, acl(platform))
    with pytest.raises(ConfigError):
        translate(target, doc)
    del doc[ROOT]["access-lists"]
    with pytest.raises(ConfigError):
        translate(target, doc)


@pytest.mark.parametrize("n", [1, 99, 100, 199, 1300, 1999, 2000, 2699])
def test_numbered_acl_ranges(n):
    standard = n <= 99 or 1300 <= n <= 1999
    rule = "192.0.2.0 0.0.0.85" if standard else "udp 192.0.2.0 0.0.0.85 any eq 53"
    cfg = f"access-list {n} permit {rule}"
    doc = parse("ios", cfg)
    group = doc[ROOT]["access-lists"]["cli-acl"][0]
    assert group["numbered"]
    assert group["type"] == ("standard" if standard else "extended")
    assert group["access-entry"][0]["source"] == {"address": "192.0.2.0", "wildcard": "0.0.0.85"}
    assert translate("ios", doc).splitlines()[0] == cfg


@pytest.mark.parametrize(
    "cfg",
    [
        "ip access-list extended LAB",
        "ip access-list extended LAB\n 1 permit ip any",
        "ip access-list extended LAB\n 1 permit ip any any eq 443",
        "ip access-list extended LAB\n 1 deny ip any any\n 1 permit ip any any",
        "ip access-list extended LAB\n 2 deny ip any any\n 1 permit ip any any",
        "ip access-list extended LAB\n 2 deny ip any any\n permit ip any any",
        "ip access-list extended LAB\n 1 permit udp any any range 5 4",
        "ip access-list extended LAB\n 1 permit udp any any range 5",
        "ip access-list extended LAB\n 1 permit tcp any any eq 65536",
        "ip access-list extended LAB\n 1 permit udp any any established",
        "ip access-list extended LAB\n 1 permit icmp any any nd-na",
        "ip access-list extended LAB\n 1 permit tcp any any log log",
        "ip access-list extended LAB\n 1 permit tcp any any log-input",
        "ip access-list extended LAB\n 1 permit tcp any any dscp 64",
        "ip access-list extended LAB\n 1 permit ipv6 any any",
        "ip access-list extended LAB\n 1 permit ip host 2001:db8::1 any",
        "ip access-list standard LAB\n 0 permit any",
        "ip access-list standard LAB\n 10 permit host 192.0.2.1 any",
        "ip access-list standard 100\n 1 permit any",
        "access-list 0 deny any",
        "access-list 200 deny any",
        "access-list 1200 deny any",
        "access-list 2700 permit ip any any",
        "access-list 12 10 deny any",
        "ipv6 access-list LAB\n permit ip any any",
        "ipv6 access-list LAB\n permit ipv6 2001:db8::1/64 any",
        "interface Loopback1\n ip access-group LAB ingress",
        "interface Loopback1\n ip access-group LAB in\n ip access-group OTHER in",
    ],
)
def test_invalid_ambiguous_or_unmodeled_rules(cfg):
    with pytest.raises(ConfigError):
        parse("ios", cfg)


def test_policy_edits_never_combine_match_terms_from_different_rules():
    doc = parse("ios", acl("ios"))
    assert merge(doc, doc) == doc
    after = copy.deepcopy(doc)
    del after[ROOT]["access-lists"]["cli-acl"][0]["access-entry"][1]["source-port"]
    with pytest.raises(ConfigError):
        merge(after, doc)


@pytest.mark.parametrize(
    "key,value",
    [
        ("source", {"any": False}),
        ("source", {"any": True, "host": "192.0.2.1"}),
        ("destination-port", {"operator": "range", "first": 22}),
        ("source-port", {"operator": "eq", "first": 22, "last": 24}),
        ("action", "ignore"),
        ("position", 55),
        ("remark", "unexpected"),
    ],
)
def test_reject_invalid_model_before_render(key, value):
    group = parse("ios", acl("ios"))
    group[ROOT]["access-lists"]["cli-acl"][0]["access-entry"][1][key] = value
    with pytest.raises(ConfigError):
        validate(group)


@pytest.mark.parametrize(
    "profile,attachment",
    [
        ("ios", "ipv6 traffic-filter V6 out"),
        ("iosxe", "ipv6 traffic-filter V6 out"),
        ("iosxe_sdwan", "ipv6 traffic-filter V6 out"),
        ("eos", "ipv6 access-group V6 out"),
        ("nxos", "ipv6 traffic-filter V6 out"),
        ("iosxr", "ipv6 access-group V6 egress"),
    ],
)
def test_ipv6_native_access_group(profile, attachment):
    cfg = f"interface Loopback1\n {attachment}"
    assert attachment in translate(profile, parse(profile, cfg))


def test_nxos_source_only_match_requires_protocol_and_destination():
    text = "ip access-list LAB-STANDARD\n  10 permit ip 198.51.100.0/24 any"
    model = parse("nxos", text)
    group = model[ROOT]["access-lists"]["cli-acl"][0]
    assert group["type"] == "extended"
    (rule,) = group["access-entry"]
    assert rule == {
        "position": 1,
        "sequence": 10,
        "action": "permit",
        "protocol": "ip",
        "source": {"prefix": "198.51.100.0/24"},
        "destination": {"any": True},
    }
    assert parse("nxos", translate("nxos", model)) == model
    for ace in ("10 permit 198.51.100.0/24", "10 permit ip 198.51.100.0/24"):
        with pytest.raises(ConfigError):
            parse("nxos", f"ip access-list LAB-STANDARD\n  {ace}")
