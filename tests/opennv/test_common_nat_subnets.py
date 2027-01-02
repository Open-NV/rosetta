"""Keep host offsets and match boundaries in IOS and standalone XE network NAT."""

import json
from pathlib import Path

import pytest
from yangson.enumerations import ContentType
from yangson.exceptions import YangsonException

from opennv_rosetta import ROOT, ConfigError, check_device, check_nat_flows, parse, translate
from opennv_rosetta.model import datamodel
from opennv_rosetta.openconfig import to_openconfig

EXAMPLES = Path(__file__).parents[2] / "examples"
RAW = (EXAMPLES / "ios-partner-subnet-nat.cfg").read_text()
FLOWS = (EXAMPLES / "ios-partner-subnet-nat-flows.json").read_text()
RULE = RAW.splitlines()[-1]
PROFILES = ["ios", "iosxe"]


@pytest.mark.parametrize("profile,separator", [("ios", " "), ("ios", ""), ("iosxe", " ")])
@pytest.mark.parametrize("suffix", ["", " extendable"])
def test_static_network_preserves_rule_and_packet_decisions(profile, suffix, separator):
    raw = RAW.replace(" /26", separator + "/26" + suffix)
    model = parse(profile, raw)
    mapping = {
        "position": 1,
        "local-address": "192.0.2.64",
        "global-address": "203.0.113.128",
        "network-prefix-length": 26,
    }
    if suffix:
        mapping["extendable"] = True
    assert model[ROOT]["nat44"]["static-mapping"] == [mapping]
    result = translate(profile, model)
    assert RULE + suffix in result.splitlines()
    assert parse(profile, result) == model
    assert check_device(profile, raw, readback=result).comparison == "equivalent-model"
    with pytest.raises(ConfigError):
        to_openconfig(model, platform=profile)
    report = check_nat_flows(profile, raw, FLOWS)
    assert report["passed_known_checks"]
    assert [row["actual"] for row in report["results"]] == [
        "static",
        "static",
        "no-match",
        "no-match",
        "no-match",
        "no-match",
    ]
    assert report == check_nat_flows(profile, result, FLOWS)


@pytest.mark.parametrize("profile", PROFILES)
def test_every_offset_in_both_directions_for_a_non_octet_prefix(profile):
    inbound, outbound = json.loads(FLOWS)[:2]
    cases = []
    for offset in range(64):
        local = f"192.0.2.{64 + offset}"
        public = f"203.0.113.{128 + offset}"
        cases.append(
            dict(inbound, destination=public, expected={"kind": "static", "address": local})
        )
        cases.append(dict(outbound, source=local, expected={"kind": "static", "address": public}))
    assert check_nat_flows(profile, RAW, json.dumps(cases))["passed_known_checks"]
    cases[0]["expected"]["address"] = "192.0.2.65"
    mismatch = check_nat_flows(profile, RAW, json.dumps(cases[:1]))
    assert mismatch["results"][0]["different"] == ["address"]


@pytest.mark.parametrize("suffix", ["", " extendable", " stateless"])
def test_xe_requires_a_separate_prefix_token(suffix):
    with pytest.raises(ConfigError, match="Separate the IOS XE NAT network prefix"):
        parse("iosxe", RULE.replace(" /26", "/26") + suffix + "\n")


def test_stateless_is_explicit_and_specific_to_autonomous_xe():
    raw = RULE + " stateless\n"
    model = parse("iosxe", raw)
    assert model[ROOT]["nat44"]["static-mapping"][0]["stateless"] is True
    assert translate("iosxe", model) == raw
    assert check_device("iosxe", raw, readback=RULE + "\n").comparison == "different"
    with pytest.raises(ConfigError):
        parse("ios", raw)


@pytest.mark.parametrize("profile", ["nxos", "iosxe_sdwan", "iosxr", "eos"])
def test_do_not_infer_static_network_support_for_another_profile(profile):
    with pytest.raises(ConfigError):
        parse(profile, RULE + "\n")


