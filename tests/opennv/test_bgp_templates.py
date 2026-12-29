"""BGP inheritance remains explicit and tied to the source platform."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import PLATFORMS, ROOT, ConfigError, merge, parse, translate

BASE = Path(__file__).parents[2]
CASES = [
    (p, c)
    for p in PLATFORMS
    for c in json.loads((BASE / f"fixtures/research/{p}.json").read_text())
    if c["feature"] == "templates"
]


@pytest.mark.parametrize("profile,case", CASES, ids=[c["id"] for _, c in CASES])
def test_native_template_definitions(profile, case):
    if case["id"] == "iosxe-sdwan-peer-group-limit":
        with pytest.raises(ConfigError):
            parse(profile, case["native"])
        return
    model = parse(profile, case["native"])
    bgp = model[ROOT]["routing"]["bgp"]
    if profile == "iosxe_sdwan":
        assert case["id"] == "iosxe-sdwan-peer-group-limit-af"
        assert "peer-templates" not in bgp
        assert bgp["afi-safi"] == [
            {
                "profile": "iosxe_sdwan",
                "name": "ipv4-unicast",
                "peer-group-limit": [
                    {
                        "name": "LAB-TRANSIT",
                        "maximum-prefix": 500,
                        "threshold-percent": 80,
                        "restart-minutes": 10,
                    }
                ],
            }
        ]
    else:
        assert bgp["peer-templates"]["profile"] == profile
        assert bgp["peer-templates"]["definition"]
    assert model == merge(model, model)
    rendered = translate(profile, model)
    assert parse(profile, rendered) == model
    if "inherit-session" in str(bgp):
        # Independent neighbors can coexist with a group member. The renderer
        # must not expand the inherited remote AS onto the member.
        declared = sorted(
            line.split("remote-as ", 1)[1].strip("'")
            for line in case["native"].splitlines()
            if "remote-as " in line
        )
        actual = sorted(
            line.split("remote-as ", 1)[1].strip("'")
            for line in rendered.splitlines()
            if "remote-as " in line
        )
        assert declared and actual == declared
        if profile == "vyos":
            for peer in bgp.get("neighbor", []):
                if "inherit-session" in peer["config"]:
                    assert f"neighbor {peer['address']} remote-as " not in rendered
    for target in set(PLATFORMS) - {profile}:
        with pytest.raises(ConfigError):
            translate(target, model)


XE = """router bgp 64512
 template peer-session LAB
  remote-as 64513
 exit-peer-session
 template peer-policy BASE
  route-map LAB-IN in
 exit-peer-policy
 template peer-policy CHILD
  inherit peer-policy BASE 20
  route-map LAB-OUT out
 exit-peer-policy
 neighbor 2001:db8::1 inherit peer-session LAB
 address-family ipv6 unicast
  neighbor 2001:db8::1 activate
  neighbor 2001:db8::1 inherit peer-policy CHILD
 exit-address-family
"""


def test_xe_inherited_session_and_af_policy_are_separate():
    model = parse("iosxe", XE)
    bgp = model[ROOT]["routing"]["bgp"]
    defs = bgp["peer-templates"]["definition"]
    assert [r["name"] for r in defs] == ["LAB", "BASE", "CHILD"]
    assert defs[-1]["config"] == {
        "parent-policy": "BASE",
        "sequence": 20,
        "route-map-out": "LAB-OUT",
    }
    assert bgp["neighbor"][0]["config"] == {
        "inherit-session": {"kind": "peer-session", "name": "LAB"}
    }
    assert bgp["afi-safi"][0]["peer"][0]["config"]["inherit-policy"] == "CHILD"
    rendered = translate("iosxe", model)
    assert "neighbor 2001:db8::1 remote-as" not in rendered
    assert parse("iosxe", rendered) == model
    with pytest.raises(ConfigError):
        merge(parse("iosxe", XE.replace("64513", "64515")), model)


@pytest.mark.parametrize(
    "before,after",
    [
        ("inherit peer-policy BASE 20", "inherit peer-policy CHILD 20"),
        ("inherit peer-policy BASE 20", "inherit peer-policy GONE 20"),
        ("inherit peer-policy BASE 20", "inherit peer-policy BASE 0"),
        ("inherit peer-policy BASE 20", "inherit peer-policy BASE 65536"),
        (
            "inherit peer-policy BASE 20",
            "inherit peer-policy BASE 20\n  inherit peer-policy BASE 30",
        ),
        ("inherit peer-session LAB", "inherit peer-session BASE"),
        ("inherit peer-policy CHILD", "inherit peer-policy MISSING"),
        ("exit-peer-session", "exit-peer-policy"),
        ("remote-as 64513", "remote-as 64513\n  remote-as 64513"),
        ("remote-as 64513", ""),
        ("remote-as 64513", "route-map UNEXPECTED in"),
        ("route-map LAB-IN in", "remote-as 64513"),
        ("template peer-policy CHILD", "template peer-policy BASE"),
        (
            "inherit peer-session LAB",
            "inherit peer-session LAB\n neighbor 2001:db8::1 remote-as 64513",
        ),
        (
            "inherit peer-policy CHILD",
            "inherit peer-policy CHILD\n  neighbor 2001:db8::1 route-map DIRECT in",
        ),
        (
            "neighbor 2001:db8::1 inherit peer-session LAB",
            "neighbor LABG peer-group\n neighbor LABG remote-as 64513\n neighbor 2001:db8::1 peer-group LABG",
        ),
    ],
)
def test_xe_rejects_conflicting_or_unresolved_inheritance(before, after):
    assert before in XE
    with pytest.raises(ConfigError):
        parse("iosxe", XE.replace(before, after))


@pytest.mark.parametrize(
    "profile,source",
    [
        ("ios", "router bgp 64512\n neighbor MISSING peer-group\n"),
        ("ios", "router bgp 64512\n neighbor 192.0.2.1 peer-group MISSING\n"),
        ("nxos", "router bgp 64512\n neighbor 192.0.2.1\n  inherit peer MISSING\n"),
        (
            "iosxr",
            "router bgp 64512\n session-group LAB\n  remote-as 64512\n neighbor 192.0.2.1\n  use neighbor-group LAB\n",
        ),
        ("eos", "router bgp 64512\n neighbor LAB peer group\n neighbor LAB remote-as 0\n"),
        ("vyos", "set protocols bgp peer-group FOO remote-as 64513\n"),
        (
            "vyos",
            "set protocols bgp system-as 64512\nset protocols bgp neighbor 192.0.2.1 peer-group MISSING\n",
        ),
    ],
)
def test_other_profiles_require_declared_consistent_session(profile, source):
    with pytest.raises(ConfigError):
        parse(profile, source)


def test_prebuilt_models_cannot_invent_parent_or_bypass_ordering():
    model = parse("iosxe", XE)
    defs = model[ROOT]["routing"]["bgp"]["peer-templates"]["definition"]
    defs.reverse()
    with pytest.raises(ConfigError):
        translate("iosxe", model)
    defs.reverse()
    del defs[2]["config"]["sequence"]
    with pytest.raises(ConfigError):
        translate("iosxe", model)
