"""Scope, address selection, native syntax and negative DHCP relay controls."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, dhcp_relay, parse, translate, validate
from opennv_rosetta.render import normalized

BASE = Path(__file__).resolve().parents[2]
CASES = json.loads((BASE / "fixtures/supplements/dhcp-address-selection.json").read_bytes())
EXAMPLES = {item["id"]: item for item in CASES["cases"]}


@pytest.mark.parametrize("case", CASES["cases"], ids=EXAMPLES)
def test_documented_variants_round_trip(case):
    p, source = case["platform"], case["native"]
    assert CASES["sources"][p].startswith("https://www.") and case["assumption"]
    candidate = parse(p, source)
    result = translate(p, candidate)
    assert normalized(parse(p, result)) == normalized(candidate)
    report = check_device(p, source, readback=result)
    assert report.candidate.round_trip and report.comparison in ("equivalent-model", "identical")
    assert set(report.candidate.issues) == set(case["findings"])
    assert report.passed_offline_checks == (not case["findings"])
    if p == "nxos":
        assert result.startswith("feature dhcp\n") and result.count("feature dhcp\n") == 1
    for target in ("ios", "iosxe", "iosxe_sdwan", "nxos", "eos", "iosxr", "sonic", "vyos"):
        if target != p:
            with pytest.raises(ConfigError):
                translate(target, candidate)


def test_nxos_scope_and_family_are_independent():
    native = EXAMPLES["nxos-dual-stack"]["native"]
    candidate = parse("nxos", native)
    model = candidate[ROOT]["dhcp-relay"]
    assert model["global"] == {"profile": "nxos", "smart-relay": True, "ipv6-smart-relay": False}
    assert {r["family"]: r["smart-relay"] for r in model["address-selection"]} == {
        "ipv4": False,
        "ipv6": True,
    }
    result = translate("nxos", candidate)
    assert result.count("interface Ethernet1/2\n") == 1
    for command in (
        "ip dhcp smart-relay global",
        "no ipv6 dhcp smart-relay global",
        " no ip dhcp smart-relay",
        " ipv6 dhcp smart-relay",
    ):
        assert result.splitlines().count(command) == 1
    changed = native.replace("no ipv6 dhcp smart-relay global", "ipv6 dhcp smart-relay global")
    drift = check_device("nxos", native, readback=changed)
    assert drift.comparison == "different"
    assert drift.changed_fields == ("dhcp-relay/global/ipv6-smart-relay",)


def test_fixed_subnet_overrides_global_and_does_not_need_a_second_subnet():
    source = (
        EXAMPLES["nxos-fixed-primary"]["native"]
        .replace("feature dhcp\n", "feature dhcp\nip dhcp smart-relay global\n")
        .replace(" ip address 198.51.100.1/24 secondary\n", "")
    )
    assert check_device("nxos", source).passed_offline_checks
    wrong = source.replace("subnet-selection 192.0.2.1", "subnet-selection 192.0.2.9")
    assert check_device("nxos", wrong).candidate.issues == (
        "nxos-dhcp-subnet-selection-address-missing",
    )


def test_smart_relay_needs_two_usable_subnets_in_the_matching_family():
    for addr in ("192.0.2.12/24", "169.254.1.1/24"):
        native = EXAMPLES["eos-global"]["native"].replace("198.51.100.1/24", addr)
        assert (
            "dhcp-ipv4-smart-relay-additional-subnet-missing"
            in check_device("eos", native).candidate.issues
        )
        off = native + "interface Ethernet2\n no ip dhcp relay all-subnets\n"
        assert check_device("eos", off).passed_offline_checks
    dual = EXAMPLES["nxos-dual-stack"]["native"]
    single = dual.replace(" ipv6 address 2001:db8:101::1/64\n", "")
    assert (
        "dhcp-ipv6-smart-relay-additional-subnet-missing"
        in check_device("nxos", single).candidate.issues
    )


@pytest.mark.parametrize(
    ("platform", "fragment"),
    [
        ("ios", "interface GigabitEthernet1\n ip dhcp smart-relay"),
        ("iosxe", "ip dhcp smart-relay global"),
        ("iosxe", "ip dhcp smart-relay vrf RED"),
        ("iosxe", "ip dhcp smart-relay\nno ip dhcp smart-relay"),
        ("iosxe_sdwan", "interface GigabitEthernet1\n ip dhcp smart-relay"),
        ("nxos", "ip dhcp smart-relay global"),
        ("nxos", "feature dhcp\nip dhcp smart-relay"),
        ("nxos", "feature dhcp\ninterface Ethernet1/1\n ip dhcp smart-relay global"),
        (
            "nxos",
            "feature dhcp\ninterface Ethernet1/1\n ip dhcp smart-relay\n ip dhcp relay subnet-selection 192.0.2.1",
        ),
        ("nxos", "feature dhcp\ninterface Vlan23\n ip dhcp relay subnet-selection 224.0.0.1"),
        ("nxos", "feature dhcp\ninterface Vlan23\n ip dhcp relay subnet-selection 2001:db8::10"),
        (
            "nxos",
            "feature dhcp\ninterface Ethernet1/1\n ipv6 dhcp smart-relay\n no ipv6 dhcp smart-relay",
        ),
        ("eos", "ip dhcp relay all-subnets"),
        ("eos", "interface Ethernet1\n ip dhcp relay all-subnets default"),
        ("eos", "interface Ethernet1\n switchport\n ip dhcp relay all-subnets"),
        ("eos", "interface Loopback1\n ip dhcp relay all-subnets"),
        ("eos", "interface Ethernet1\n ip dhcp relay all-subnets\n no ip dhcp relay all-subnets"),
        ("iosxr", "ip dhcp smart-relay"),
    ],
)
def test_reject_cross_scope_or_conflicting_commands(platform, fragment):
    with pytest.raises(ConfigError):
        parse(platform, fragment + "\n")


@pytest.mark.parametrize(
    "field",
    ["bad-state", "bad-reset", "mixed-profile", "no-feature", "empty", "mixed-choice", "v6-eos"],
)
def test_bad_bindings_rejected_in_model(field):
    model = parse("nxos", EXAMPLES["nxos-dual-stack"]["native"])
    relay = model[ROOT]["dhcp-relay"]
    rows = relay["address-selection"]
    if field == "bad-state":
        rows[0]["smart-relay"] = "true"
    elif field == "bad-reset":
        relay["global"]["ipv6-smart-relay"] = None
    elif field == "mixed-profile":
        rows[0]["profile"] = "eos"
    elif field == "no-feature":
        del model[ROOT]["system"]
    elif field == "empty":
        relay["address-selection"] = []
    elif field == "mixed-choice":
        rows[0]["subnet-selection"] = "192.0.2.1"
    else:
        rows[1]["profile"] = "eos"
    with pytest.raises(ConfigError):
        validate(model)


def test_source_interface_and_selection_keep_one_nxos_enable():
    data = (
        "feature dhcp\nip dhcp relay source-interface loopback0\nip dhcp smart-relay global\n"
        "interface Vlan100\n ip dhcp relay address 203.0.113.5\n no ip dhcp smart-relay\n!\n"
    )
    model = dhcp_relay.parse("nxos", data)
    assert dhcp_relay.render("nxos", model) == data
    wrong = deepcopy(model)
    wrong["address-selection"][0]["smart-relay"] = 1
    with pytest.raises(ConfigError):
        dhcp_relay.render("nxos", wrong)
    with pytest.raises(ConfigError):
        dhcp_relay.render("eos", model)


def test_gateway_order_is_significant_when_eos_smart_relay_is_active():
    first = " ip address 198.51.100.1/24 secondary"
    second = " ip address 203.0.113.65/27 secondary"
    base = EXAMPLES["eos-global"]["native"]
    for local, expected in [
        ("", "different"),
        (" no ip dhcp relay all-subnets\n", "equivalent-model"),
    ]:
        a = base.replace(first, local + first + "\n" + second)
        b = base.replace(first, local + second + "\n" + first)
        assert check_device("eos", a, readback=b).comparison == expected


def test_nested_prefix_is_not_a_separate_client_network():
    source = EXAMPLES["eos-global"]["native"].replace("198.51.100.1/24", "192.0.2.129/25")
    report = check_device("eos", source)
    assert "dhcp-ipv4-smart-relay-additional-subnet-missing" in report.candidate.issues


@pytest.mark.parametrize(
    "interface", ["Ethernet1", "Ethernet1/0", "Ethernet0/1", "Vlan4095", "Port-Channel1"]
)
def test_reject_non_native_nexus_port_names(interface):
    with pytest.raises(ConfigError):
        parse("nxos", f"feature dhcp\ninterface {interface}\n ip dhcp smart-relay\n")


@pytest.mark.parametrize("address", ["0.0.0.6", "240.0.0.10", "255.255.255.255", "169.254.1.2"])
def test_reject_reserved_subnet_selection(address):
    with pytest.raises(ConfigError):
        parse(
            "nxos", f"feature dhcp\ninterface Vlan100\n ip dhcp relay subnet-selection {address}\n"
        )