@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize(
    "bad",
    [
        "192.0.2.65 203.0.113.128 /26",
        "192.0.2.64 203.0.113.129 /26",
        "192.0.2.64/26 203.0.113.128/26",
        "192.0.2.64 203.0.113.128 /33",
        "192.0.2.64 203.0.113.128 /0",
        "192.0.2.64 203.0.113.128 /26 extendable stateless",
        "192.0.2.64 203.0.113.128 /26 vrf BLUE",
        "192.0.2.64 203.0.113.128 /26 arbitrary",
        "192.0.2.64 203.0.113.128",
    ],
)
def test_invalid_network_and_unsupported_qualifiers_fail_closed(profile, bad):
    with pytest.raises(ConfigError):
        parse(profile, "ip nat inside source static network " + bad + "\n")


@pytest.mark.parametrize(
    "extra",
    [
        "network 192.0.2.96 203.0.113.0 /27",
        "network 192.0.2.0 203.0.113.160 /27",
        "192.0.2.65 203.0.113.1",
        "192.0.2.1 203.0.113.189 vrf RED",
        "tcp 192.0.2.200 443 203.0.113.170 443 extendable",
        "udp 192.0.2.94 53 interface GigabitEthernet0/1 53",
    ],
)
@pytest.mark.parametrize("reverse", [True, False])
def test_overlap_is_rejected_in_either_order(extra, reverse):
    lines = [RULE, "ip nat inside source static " + extra]
    with pytest.raises(ConfigError):
        parse("iosxe", "\n".join(lines[::-1] if reverse else lines) + "\n")


def test_adjacent_prefixes_do_not_overlap_and_are_not_expanded():
    raw = (
        "ip nat inside source static network 10.0.0.0 100.0.0.0 /8\n"
        "ip nat inside source static network 11.0.0.0 101.0.0.0 /8\n"
    )
    model = parse("ios", raw)
    assert len(model[ROOT]["nat44"]["static-mapping"]) == 2
    assert translate("ios", model) == raw


@pytest.mark.parametrize(
    "edit",
    [
        {"network-prefix-length": 0},
        {"network-prefix-length": 33},
        {"vrf": "BLUE"},
        {"protocol": "tcp", "local-port": 10, "global-port": 11},
        {"stateless": True, "extendable": True},
    ],
)
def test_unsafe_typed_changes_fail_in_yang_and_renderer(edit):
    model = parse("iosxe", RAW)
    model[ROOT]["nat44"]["static-mapping"][0].update(edit)
    with pytest.raises(YangsonException):
        datamodel().from_raw(model).validate(ctype=ContentType.config)
    with pytest.raises(ConfigError):
        translate("iosxe", model)


def test_public_block_review_includes_interface_and_used_pool_addresses():
    warning = "nat44-static-public-address-overlap-review-required"
    normal = check_device("iosxe", RAW).candidate.issues
    assert "nat44-static-network-return-route-review-required" in normal
    assert warning not in normal
    occupied = RAW.replace("198.51.100.1", "203.0.113.161")
    assert warning in check_device("iosxe", occupied).candidate.issues
    with_pool = RAW + "ip nat pool PUB 203.0.113.170 203.0.113.175 prefix-length 24\n"
    assert warning not in check_device("iosxe", with_pool).candidate.issues
    active = with_pool + "ip nat inside source list 10 pool PUB overload\n"
    assert warning in check_device("iosxe", active).candidate.issues


def test_do_not_infer_precedence_for_an_overlapping_dynamic_rule():
    raw = RAW + (
        "ip access-list standard OUTBOUND\n permit 192.0.2.0 0.0.0.255\n!\n"
        "ip nat inside source list OUTBOUND interface GigabitEthernet0/1 overload\n"
    )
    with pytest.raises(ConfigError):
        check_nat_flows("iosxe", raw, FLOWS)
