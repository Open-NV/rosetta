"""Check the two SD-WAN address families, their attachment points and Manager readbacks."""

import copy
import json
import sys
from dataclasses import asdict
from pathlib import Path

import pytest

from opennv_rosetta import (
    ROOT,
    ConfigError,
    audit_readbacks,
    check_device,
    merge,
    parse,
    translate,
    validate,
)
from opennv_rosetta.cli import main
from opennv_rosetta.openconfig import to_openconfig
from opennv_rosetta.references import check_references
from opennv_rosetta.sdwan_session import parse_sdwan_session, render_sdwan_session

PROFILE = "iosxe_sdwan"
FOLDER = Path(__file__).parents[2] / "fixtures/manager/local-acl"
PREVIEW = (FOLDER.parent / "local-acl.json").read_text()
GOOD = (FOLDER / "readback.cfg").read_text()
PORT = "GigabitEthernet5"
V4 = "policy\n access-list INPUT\n  sequence 11\n   match\n    "
V6 = "policy\n ipv6 access-list INPUT\n  sequence 11\n   match\n    "
ACCEPT = "\n   action accept"
ATTACH = f"sdwan\n interface {PORT}\n  "


def roundtrip(text):
    doc = parse(PROFILE, text)
    rendered = translate(PROFILE, doc)
    assert parse(PROFILE, rendered) == doc
    return doc[ROOT]["sd-wan"]


def references(text):
    return {x.code for x in check_references(parse(PROFILE, text))}


def test_two_views_may_use_different_layouts_and_policy_order():
    expected = json.loads(PREVIEW)["newConfig"]
    assert expected == GOOD
    rendered = translate(PROFILE, parse(PROFILE, GOOD))
    assert "\n ipv6\n  access-list PARTNER6\n" in rendered
    assert rendered == (FOLDER / "sdwan.cfg").read_text()
    assert references(GOOD) == set()
    assert check_device(PROFILE, GOOD, readback=rendered).comparison == "equivalent-model"
    assert (
        "sdwan-local-access-group-direction-and-device-readback-required"
        in check_device(PROFILE, GOOD).candidate.issues
    )
    swapped = GOOD.replace(
        "  access-list PARTNER in\n  ipv6 access-list PARTNER6 in",
        "  ipv6 access-list PARTNER6 in\n  access-list PARTNER in",
    )
    result = audit_readbacks(PREVIEW, swapped, rendered)
    assert result.accepted and result.views_agree and result.preview.comparison == "different"
    assert result.running == result.sdwan_running == "matches-proposal"
    assert not result.findings


@pytest.mark.parametrize(
    ("file", "expected"),
    [
        ("moved-v4.cfg", "ipv4-acl-direction-changed"),
        ("changed-port.cfg", "ipv4-acl-port-changed"),
        ("missing-v6.cfg", "ipv6-acl-binding-missing"),
    ],
)
@pytest.mark.parametrize("view", ["running", "sdwan-running", "both"])
def test_saved_examples_identify_missing_attachment_moved_filter_and_port(file, expected, view):
    other = (FOLDER / file).read_text()
    result = audit_readbacks(
        PREVIEW, GOOD if view == "running" else other, GOOD if view == "sdwan-running" else other
    )
    assert not result.accepted
    assert result.views_agree == (view == "both")
    for side in ("sdwan-running", "running"):
        assert (f"{side}-{expected}" in result.findings) == (side == view or view == "both")
    assert ("device-views-disagree" in result.findings) == (view != "both")
    raw = json.dumps(asdict(result))
    assert not any(value in raw for value in ("PARTNER", "WEB", "198.51.100.", PORT, "8443"))


@pytest.mark.parametrize(
    ("old", "new", "code"),
    [
        ("default-action drop", "default-action accept", "ipv4-acl-default-changed"),
        ("  default-action drop\n", "", "ipv4-acl-default-changed"),
        ("sequence 10", "sequence 0", "ipv4-acl-sequences-changed"),
        ("action accept", "action drop", "ipv4-acl-action-changed"),
        ("count WEB", "count HTTPS", "ipv4-acl-action-changed"),
        ("traffic-class 10", "traffic-class 12", "ipv6-acl-match-changed"),
        (
            "access-list PARTNER6 in",
            "access-list PARTNER6 in\n  ipv6 access-list PARTNER6 out",
            "ipv6-acl-binding-unexpected",
        ),
        ("ipv6 access-list PARTNER6\n", "ipv6 access-list OTHER\n", "ipv6-acl-definitions-changed"),
    ],
)
def test_additional_differences_are_reported_without_values(old, new, code):
    result = audit_readbacks(PREVIEW, GOOD, GOOD.replace(old, new, 1))
    assert not result.accepted and f"running-{code}" in result.findings


