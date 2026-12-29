"""IPv4 and IPv6 reverse-path exception controls and profile isolation."""

from __future__ import annotations

from copy import deepcopy
from itertools import product
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate
from opennv_rosetta.references import check_references


def _config(line):
    return f"interface GigabitEthernet1\n {line}\n"


def _family(model, af):
    return model[ROOT]["interfaces"]["interface"][0]["config"]["urpf"][af]


@pytest.mark.parametrize(
    "strict,default,self_ping,mac,acl",
    tuple(
        product(
            (False, True),
            (False, True),
            (False, True),
            (False, True),
            ["", "1", "99", "100", "199", "1300", "1999", "2000", "2699"],
        )
    ),
)
def test_ios_ipv4_numbered_exception_combinations(strict, default, self_ping, mac, acl):
    fields = ["rx" if strict else "any"]
    expected = {"mode": "strict" if strict else "loose"}
    for enabled, key in (
        (mac, "l2-src"),
        (default, "allow-default"),
        (self_ping, "allow-self-ping"),
    ):
        if enabled:
            fields.append(key)
            expected[key] = True
    if acl:
        fields.append(acl)
        expected["access-list"] = acl
    command = _config("ip verify unicast source reachable-via " + " ".join(fields))
    if mac and not strict:
        with pytest.raises(ConfigError):
            parse("ios", command)
        return
    result = parse("ios", command)
    assert _family(result, "ipv4") == expected
    assert parse("ios", translate("ios", result)) == result
    assert bool(check_references(result)) == bool(acl)
    if mac:
        alternate = fields.copy()
        alternate.remove("l2-src")
        alternate.insert(len(alternate) - int(bool(acl)), "l2-src")
        assert (
            parse("ios", _config("ip verify unicast source reachable-via " + " ".join(alternate)))
            == result
        )


@pytest.mark.parametrize(
    "profile,af,suffix",
    [
        *(
            ("ios", "ip", "rx " + num)
            for num in ["0", "001", "200", "1299", "2700", "-1", "NAMED", "1.5"]
        ),
        ("ios", "ip", "any l2-src"),
        ("ios", "ip", "rx l2-src l2-src"),
        ("ios", "ip", "rx allow-default allow-default"),
        ("ios", "ip", "rx allow-self-ping allow-default"),
        ("ios", "ip", "rx 10 allow-default"),
        ("ios", "ipv6", "rx l2-src"),
        ("ios", "ipv6", "rx 123"),
        ("ios", "ipv6", "rx 0BAD"),
        ("ios", "ipv6", "rx a!"),
        ("ios", "ipv6", "rx ACL EXTRA"),
        ("iosxe", "ip", "rx 10"),
        ("iosxe", "ip", "rx l2-src"),
        ("iosxe", "ipv6", "rx allow-self-ping"),
        ("iosxe_sdwan", "ip", "any allow-default"),
        ("iosxe_sdwan", "ipv6", "rx ACL"),
        ("nxos", "ipv6", "rx ACL"),
        ("eos", "ipv6", "rx ACL"),
        ("iosxr", "ipv4", "rx 10"),
    ],
)
def test_unqualified_or_malformed_extension_never_becomes_an_acl(profile, af, suffix):
    with pytest.raises(ConfigError):
        parse(profile, _config(f"{af} verify unicast source reachable-via {suffix}"))


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize("mode", ["rx", "any"])
@pytest.mark.parametrize("opt", ["", " allow-default"])
def test_ipv6_acl_references_resolve_only_with_the_same_name_and_family(profile, mode, opt):
    iface = _config(f"ipv6 verify unicast source reachable-via {mode}{opt} PARTNER")
    acl = "ipv6 access-list PARTNER\n permit ipv6 2001:db8:2::/64 any\n"
    for wrong in [
        "",
        acl.replace("PARTNER", "OTHER"),
        "ip access-list standard PARTNER\n permit any\n",
    ]:
        (issue,) = check_references(parse(profile, wrong + iface))
        assert issue.code == "urpf-ipv6-exception-acl"
    full = parse(profile, acl + iface)
    assert _family(full, "ipv6")["access-list"] == "PARTNER"
    assert not check_references(full)
    assert parse(profile, translate(profile, full)) == full
    assert (
        "urpf-exception-acl-review-required" in check_device(profile, acl + iface).candidate.issues
    )
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", full)


