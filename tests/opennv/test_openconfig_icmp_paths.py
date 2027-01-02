"""Round-trip named and numeric ICMPv6 ACL match fields via OpenConfig."""

from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import parse, translate
from opennv_rosetta.model import ConfigError
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

BASE = Path(__file__).resolve().parents[2]
SOURCE = "iosxe"
TARGETS = ("ios", "iosxe", "nxos", "iosxr", "eos", "sonic")
PORTS = {
    "ios": "GigabitEthernet0/1",
    "iosxe": "GigabitEthernet1",
    "nxos": "Ethernet1/1",
    "iosxr": "GigabitEthernet0/0/0/1",
    "eos": "Ethernet1",
    "sonic": "Ethernet0",
}
ACL = "openconfig-acl:acl"
TYPES = {
    "nd-ns": "openconfig-icmpv6-types:NEIGHBOR_SOLICITATION",
    "nd-na": "openconfig-icmpv6-types:NEIGHBOR_ADVERTISEMENT",
    "packet-too-big": "openconfig-icmpv6-types:PACKET_TOO_BIG",
}


def enhanced_iosxe():
    text = (BASE / "fixtures/devices/acl/iosxe.cfg").read_text(encoding="utf-8")
    return text.replace(
        " deny ipv6 any any sequence 90",
        " permit icmp any any 2 sequence 30\n"
        " permit icmp any any nd-ns sequence 40\n"
        " permit icmp any any nd-na sequence 50\n"
        " deny ipv6 any any sequence 90",
    )


def rows(data):
    (acl_set,) = (item for item in data[ACL]["acl-sets"]["acl-set"] if item["name"] == "WEB6")
    return acl_set["acl-entries"]["acl-entry"]


def remap(value, mapping):
    if isinstance(value, dict):
        return {key: remap(item, mapping) for key, item in value.items()}
    if isinstance(value, list):
        return [remap(item, mapping) for item in value]
    return mapping.get(value, value)


def bindings(data):
    (interface,) = data[ACL]["interfaces"]["interface"]
    return interface


def test_iosxe_exports_icmpv6_protocol_and_type_identities_in_order():
    data = to_openconfig(parse(SOURCE, enhanced_iosxe()), platform=SOURCE)
    entries = rows(data)
    assert [entry["sequence-id"] for entry in entries] == [10, 20, 30, 40, 50, 90]
    assert [entry["actions"]["config"]["forwarding-action"] for entry in entries] == [
        "openconfig-acl:ACCEPT",
        "openconfig-acl:ACCEPT",
        "openconfig-acl:ACCEPT",
        "openconfig-acl:ACCEPT",
        "openconfig-acl:ACCEPT",
        "openconfig-acl:DROP",
    ]
    for entry, icmp_type in zip(
        entries[2:5], (TYPES["packet-too-big"], TYPES["nd-ns"], TYPES["nd-na"])
    ):
        assert entry["ipv6"]["config"]["protocol"] == 58
        assert entry["ipv6"]["icmpv6"]["config"]["type"] == icmp_type
    assert "icmpv6" not in entries[-1]["ipv6"]
    assert bindings(data)["interface-ref"]["config"]["interface"] == "GigabitEthernet1"
    assert bindings(data)["egress-acl-sets"]["egress-acl-set"][0]["config"]["set-name"] == "WEB6"


@pytest.mark.parametrize("target", TARGETS)
def test_icmpv6_acl_openconfig_cross_platform_and_back(target):
    source_model = parse(SOURCE, enhanced_iosxe())
    source_oc = to_openconfig(source_model, platform=SOURCE)
    mapped_port = PORTS[target]
    mapping = {"GigabitEthernet1": mapped_port}

    target_model = from_openconfig(source_oc, platform=target, interface_map=mapping)
    target_cli = translate(target, target_model)
    target_reparsed = parse(target, target_cli)
    target_oc = to_openconfig(target_reparsed, platform=target)
    expected_oc = remap(source_oc, mapping)
    assert target_oc == expected_oc, target

    reverse = {mapped_port: "GigabitEthernet1"}
    returned_model = from_openconfig(target_oc, platform=SOURCE, interface_map=reverse)
    returned = parse(SOURCE, translate(SOURCE, returned_model))
    assert returned == source_model, target
    assert to_openconfig(returned, platform=SOURCE) == source_oc


def test_icmpv6_acl_stays_unbound_for_vyos():
    source = parse(SOURCE, enhanced_iosxe().partition("interface ")[0])
    data = to_openconfig(source, platform=SOURCE)
    assert "interfaces" not in data[ACL]
    model = from_openconfig(data, platform="vyos")
    returned = parse("vyos", translate("vyos", model))
    assert to_openconfig(returned, platform="vyos") == data


