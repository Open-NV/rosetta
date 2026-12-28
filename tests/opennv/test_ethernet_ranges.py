"""The expanded candidate must equal explicit per-port intent."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, inspect, parse, translate

RESEARCH = Path(__file__).resolve().parents[2] / "fixtures/research"


def fixture(platform, name):
    rows = json.loads((RESEARCH / f"{platform}.json").read_text())
    return next(r["native"] for r in rows if r["id"] == platform + "-" + name)


@pytest.mark.parametrize(
    "platform,name,count",
    [
        ("ios", "etherchannel-lacp", 3),
        ("ios", "range-lacp-passive", 3),
        ("ios", "range-access-ports", 4),
        ("iosxe", "range-ten-gig-active", 3),
        ("iosxe", "range-stack-uplinks", 5),
        ("iosxe", "range-trunk-native", 3),
    ],
)
def test_range_and_individual_interface_representation_agree(platform, name, count):
    text = fixture(platform, name)
    assert inspect(platform, text).native() == text
    model = parse(platform, text)
    rendered = translate(platform, model)
    assert "interface range" not in rendered
    assert len(model[ROOT]["interfaces"]["interface"]) == count
    assert parse(platform, rendered) == model
    check = check_device(platform, text, readback=rendered)
    assert check.comparison == "equivalent-model"
    assert "ethernet-range-port-and-capability-review-required" in check.candidate.issues
    assert not check.passed_offline_checks


def test_stack_members_checked_individually_including_other_switch():
    text = fixture("iosxe", "range-stack-uplinks")
    rendered = translate("iosxe", parse("iosxe", text))
    ports = [f"TenGigabitEthernet{switch}/1/{port}" for switch in (1, 2) for port in (1, 2)]
    for port in ports:
        expected = f"interface {port}\n channel-group 24 mode active"
        assert rendered.count(expected) == 1
        changed = rendered.replace(expected, expected.replace("active", "passive"))
        assert check_device("iosxe", text, readback=changed).comparison == "different"


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
def test_five_ranges_and_ethernet_membership(platform):
    group = " , ".join(f"GigabitEthernet1/0/{i} - {i + 1}" for i in range(1, 11, 2))
    actual = "interface range " + group + "\n switchport mode access\n switchport access vlan 10\n"
    expected = "".join(
        f"interface GigabitEthernet1/0/{i}\n switchport mode access\n switchport access vlan 10\n"
        for i in range(1, 11)
    )
    assert parse(platform, actual) == parse(platform, expected)
    with pytest.raises(ConfigError):
        parse(platform, actual.replace(group, group + " , GigabitEthernet1/0/12"))


@pytest.mark.parametrize(
    "selector",
    [
        "GigabitEthernet1/0/1-2",
        "GigabitEthernet1/0/1- 2",
        "GigabitEthernet1/0/01 - 2",
        "GigabitEthernet1/0/2 - 1",
        "GigabitEthernet1/0/1 - 1",
        "GigabitEthernet1/0/1 - 513",
        "GigabitEthernet1/0/1 - 2 , GigabitEthernet1/0/2 - 4",
        "GigabitEthernet1/0/1 - 2,GigabitEthernet1/0/4",
        "GigabitEthernet1/0/1 - 2 , 4",
        "GigabitEthernet1/0/1 - 2/0/2",
        "GigabitEthernet1/0/1.10 - 14",
        "Vlan10 - 13",
        "macro LAB",
        "Loopback0 - 3",
    ],
)
def test_malformed_ambiguous_or_unbounded_selectors_fail(selector):
    with pytest.raises(ConfigError):
        parse("ios", f"interface range {selector}\n shutdown\n")


@pytest.mark.parametrize(
    "children",
    [
        "",
        " ip address 192.0.2.1 255.255.255.0",
        " service instance 1 ethernet\n  encapsulation dot1q 1",
        " shutdown\n  no shutdown",
        " channel-group 2 mode unsupported",
        " shutdown\ninterface GigabitEthernet1/0/1\n no shutdown",
        " shutdown\ninterface range GigabitEthernet1/0/2 - 4\n no shutdown",
    ],
)
def test_ambiguous_or_dangerous_replication_rejects(children):
    with pytest.raises(ConfigError):
        parse("iosxe", "interface range GigabitEthernet1/0/1 - 2\n" + children + "\n")


@pytest.mark.parametrize("platform", ["iosxr", "nxos", "iosxe_sdwan", "eos"])
def test_catalyst_range_grammar_is_scoped(platform):
    with pytest.raises(ConfigError):
        parse(platform, "interface range GigabitEthernet1/0/1 - 2\n shutdown\n")


def test_repeated_expansion_has_a_total_budget():
    native = "".join(
        f"interface range GigabitEthernet{i}/0/1 - 512\n shutdown\n" for i in range(1, 66)
    )
    with pytest.raises(ConfigError, match="excessive"):
        parse("iosxe", native)