def test_exception_review_and_delta_are_preserved():
    text = "access-list 10 permit 192.0.2.0 0.0.0.255\n" + _config(
        "ip verify unicast source reachable-via rx l2-src allow-default allow-self-ping 10"
    )
    report = check_device("ios", text, readback=text.replace("allow-self-ping ", ""))
    assert report.comparison == "different"
    assert not report.candidate.unresolved
    assert {
        "urpf-return-path-review-required",
        "urpf-exception-acl-review-required",
        "urpf-source-mac-and-hardware-review-required",
        "urpf-self-ping-exception-review-required",
    } <= set(report.candidate.issues)


@pytest.mark.parametrize(
    "key,value",
    [
        ("allow-default", False),
        ("allow-default", True),
        ("allow-default", 1),
        ("allow-self-ping", True),
        ("access-list", "ALLOW"),
        ("mode", ["strict"]),
        ("l2-src", True),
        ("access-list", {}),
    ],
)
def test_invalid_typed_options_cannot_be_silently_dropped(key, value):
    data = parse("vyos", "set interfaces ethernet eth0 ip source-validation strict\n")
    invalid = deepcopy(data)
    _family(invalid, "ipv4")[key] = value
    for fn in [validate, lambda d: translate("vyos", d)]:
        with pytest.raises(ConfigError):
            fn(invalid)


def test_c8000v_plan_is_typed_including_named_acl():
    candidate = (Path(__file__).parents[2] / "lab/c8000v/urpf.cfg").read_text("ascii")
    data = parse("iosxe", candidate)
    assert not check_references(data)
    assert parse("iosxe", translate("iosxe", data)) == data
    a, b = data[ROOT]["interfaces"]["interface"]
    assert a["config"]["urpf"]["ipv4"] == a["config"]["urpf"]["ipv6"] == {"mode": "strict"}
    assert b["config"]["urpf"]["ipv6"] == {
        "mode": "loose",
        "access-list": "ROSETTA-URPF-V6-EXCEPTIONS",
    }


@pytest.mark.parametrize("v4,v6", tuple(product(["strict", "loose", "disable"], repeat=2)))
def test_vyos_global_and_ethernet_choices_remain_independent(v4, v6):
    global_v4 = f"set firewall global-options source-validation {v4}\n"
    global_v6 = f"set firewall global-options ipv6-source-validation {v6}\n"
    local = "set interfaces ethernet eth0 ip source-validation loose\nset interfaces ethernet eth0 vif 90 ipv6 source-validation disable\n"
    text = global_v4 + local + global_v6
    model = parse("vyos", text)
    assert model[ROOT]["vyos-source-validation"] == {
        "profile": "vyos",
        "ipv4": "disabled" if v4 == "disable" else v4,
        "ipv6": "disabled" if v6 == "disable" else v6,
    }
    assert set(translate("vyos", model).splitlines()) == set(text.splitlines())
    for changed in (
        local + global_v6,
        global_v4 + global_v6,
        global_v4 + local,
        text.replace("vif 90", "vif 91"),
    ):
        report = check_device("vyos", text, readback=changed)
        assert report.comparison == "different"
        assert "urpf-global-and-interface-scope-review-required" in report.candidate.issues
    for duplicate in (
        global_v4,
        global_v6,
        "set firewall global-options source-validation disable\n",
    ):
        with pytest.raises(ConfigError):
            parse("vyos", text + duplicate)


@pytest.mark.parametrize("target", ["ios", "iosxe", "iosxe_sdwan", "iosxr", "nxos", "eos", "sonic"])
def test_global_source_validation_is_never_dropped_on_export(target):
    with pytest.raises(ConfigError):
        translate(target, parse("vyos", "set firewall global-options source-validation disable\n"))


@pytest.mark.parametrize("option", ["source-validation", "ipv6-source-validation"])
@pytest.mark.parametrize("mode", ["", "disabled", "any", "rx", "loose allow-default", "strict 10"])
def test_global_rejects_unknown_options(option, mode):
    with pytest.raises(ConfigError):
        parse("vyos", f"set firewall global-options {option} {mode}\n")
