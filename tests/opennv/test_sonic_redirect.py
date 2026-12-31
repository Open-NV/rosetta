"""Reproduce native next-hop selections independently of direct FRR policies."""

import csv
import hashlib
import json
from pathlib import Path

import pytest

from lab.sonic.export_campaign import canonical_input
from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate
from opennv_rosetta.openconfig import to_openconfig
from opennv_rosetta.references import check_references

BASE = Path(__file__).parents[2]
PLAN = json.loads((BASE / "lab/sonic/campaign-acl-redirect-14.json").read_text())
FOLDER = BASE / "fixtures/captures/sonic/campaigns" / PLAN["campaign_id"]
CASES = {
    row["id"]: row["native"]
    for row in json.loads((BASE / "fixtures/research/sonic.json").read_text())
    if row["id"].startswith("sonic-redirect-")
}
V4 = CASES["sonic-redirect-v4-single"]
V6 = CASES["sonic-redirect-v6-single"]
SINGLE = "192.0.2.1@Ethernet4"


def table(data):
    return data[ROOT]["packet-filters"]["access-list"][0]


def test_redirect_manifest_and_separate_feature_counts():
    manifest = json.loads((FOLDER / "manifest.json").read_text())
    assert manifest["passed"] == 14 and manifest["failed"] == 0
    for name in (
        "build_label",
        "source_revision",
        "artifact_sha256",
        "image_config_id",
        "campaign_id",
    ):
        assert PLAN[name] == manifest[name]
    assert PLAN["source_fixture_ids"] == list(CASES) == [r["case_id"] for r in manifest["cases"]]
    with (BASE / "inventory/matrix.csv").open() as source:
        matrix = {
            r["feature"]: r["typed_research"].split()
            for r in csv.DictReader(source)
            if r["platform"] == "sonic"
        }
    assert set(matrix["Policy-based routing"]) & set(CASES) == {
        k for k in CASES if not k.endswith("-port")
    }
    assert "sonic-redirect-v4-port" in matrix["Extended IPv4 ACLs"]
    assert "sonic-redirect-v6-port" in matrix["IPv6 ACLs"]


@pytest.mark.parametrize("key", CASES)
def test_guest_fields_return_exactly_and_warn_about_programming(key):
    capture = json.loads((FOLDER / f"{key}.json").read_text())
    source = CASES[key]
    before = json.loads(source)
    observed = capture["sanitized_readback_config"]
    assert capture["case_id"] == key and capture["status"] == "passed" and not capture["issues"]
    assert capture["input_sha256"] == hashlib.sha256(canonical_input(before)).hexdigest()
    assert observed == capture["expected_config"] == before
    assert capture["artifact"]["config_id"] == PLAN["image_config_id"]
    model = parse("sonic", source)
    assert json.loads(translate("sonic", model)) == observed
    assert parse("sonic", json.dumps(observed, sort_keys=True)) == model
    assert merge(model, model) == model
    result = check_device("sonic", source, readback=json.dumps(observed))
    assert result.comparison in {"equivalent-model", "identical"}
    assert {
        "sonic-unverified-path",
        "sonic-acl-redirect-programming-and-traffic-review-required",
    } <= set(result.candidate.issues)
    is_route = not key.endswith("-port")
    assert (
        "sonic-acl-next-hop-resolution-and-failover-review-required" in result.candidate.issues
    ) == is_route
    rule = table(model)["rule"][0]
    assert rule["action"] == "redirect"
    redirect = rule["sonic-redirect"]
    assert ("port" in redirect) != is_route
    assert ("redirect-next-hop" in redirect) == is_route
    assert redirect["encoding"] == (
        "packet-action" if key.endswith("compat") else "redirect-action"
    )
    with pytest.raises(ConfigError):
        to_openconfig(model)
    with pytest.raises(ConfigError):
        translate("vyos", model)


@pytest.mark.parametrize(
    "family,first,second", [(4, "192.0.2.1", "192.0.2.5"), (6, "2001:db8:1::1", "2001:db8:2::1")]
)
def test_two_neighbors_and_compatibility_form_preserve_order(family, first, second):
    key = f"sonic-redirect-v{family}-group"
    rule = table(parse("sonic", CASES[key]))["rule"][0]
    assert rule["sonic-redirect"]["redirect-next-hop"] == [
        {"position": 1, "address": first, "outgoing-interface": "Ethernet4"},
        {"position": 2, "address": second, "outgoing-interface": "Ethernet8"},
    ]
    old = CASES[key].replace('"REDIRECT_ACTION": "', '"PACKET_ACTION": "REDIRECT:')
    assert json.loads(translate("sonic", parse("sonic", old))) == json.loads(old)
    assert (
        check_device(
            "sonic", CASES[key], readback=CASES[key].replace("," + second + "@Ethernet8", "")
        ).comparison
        == "different"
    )