def test_vyos_numeric_type_and_zero_or_nonzero_codes_round_trip_unbound():
    raw = """ipv6 access-list CODE6
 permit icmp any any 1 0 sequence 10
 permit icmp any any 1 7 sequence 20
 deny ipv6 any any sequence 90
!
"""
    source = parse(SOURCE, raw)
    data = to_openconfig(source, platform=SOURCE)
    assert "interfaces" not in data[ACL]
    entries = data[ACL]["acl-sets"]["acl-set"][0]["acl-entries"]["acl-entry"]
    assert [entry["ipv6"]["icmpv6"]["config"]["code"] for entry in entries[:2]] == [
        "openconfig-icmpv6-types:DST_UNREACHABLE_NO_ROUTE_TO_DST",
        "openconfig-icmpv6-types:DST_UNREACHABLE_ERR_IN_SRC_ROUTING_HDR",
    ]
    model = from_openconfig(data, platform="vyos")
    rendered = translate("vyos", model)
    assert "icmpv6 type 1" in rendered and "icmpv6 code 0" in rendered
    assert "icmpv6 code 7" in rendered
    returned = parse("vyos", rendered)
    assert to_openconfig(returned, platform="vyos") == data


def test_vyos_neighbor_name_spellings_export_to_standard_openconfig_identities():
    vyos = """set firewall ipv6 name WEB6 rule 10 protocol icmpv6
set firewall ipv6 name WEB6 rule 10 icmpv6 type-name nd-neighbor-solicit
set firewall ipv6 name WEB6 rule 10 action accept
set firewall ipv6 name WEB6 rule 20 protocol icmpv6
set firewall ipv6 name WEB6 rule 20 icmpv6 type-name nd-neighbor-advert
set firewall ipv6 name WEB6 rule 20 action accept
set firewall ipv6 name WEB6 rule 90 protocol all
set firewall ipv6 name WEB6 rule 90 action drop
"""
    iosxe = """ipv6 access-list WEB6
 permit icmp any any 135 sequence 10
 permit icmp any any 136 sequence 20
 deny ipv6 any any sequence 90
!
"""
    expected = to_openconfig(parse(SOURCE, iosxe), platform=SOURCE)
    observed = to_openconfig(parse("vyos", vyos), platform="vyos")
    assert observed == expected
    assert [entry["ipv6"]["icmpv6"]["config"]["type"] for entry in rows(observed)[:2]] == [
        TYPES["nd-ns"],
        TYPES["nd-na"],
    ]
    assert "icmpv6" not in rows(observed)[-1]["ipv6"]


@pytest.mark.parametrize(
    "mutate",
    [
        lambda entry: entry["ipv6"]["icmpv6"]["config"].update({"unexpected": "field"}),
        lambda entry: entry["ipv6"]["icmpv6"]["config"].update(
            {"type": "openconfig-icmpv6-types:NOT_A_TYPE"}
        ),
        lambda entry: entry["ipv6"]["config"].update({"protocol": 6}),
        lambda entry: entry["ipv6"]["icmpv6"]["config"].update(
            {"code": "openconfig-icmpv6-types:NEIGHBOR_SOLICITATION_NO_CODE"}
        ),
    ],
    ids=("extra-field", "unknown-type", "protocol-conflict", "unsupported-code"),
)
def test_unrepresentable_icmpv6_openconfig_is_rejected_without_mutation(mutate):
    data = to_openconfig(parse(SOURCE, enhanced_iosxe()), platform=SOURCE)
    changed = deepcopy(data)
    mutate(rows(changed)[2])
    before = deepcopy(changed)
    with pytest.raises(ConfigError):
        from_openconfig(changed, platform=SOURCE)
    assert changed == before


@pytest.mark.parametrize("target", TARGETS)
def test_fixed_policy_predicts_nine_decisions_including_zero_and_omitted_code(target):
    from json import loads

    from opennv_rosetta.acl_flow_check import check_acl_flows

    folder = BASE / "fixtures/devices/acl/icmpv6"
    raw = (folder / (target + (".json" if target == "sonic" else ".cfg"))).read_text()
    flows = (folder / "flows.json").read_text()
    result = check_acl_flows(target, raw, flows, interface=PORTS[target])
    assert result["passed_known_checks"] and result["binding_checked"]
    assert not result["forwarding_verified"]
    assert [row["sequence"] for row in result["results"]] == [70, 90, 30, 60, 90, 40, 50, 90, 90]
    original = loads((folder / "openconfig.json").read_text())
    assert to_openconfig(parse(target, raw), platform=target) == remap(
        original, {"GigabitEthernet1": PORTS[target]}
    )
    if target == "sonic":
        rules = loads(raw)["ACL_RULE"]
        assert rules["WEB6|RULE_30"]["NEXT_HEADER"] == "58"
        assert rules["WEB6|RULE_30"]["ICMPV6_TYPE"] == "2"
        assert rules["WEB6|RULE_30"]["ICMPV6_CODE"] == "0"
        assert "ICMPV6_CODE" not in rules["WEB6|RULE_40"]


def test_vyos_rejects_an_existing_interface_binding_when_converting_icmpv6_code():
    data = to_openconfig(parse(SOURCE, enhanced_iosxe()), platform=SOURCE)
    assert "interfaces" in data[ACL]
    with pytest.raises(ConfigError):
        from_openconfig(data, platform="vyos", interface_map={"GigabitEthernet1": "eth0"})
