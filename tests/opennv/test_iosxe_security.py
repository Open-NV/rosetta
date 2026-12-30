"""IOS XE zone and IKEv2 settings that must not change scope on replay."""

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate

LIST = "ip access-list extended OFFICE\n 10 permit tcp any any eq 443\n"
HEADER = "class-map type inspect match-all LAB\n"
ACL = " match access-group name OFFICE\n"
TCP = " match protocol tcp\n"
POLICY = """policy-map type inspect POLICY
 class type inspect LAB
  inspect
 class class-default
  drop log
"""
PAIR = """zone-pair security OUT source INSIDE destination OUTSIDE
 service-policy type inspect POLICY
interface GigabitEthernet1
 zone-member security INSIDE
"""
FULL = "zone security INSIDE\nzone security OUTSIDE\n" + LIST + HEADER + ACL + TCP + POLICY + PAIR
IKE = "crypto ikev2 profile LAB\n"
PROFILE = """crypto ikev2 dpd 30 6 on-demand
crypto ikev2 profile LAB
 match identity remote fqdn domain partner.example
 identity local fqdn branch.example
 dpd 10 2 periodic
"""


def test_firewall_dependencies_and_rule_scope():
    model = parse("iosxe", FULL)
    data = model[ROOT]["cisco-zones"]
    assert data["inspect-class"][0]["match-entry"] == [
        {"position": 1, "acl-name": "OFFICE"},
        {"position": 2, "protocol": "tcp"},
    ]
    assert data["inspect-policy"][0]["inspect-rule"][-1] == {
        "class": "class-default",
        "action": "drop",
        "log": True,
    }
    text = translate("iosxe", model)
    assert text.index("ip access-list") < text.index(HEADER) < text.index("zone-member")
    assert parse("iosxe", text) == model
    result = check_device("iosxe", FULL, readback=text)
    assert not result.candidate.unresolved and not result.passed_offline_checks
    alt = FULL.replace("class class-default", "class type inspect class-default")
    assert check_device("iosxe", FULL, readback=alt).comparison == "equivalent-model"


@pytest.mark.parametrize(
    "old,new",
    [
        ("drop log", "drop"),
        ("drop log", "pass"),
        ("match-all", "match-any"),
        (ACL + TCP, TCP + ACL),
        ("match protocol tcp", "match protocol udp"),
        ("OFFICE\n match", "GUEST\n match"),
    ],
)
def test_firewall_changes_visible(old, new):
    result = check_device("iosxe", FULL, readback=FULL.replace(old, new))
    assert result.comparison == "different" and not result.passed_offline_checks


def test_only_the_right_acl_resolves_the_reference():
    group = HEADER + ACL
    wrong = "ipv6 access-list OFFICE\n permit tcp any any eq 443 sequence 10\n"
    for prefix in ["", wrong, LIST.replace("OFFICE", "REMOTE")]:
        candidate = check_device("iosxe", prefix + group).candidate
        assert candidate.round_trip
        assert [issue.code for issue in candidate.unresolved] == ["zone-firewall-ipv4-acl"]
    numbered = group.replace("name OFFICE", "101")
    assert not check_device(
        "iosxe", "access-list 101 permit tcp any any eq 443\n" + numbered
    ).candidate.unresolved


@pytest.mark.parametrize(
    "bad",
    [
        ACL + ACL,
        " match access-group 0\n",
        " match access-group 200\n",
        " match access-group 2700\n",
        " match access-group 0101\n",
        " match access-group name 101\n",
        " match class-map LAB\n",
        " match class-map ABSENT\n",
        " match class-map LAB extra\n",
    ],
)
def test_bad_class_matches(bad):
    with pytest.raises(ConfigError):
        parse("iosxe", HEADER + bad)


def test_nested_class_does_not_bypass_self_zone_restrictions():
    inner = "class-map type inspect match-any NESTED\n match protocol https\n"
    problem = FULL.replace(HEADER, inner + HEADER).replace(TCP, " match class-map NESTED\n")
    model = parse("iosxe", problem)
    assert parse("iosxe", translate("iosxe", model)) == model
    with pytest.raises(ConfigError):
        parse("iosxe", problem.replace("destination OUTSIDE", "destination self"))