def test_compare_from_cli(monkeypatch, capsys):
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "rosetta",
            "audit-preview",
            str(FOLDER.parent / "local-acl.json"),
            "--readbacks",
            str(FOLDER / "readback.cfg"),
            str(FOLDER / "missing-v6.cfg"),
        ],
    )
    with pytest.raises(SystemExit) as caught:
        main()
    assert caught.value.code == 1
    output = capsys.readouterr()
    assert (
        not output.err and "running-ipv6-acl-binding-missing" in json.loads(output.out)["findings"]
    )
    assert str(FOLDER) not in output.out


def test_interface_references_are_family_specific_and_cannot_resolve_against_classic_acls():
    assert references(ATTACH + "access-list PARTNER in") == {
        "sdwan-local-acl-interface",
        "sdwan-local-ipv4-acl-in",
    }
    wrong = GOOD.replace("ipv6 access-list PARTNER6 in", "ipv6 access-list PARTNER in")
    assert references(wrong) == {"sdwan-local-ipv6-acl-in"}
    same_name = GOOD.replace("PARTNER6", "PARTNER")
    assert not references(same_name)
    assert roundtrip(same_name)["managed-policy"]["ipv6-access-list"][0]["name"] == "PARTNER"
    assert "sdwan-local-ipv4-acl-out" in references(
        ATTACH + "access-list FILTER out\nip access-list extended FILTER\n 10 permit ip any any"
    )


@pytest.mark.parametrize(
    ("kind", "acl", "prefix", "entry", "family"),
    [
        ("data-prefix-list", "access-list", "ip-prefix", "198.51.100.0/24", "ipv4"),
        ("data-ipv6-prefix-list", "ipv6 access-list", "ipv6-prefix", "2001:db8:10::/48", "ipv6"),
    ],
)
def test_two_matching_list_dependencies_are_local_to_the_correct_family(
    kind, acl, prefix, entry, family
):
    source = f"policy lists {kind} CLIENTS\n {prefix} {entry}\n"
    text = (
        source
        + f"policy {acl} EDGE\n sequence 1\n  match\n   source-data-prefix-list CLIENTS\n   destination-data-prefix-list SERVERS\n  action drop\n   log"
    )
    assert references(text) == {f"sdwan-local-{family}-destination-prefix-list"}
    complete = source.replace("CLIENTS", "SERVERS") + text
    assert not references(complete)
    assert roundtrip(complete) == roundtrip(
        complete.replace("policy lists ", "policy lists\n ").replace(
            f"\n {prefix} ", f"\n  {prefix} "
        )
    )
    assert f"sdwan-local-{family}-source-prefix-list" in references(
        complete.replace(
            "policy lists " + kind + " CLIENTS",
            "policy lists " + kind.removeprefix("data-") + " CLIENTS",
        )
    )


def test_full_ipv6_policy_and_policer_reordered_before_reference():
    source = """policy
 ipv6
  access-list MEDIA
   sequence 200
    match
     source-ip 2001:db8::1/128
     destination-ip 2001:db8:1::/64
     next-header 17
     source-port 16384-32767
     destination-port 5004 5006
     packet-length 80-1500
     traffic-class 46
    action accept
     policer CAP
     count VOICE
     class VOICE-CLASS
   sequence 1
    match traffic-class 0
    action drop count LOW
 policer CAP
  burst 30000
  rate 100000
  exceed drop
sdwan interface GigabitEthernet5 ipv6 access-list MEDIA out"""
    data = roundtrip(source)
    acl = data["managed-policy"]["ipv6-access-list"][0]
    assert "default-action" not in acl
    first, second = acl["policy-sequence"]
    assert first["number"] == 1 and second["number"] == 200
    assert first["action"] == {"type": "drop", "count": "LOW"}
    assert second["action"]["policer"] == "CAP"
    assert second["match"]["source-port"] == [{"first": 16384, "last": 32767}]
    assert second["match"]["destination-port"] == [{"first": 5004}, {"first": 5006}]
    assert data["transport"][0]["local-access-group"] == [
        {"name": "MEDIA", "family": "ipv6", "direction": "out"}
    ]
    assert (
        "sdwan-local-policy-qos-class-review-required"
        in check_device(PROFILE, source).candidate.issues
    )


def test_both_directions_and_families_coexist_with_a_tunnel_and_implicit_default():
    source = """sdwan
 interface GigabitEthernet0/0/1.20
  access-list A in
  ipv6 access-list B in
  tunnel-interface
   encapsulation ipsec
   color mpls
  access-list C out
  ipv6 access-list D out"""
    row = roundtrip(source)["transport"][0]
    assert len(row["local-access-group"]) == 4
    assert row["tunnel"] == {"encapsulation": "ipsec", "color": "mpls"}
    ext = roundtrip(ATTACH + "access-list ACL in\n  tloc-extension GigabitEthernet6")
    assert ext["transport"][0]["tloc-extension"] == "GigabitEthernet6"
    assert "tunnel" not in ext["transport"][0]


