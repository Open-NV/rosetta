"""Persistent DirectFlow rules and the boundary between parsing and hardware evidence."""

import json
from copy import deepcopy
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
from opennv_rosetta.eos_directflow import KEY
from tools.typed_cases import vectors

BASE = Path(__file__).resolve().parents[2]
FIXTURES = BASE / "fixtures"
TYPED = {
    item["id"]: item
    for item in json.loads((FIXTURES / "typed/eos.json").read_text())
    if item["id"].startswith("directflow-")
}
HARDWARE = [
    row
    for row in json.loads((FIXTURES / "hardware/eos.json").read_text())
    if row["feature"] == "DirectFlow"
]
REVIEW = "eos-directflow-hardware-and-policy-review-required"
OVERLAP = "eos-directflow-equal-priority-overlap-review-required"


def test_catalog_has_independent_structured_examples_and_physical_checks():
    assert len(TYPED) == 6
    assert TYPED == {
        row["id"]: row for row in vectors("eos") if row["id"].startswith("directflow-")
    }
    assert len(HARDWARE) == 5
    for hw in HARDWARE:
        assert hw["source"] == "https://www.arista.com/en/um-eos/eos-directflow"
        result = parse("eos", hw["native"])
        assert result[ROOT][KEY]["enabled"] is False
        assert parse("eos", translate("eos", result)) == result
        report = check_device("eos", hw["native"])
        assert report.candidate.round_trip
        assert REVIEW in report.candidate.issues
        assert not report.passed_offline_checks


@pytest.mark.parametrize("name", TYPED)
def test_expected_models_and_eos_only_rendering(name):
    example = TYPED[name]
    expected = example["expected"]
    assert parse("eos", example["native"]) == expected
    actual = translate("eos", expected)
    assert parse("eos", actual) == expected
    assert actual.count("      exit\n") == len(expected[ROOT][KEY].get("flow", []))
    assert actual.endswith("   exit\n")
    for platform in set(PLATFORMS) - {"eos"}:
        with pytest.raises(ConfigError):
            translate(platform, expected)


def test_documented_two_rule_example_stays_disabled_and_flags_review():
    source = (BASE / "examples/eos-directflow.cfg").read_text()
    assert source == next(r["native"] for r in HARDWARE if r["id"] == "eos-directflow-ordered-icmp")
    model = parse("eos", source)
    raw = translate("eos", model)
    assert raw.startswith("directflow\n   shutdown\n")
    check = check_device("eos", source, readback=raw)
    assert check.comparison == "equivalent-model"
    assert REVIEW in check.candidate.issues
    assert not check.passed_offline_checks
    enabled = TYPED["directflow-transport"]["expected"]
    assert translate("eos", enabled).endswith("      exit\n   no shutdown\n   exit\n")
    assert REVIEW in check_device("eos", "directflow\n   no shutdown\n").candidate.issues


def test_multiple_rules_with_a_global_neighbor_preserve_scope_and_priority():
    text = TYPED["directflow-transport"]["native"]
    full = "hostname leaf-01\n" + text + "\ninterface Ethernet1\n description lab\n"
    value = parse("eos", full)
    assert [row["priority"] for row in value[ROOT][KEY]["flow"]] == [65535, 10]
    assert parse("eos", translate("eos", value)) == value
    assert OVERLAP not in check_device("eos", full).candidate.issues
    tied = full.replace("priority 10", "priority 65535")
    assert OVERLAP in check_device("eos", tied).candidate.issues
    observed = full.replace("destination port 443", "destination port 444")
    assert check_device("eos", full, readback=observed).comparison != "equivalent-model"
    assert merge(value, value) == value
    with pytest.raises(ConfigError, match="unit"):
        merge(parse("eos", tied), value)


@pytest.mark.parametrize(
    ("match", "action"),
    [
        ("ethertype arp", "drop"),
        ("ethertype 2054", "output interface port-channel 10"),
        ("source mac 0200.0000.0100 mask ffff.ffff.ff00", "set source mac 0200.0000.0003"),
        ("destination mac 0200.0000.0002", "ingress mirror ethernet 4"),
        ("ip protocol 6\n      match tcp flag ack", "output interface cpu"),
        ("ip protocol 17\n      match source port 0", "output nexthop 192.0.2.2"),
        ("ip protocol 1\n      match icmp code 0\n      match icmp type 0", "drop"),
        ("ip protocol 255", "set ip tos 255"),
        ("input interface Ethernet2/1", "output interface Ethernet2/2"),
        ("input interface Port-Channel10", "set vlan 0"),
    ],
)
def test_match_and_action_variants(match, action):
    text = (
        "directflow\n   shutdown\n   flow EDGE-1\n      priority 0\n"
        "      timeout hard 4294967295\n      timeout idle 0\n"
        f"      match {match}\n      action {action}\n"
    )
    model = parse("eos", text)
    assert parse("eos", translate("eos", model)) == model


@pytest.mark.parametrize(
    "field",
    [
        "priority 65536",
        "timeout idle -1",
        "timeout hard 4294967296",
        "match vlan 0",
        "match vlan 4095",
        "match vlan 10 mask 0",
        "match vlan 10 mask 4096",
        "match ip tos 256",
        "match ethertype 65536",
        "match cos 8",
        "match ip protocol 256",
        "match input interface Ethernet0",
        "match input interface port-channel 2/1",
        "match source ip 192.0.2.1/24",
        "match destination ip 2001:db8::1",
        "match destination mac 01:02:03:04:05:06",
        "match source ip 192.0.2.1\n  match ip protocol tcp",
        "match ethertype arp\n  match ip protocol udp",
        "match icmp type 8",
        "no persistent",
        "action set vlan 4095",
        "action output nexthop vrf RED invalid",
        "action set traffic-class 8",
        "action output interface Ethernet1\n  action output nexthop 192.0.2.2",
        "action output interface Ethernet1\n  action drop",
        "action drop\n  action drop",
        "action set ip tos 256",
        "action set source mac invalid",
    ],
)
def test_invalid_combinations(field):
    # Always supply the other half of a rule so an unrelated missing action cannot mask a defect.
    match = "" if field.startswith("match ") else "  match input interface ethernet 1\n"
    action = "" if field.startswith("action ") else "  action drop\n"
    with pytest.raises(ConfigError):
        parse("eos", f"directflow\n flow RULE\n{match}  {field}\n{action}")


@pytest.mark.parametrize(
    ("path", "key", "value"),
    [
        ("", "name", "X\nshutdown"),
        ("", "persistent", False),
        ("", "idle-timeout", True),
        ("", "priority", 65536),
        ("match", "source-port", 25),
        ("match", "vlan", True),
        ("match", "vlan-mask", 0),
        ("match", "ip-protocol", "icmp"),
        ("match", "source-mac-mask", "ffff.ffff.0000"),
        ("match", "source-ip", "192.0.2.0/24"),
        ("action", "output-interface", "Ethernet1\nexit"),
        ("action", "drop", True),
        ("action", "next-hop-vrf", "PRIVATE"),
        ("action", "set-vlan", False),
    ],
)
def test_forged_models_do_not_bypass_native_checks(path, key, value):
    model = deepcopy(TYPED["directflow-vlan-output"]["expected"])
    row = model[ROOT][KEY]["flow"][0]
    if key == "ip-protocol":
        row["match"]["destination-port"] = 53
    if key == "source-ip":
        row["match"]["ip-tos"] = 20
    (row[path] if path else row)[key] = value
    with pytest.raises(ConfigError):
        validate(model)