@pytest.mark.parametrize(
    "change",
    ["Ethernet8", "PortChannel1", "192.0.2.9@Ethernet4", "192.0.2.1", "192.0.2.1@Ethernet8"],
)
def test_changed_port_or_next_hop_needs_explicit_review(change):
    edited = V4.replace(SINGLE, change)
    assert check_device("sonic", V4, readback=edited).comparison == "different"
    with pytest.raises(ConfigError):
        merge(parse("sonic", V4), parse("sonic", edited))


@pytest.mark.parametrize(
    "target",
    [
        "",
        "Ethernet4,PortChannel1",
        "PortChannel10000",
        "192.0.2.1@PortChannel10000",
        "Ethernet4@Ethernet8",
        "192.0.2.1@",
        "@Ethernet0",
        "0.0.0.0",
        "224.0.0.1",
        "255.255.255.255",
        "127.0.0.1",
        "192.0.2.1@Vlan4095",
        "192.0.2.1@Ethernet4.0",
        "192.0.2.1@Loopback10",
        "192.0.2.1@Ethernet4@Ethernet8",
        "192.0.2.1 @Ethernet0",
        "192.0.2.1@Ethernet4,",
        SINGLE + "," + SINGLE,
        "2001:db8::1@Ethernet4",
        SINGLE + ",2001:db8::1",
        "192.0.2.1, Ethernet4",
        "192.0.2.1/32",
        "REDIRECT:192.0.2.1",
        "192.0.2.3;bad",
    ],
)
def test_ambiguous_invalid_or_cross_family_targets_fail(target):
    with pytest.raises(ConfigError):
        parse("sonic", V4.replace(SINGLE, target))


@pytest.mark.parametrize(
    "address", ["fe80::1", "fe80::1%Ethernet4", "::", "::1", "ff02::1", "192.0.2.1@Ethernet4"]
)
def test_ipv6_requires_a_unicast_hop_and_link_local_scope(address):
    with pytest.raises(ConfigError):
        parse("sonic", V6.replace("2001:db8:1::1@Ethernet4", address))


@pytest.mark.parametrize(
    "mutation",
    [
        {"PACKET_ACTION": "FORWARD"},
        {"PACKET_ACTION": "DROP"},
        {"PACKET_ACTION": "REDIRECT:" + SINGLE},
        {"REDIRECT_ACTION": None},
        {"REDIRECT_ACTION": {}},
        {"REDIRECT_ACTION": [SINGLE]},
    ],
)
def test_conflicting_or_non_string_actions_fail_even_for_rules_before_tables(mutation):
    data = json.loads(V4)
    data["ACL_RULE"]["EXTRANET4|PARTNER"].update(mutation)
    for sorted_keys in (False, True):
        with pytest.raises(ConfigError):
            parse("sonic", json.dumps(data, sort_keys=sorted_keys))


@pytest.mark.parametrize(
    "bad",
    [
        {"port": "Ethernet4"},
        {"redirect-next-hop": []},
        {"encoding": "forward"},
        {"redirect-next-hop": [{"position": 2, "address": "192.0.2.1"}]},
        {"redirect-next-hop": [{"position": 1, "address": "192.0.2.1@Ethernet4"}]},
        {
            "redirect-next-hop": [
                {"position": 1, "address": "192.0.2.1", "outgoing-interface": "Ethernet4,192.0.2.9"}
            ]
        },
    ],
)
def test_invalid_structured_destination_is_never_rendered_as_drop(bad):
    obj = parse("sonic", V4)
    table(obj)["rule"][0]["sonic-redirect"].update(bad)
    with pytest.raises(ConfigError):
        translate("sonic", obj)


@pytest.mark.parametrize(
    "change", ["omit", "accept", "drop", "egress", "default", "duplicate", "priority", "vyos"]
)
def test_reject_mismatched_action_binding_and_colliding_native_keys(change):
    obj = parse("sonic", CASES["sonic-redirect-v4-service"])
    acl = table(obj)
    first, second = acl["rule"]
    if change == "omit":
        del first["sonic-redirect"]
    elif change in {"accept", "drop"}:
        first["action"] = change
    elif change == "egress":
        acl["stage"] = "EGRESS"
    elif change == "default":
        acl["default-action"] = "accept"
    elif change == "duplicate":
        second["native-key"] = first["native-key"]
    elif change == "priority":
        second["priority"] = first["priority"]
    else:
        acl["native-platform"] = "vyos"
    with pytest.raises(ConfigError):
        validate(obj)