@pytest.mark.parametrize("change", ["position", "empty", "mixed", "bad-action", "false", "double"])
def test_typed_edits_cannot_erase_criteria_or_log(change):
    model = parse("iosxe", FULL)
    config = model[ROOT]["cisco-zones"]
    criteria = config["inspect-class"][0]
    rule = config["inspect-policy"][0]["inspect-rule"][-1]
    if change == "position":
        criteria["match-entry"].reverse()
    elif change == "empty":
        del criteria["match-entry"]
    elif change == "mixed":
        criteria["protocol"] = ["udp"]
    elif change == "bad-action":
        rule["action"] = "pass"
    elif change == "false":
        rule["log"] = False
    else:
        criteria["match-entry"][0]["protocol"] = "tcp"
    with pytest.raises(ConfigError):
        validate(model)


def test_peer_checks_and_identity_are_separate():
    model = parse("iosxe", PROFILE)
    data = model[ROOT]["ipsec"]
    assert data["dpd"] == {"interval": 30, "retry": 6, "mode": "on-demand"}
    profile = data["ike-profile"][0]
    assert profile["dpd"] == {"interval": 10, "retry": 2, "mode": "periodic"}
    assert profile["remote-identity"] == {"kind": "fqdn-domain", "fqdn": "partner.example"}
    assert profile["local-identity"] == {"fqdn": "branch.example"}
    assert parse("iosxe", translate("iosxe", model)) == model
    before = check_device("iosxe", PROFILE).candidate
    assert "iosxe-ikev2-remote-domain-scope-review-required" in before.issues
    for other in [
        PROFILE.replace("fqdn domain", "fqdn"),
        PROFILE.replace("branch.example", "other.example"),
        PROFILE.replace("10 2 periodic", "10 2 on-demand"),
        PROFILE.replace("30 6", "30 7"),
        PROFILE.partition("\n")[2],
    ]:
        assert check_device("iosxe", PROFILE, readback=other).comparison == "different"


@pytest.mark.parametrize(
    "local", ["dn", "fqdn gateway.example", "address 192.0.2.4", "address 2001:db8::4"]
)
def test_local_identity_round_trip(local):
    native = IKE + " identity local " + local + "\n"
    assert translate("iosxe", parse("iosxe", native)) == native


@pytest.mark.parametrize(
    "values",
    [
        "9 2 periodic",
        "3601 2 periodic",
        "30 1 periodic",
        "30 61 periodic",
        "10 5",
        "10 6 auto",
        "-1 2 on-demand",
        "20 10 periodic extra",
    ],
)
def test_invalid_dpd_values_in_both_scopes(values):
    for prefix in ("crypto ikev2 ", IKE + " "):
        with pytest.raises(ConfigError):
            parse("iosxe", prefix + "dpd " + values + "\n")


@pytest.mark.parametrize(
    "bad",
    [
        "identity local fqdn -branch.example",
        "identity local fqdn branch..example",
        "identity local address 2001:db8::5%lo0",
        "match identity remote fqdn domain *",
        "identity local dn\n identity local fqdn branch.example",
        "dpd 10 2 periodic\n dpd 20 5 on-demand",
        "match identity remote fqdn domain lab.example\n match identity remote any",
    ],
)
def test_bad_identity_and_duplicate_fields(bad):
    with pytest.raises(ConfigError):
        parse("iosxe", IKE + " " + bad + "\n")


@pytest.mark.parametrize("platform", ["ios", "iosxe_sdwan", "iosxr", "nxos", "eos"])
def test_autonomous_specific_syntax_stays_bound(platform):
    for text in [PROFILE, HEADER + ACL, HEADER + TCP + POLICY, IKE + " identity local dn\n"]:
        with pytest.raises(ConfigError):
            parse(platform, text)
        with pytest.raises(ConfigError):
            translate(platform, parse("iosxe", text))