@pytest.mark.parametrize(
    "line",
    [
        "source-port 0",
        "destination-port 0 65535",
        "packet-length 0-65535",
        "tcp syn",
        "source-ip 203.0.113.8",
        "destination-ip 203.0.113.8/32",
        "plp high",
        "protocol 255",
        "dscp 63",
    ],
)
def test_ipv4_boundary_matches_roundtrip(line):
    roundtrip(V4 + line + ACCEPT)


@pytest.mark.parametrize(
    "line",
    [
        "source-port 0-0",
        "destination-port 2-1",
        "destination-port 65536",
        "source-port -1",
        "packet-length 100-200 300",
        "source-port 1 1",
        "source-port 01",
        "destination-port 1,2",
        "destination-port 1--3",
        "packet-length 65536",
        "packet-length 101-100",
        "tcp ack",
        "source-data-prefix-list A B",
        "destination-data-prefix-list BAD!",
        "plp medium",
        "source-port",
    ],
)
@pytest.mark.parametrize("header", [V4, V6])
def test_malformed_common_match_is_rejected(header, line):
    with pytest.raises(ConfigError):
        parse(PROFILE, header + line + ACCEPT)


@pytest.mark.parametrize(
    ("header", "line"),
    [
        (V4, "traffic-class 10"),
        (V4, "next-header 6"),
        (V4, "protocol 256"),
        (V4, "dscp 64"),
        (V4, "protocol 17\n    tcp syn"),
        (V4, "source-ip 2001:db8::1/128"),
        (V4, "dscp 5\n    dscp 4"),
        (V6, "dscp 10"),
        (V6, "protocol 6"),
        (V6, "next-header 256"),
        (V6, "traffic-class 64"),
        (V6, "source-ip 192.0.2.0/24"),
        (V6, "next-header 58\n    tcp syn"),
    ],
)
def test_family_mismatch_and_conflicting_matches_fail(header, line):
    with pytest.raises(ConfigError):
        parse(PROFILE, header + line + ACCEPT)


@pytest.mark.parametrize(
    "text",
    [
        ATTACH + "access-list A in\n  access-list B in",
        ATTACH + "ipv6 access-list A out\n  ipv6 access-list A out",
        ATTACH + "access-list A both",
        ATTACH + "access-list A",
        ATTACH + "tunnel-interface\n   access-list A in",
        ATTACH + "access-list PRIVATE! out",
        ATTACH.replace(PORT, "Loopback1") + "access-list A in",
        ATTACH.replace(PORT, "Serial0/0") + "access-list A in",
        "policy\n ipv6",
        "policy\n ipv6\n  access-list B",
        V6 + "next-header 6\n   action drop class CLASS",
        V4 + "dscp 4\n   action accept\n    class A\n    class B",
        V6 + "next-header 17\n   action accept policer UNDEFINED",
    ],
)
def test_invalid_scope_and_bad_actions(text):
    with pytest.raises(ConfigError):
        parse(PROFILE, text)


@pytest.mark.parametrize(
    "value",
    [
        [{"first": True}],
        [{"first": 0, "last": 0}],
        [{"first": 65536}],
        [{"first": 44, "last": 66}, {"first": 80}],
        [{"first": 443}, {"first": 443}],
        [{"first": -1}],
        [{}],
        ["443"],
        "443",
        [],
    ],
)
def test_structured_port_input_is_strict(value):
    model = parse(PROFILE, GOOD)
    seq = model[ROOT]["sd-wan"]["managed-policy"]["access-list"][0]["policy-sequence"][0]
    seq["match"]["destination-port"] = value
    with pytest.raises(ConfigError):
        validate(model)


def test_binding_merge_and_projection_never_silently_change_scope():
    doc = parse(PROFILE, GOOD)
    other = copy.deepcopy(doc)
    other[ROOT]["sd-wan"]["transport"][0]["local-access-group"][0]["direction"] = "out"
    with pytest.raises(ConfigError):
        merge(other, doc)
    with pytest.raises(ConfigError):
        to_openconfig(doc, platform=PROFILE)
    for platform in ("ios", "iosxe", "iosxr", "nxos", "eos", "sonic", "vyos"):
        with pytest.raises(ConfigError):
            translate(platform, doc)
    session = parse_sdwan_session("config-transaction\n" + GOOD + "commit\nend\n")
    assert parse_sdwan_session(render_sdwan_session(session)) == session