@pytest.mark.parametrize(
    "label,output,port", [("single", "egress", "Ethernet4"), ("port", "port", "Ethernet8")]
)
def test_resolve_local_ingress_and_egress_without_claiming_neighbor_reachability(
    label, output, port
):
    text = CASES[f"sonic-redirect-v4-{label}"]
    assert {r.code for r in check_references(parse("sonic", text))} == {
        "sonic-acl-redirect-ingress",
        f"sonic-acl-redirect-{output}",
    }
    raw = json.loads(text)
    raw["PORT"] = {name: {"admin_status": "up"} for name in ["Ethernet0", port]}
    assert not check_references(parse("sonic", json.dumps(raw)))
    assert (
        "sonic-acl-redirect-programming-and-traffic-review-required"
        in check_device("sonic", json.dumps(raw)).candidate.issues
    )


@pytest.mark.parametrize("target", ["PortChannel0001", "192.0.2.1@PortChannel0001"])
def test_padded_bundle_names_keep_their_identity(target):
    text = V4.replace(SINGLE, target)
    assert json.loads(translate("sonic", parse("sonic", text))) == json.loads(text)


def test_documented_configuration_matches_guest_input():
    source = (BASE / "docs/sonic-redirect.md").read_text()
    example = source.split("```json\n", 1)[1].split("\n```", 1)[0]
    assert json.loads(example) == json.loads(V4)
    model = parse("sonic", example)
    assert json.loads(translate("sonic", model)) == json.loads(example)


def test_ipv6_next_header_distinct_from_compatibility_spelling():
    text = CASES["sonic-redirect-v6-service"]
    modern = text.replace('"IP_PROTOCOL"', '"NEXT_HEADER"')
    flag = "sonic-ipv6-acl-ip-protocol-compatibility-review-required"
    for source, expected in [(text, True), (modern, False)]:
        model = parse("sonic", source)
        assert json.loads(translate("sonic", model)) == json.loads(source)
        assert (flag in check_device("sonic", source).candidate.issues) == expected
        assert (
            "sonic-acl-check-active-after-neighbor-change"
            in check_device("sonic", source).candidate.issues
        )
    assert check_device("sonic", text, readback=modern).comparison == "different"
    assert (
        "sonic-acl-redirect-group-member-state-review-required"
        in check_device("sonic", CASES["sonic-redirect-v6-group"]).candidate.issues
    )


@pytest.mark.parametrize("bad", ["06", "-1", "256", "tcp", "1", "17.0", " 6", "", 6, None, ["6"]])
def test_next_header_byte_and_port_qualifiers_must_agree(bad):
    rows = json.loads(CASES["sonic-redirect-v6-service"])
    rule = rows["ACL_RULE"]["EXTRANET6|PARTNER"]
    del rule["IP_PROTOCOL"]
    rule["NEXT_HEADER"] = bad
    with pytest.raises(ConfigError):
        parse("sonic", json.dumps(rows))


@pytest.mark.parametrize("same", [True, False])
def test_reject_two_protocol_selectors_regardless_of_database_order(same):
    rows = json.loads(CASES["sonic-redirect-v6-service"])
    rule = rows["ACL_RULE"]["EXTRANET6|PARTNER"]
    rule["NEXT_HEADER"] = "6" if same else "17"
    for config in (rule, dict(reversed(list(rule.items())))):
        rows["ACL_RULE"]["EXTRANET6|PARTNER"] = config
        with pytest.raises(ConfigError):
            parse("sonic", json.dumps(rows))
    data = parse("sonic", CASES["sonic-redirect-v6-service"])
    table(data)["rule"][0]["match"].append({"kind": "next-header", "value": rule["NEXT_HEADER"]})
    with pytest.raises(ConfigError):
        validate(data)


def test_next_header_requires_sonic_ipv6():
    with pytest.raises(ConfigError):
        parse("sonic", CASES["sonic-redirect-v4-service"].replace('"IP_PROTOCOL"', '"NEXT_HEADER"'))
    model = parse(
        "vyos",
        "set firewall ipv6 name EXAMPLE rule 10 protocol tcp\nset firewall ipv6 name EXAMPLE rule 10 action accept",
    )
    table(model)["rule"][0]["match"] = [{"kind": "next-header", "value": "6"}]
    with pytest.raises(ConfigError):
        validate(model)
