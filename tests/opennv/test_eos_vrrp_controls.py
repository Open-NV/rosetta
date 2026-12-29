"""Typed EOS VRRP controls with exact EOS interface command syntax."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse, translate


def gateway(model, name="Ethernet1"):
    for interface in model["opennv-rosetta:device"]["interfaces"]["interface"]:
        if interface["name"] == name:
            return interface["config"]["gateway-group"][0]
    raise AssertionError(f"missing interface {name}")


def test_legacy_eos_vrrp_fixture_priority_is_input_only_alias():
    fixtures = Path(__file__).parents[2] / "fixtures/research/eos.json"
    case = next(row for row in json.loads(fixtures.read_text()) if row["id"] == "eos-vrrp")
    model = parse("eos", case["native"])
    assert gateway(model, "Vlan120")["priority"] == 110

    rendered = translate("eos", model)
    assert "vrrp 120 priority-level 110" in rendered
    assert "vrrp 120 priority 110" not in rendered
    assert parse("eos", rendered) == model


def test_eos_vrrp_explicit_controls_round_trip():
    native = """interface Ethernet1
 ip address 192.0.2.2/24
 no vrrp 42 preempt
 vrrp 42 priority-level 120
 vrrp 42 advertisement interval 5
 vrrp 42 tracked-object UPSTREAM decrement 20
 vrrp 42 tracked-object LINKDOWN shutdown
 vrrp 42 ipv4 192.0.2.1
 vrrp 42 ipv4 192.0.2.3 secondary
"""
    model = parse("eos", native)
    row = gateway(model)
    assert row["no-preempt"] is True
    assert row["advertisement-seconds"] == 5
    assert row["ipv4-secondary-address"] == ["192.0.2.3"]
    assert row["priority-track"] == [{"object": "UPSTREAM", "decrement": 20}]
    assert row["shutdown-track"] == [{"object": "LINKDOWN"}]

    rendered = translate("eos", model)
    assert " no vrrp 42 preempt" in rendered
    assert " vrrp 42 advertisement interval 5" in rendered
    assert " vrrp 42 tracked-object LINKDOWN shutdown" in rendered
    assert " vrrp 42 ipv4 192.0.2.3 secondary" in rendered
    assert parse("eos", rendered) == model


@pytest.mark.parametrize(
    "command",
    [
        "no vrrp 42 preempt\n vrrp 42 preempt",
        "no vrrp 42 preempt\n vrrp 42 preempt delay minimum 10",
        "vrrp 42 advertisement interval 0",
        "vrrp 42 advertisement interval 256",
        "vrrp 42 advertisement interval 5\n vrrp 42 advertisement interval 10",
        "vrrp 42 ipv4 192.0.2.1\n vrrp 42 ipv4 192.0.2.1 secondary",
        "vrrp 42 ipv4 192.0.2.1\n vrrp 42 ipv4 224.0.0.1 secondary",
        "vrrp 42 ipv4 192.0.2.3 secondary\n vrrp 42 ipv4 192.0.2.3 secondary",
        "vrrp 42 tracked-object LINKDOWN shutdown\n vrrp 42 tracked-object LINKDOWN shutdown",
        "vrrp 42 priority 120\n vrrp 42 priority-level 120\n vrrp 42 ipv4 192.0.2.1",
        "vrrp 42 priority 0\n vrrp 42 ipv4 192.0.2.1",
        "vrrp 42 priority 255\n vrrp 42 ipv4 192.0.2.1",
    ],
)
def test_eos_vrrp_rejects_invalid_or_ambiguous_controls(command):
    with pytest.raises(ConfigError):
        parse("eos", "interface Ethernet1\n " + command)


@pytest.mark.parametrize(
    "platform, command",
    [
        ("ios", "no vrrp 42 preempt\n vrrp 42 ip 192.0.2.1"),
        ("ios", "vrrp 42 tracked-object LINKDOWN shutdown\n vrrp 42 ip 192.0.2.1"),
        ("ios", "vrrp 42 ipv4 192.0.2.3 secondary\n vrrp 42 ip 192.0.2.1"),
        (
            "nxos",
            "vrrpv3 42 address-family ipv4\n  address 192.0.2.1 primary\n  advertisement interval 5",
        ),
    ],
)
def test_eos_controls_do_not_leak_to_other_profiles(platform, command):
    with pytest.raises(ConfigError):
        parse(platform, "interface Ethernet1\n " + command)


def test_eos_no_preempt_is_interface_scoped_and_group_scoped():
    with pytest.raises(ConfigError):
        parse("eos", "no vrrp 42 preempt\n")
    model = parse(
        "eos",
        "interface Ethernet1\n no vrrp 42 preempt\n vrrp 42 ipv4 192.0.2.1\n"
        "interface Ethernet2\n vrrp 42 ipv4 192.0.2.2\n",
    )
    assert gateway(model, "Ethernet1")["no-preempt"] is True
    assert "no-preempt" not in gateway(model, "Ethernet2")


def test_eos_tracked_shutdown_documented_object_name_validates():
    model = parse(
        "eos",
        "interface Vlan20\n"
        " ip address 10.1.1.3/24\n"
        " vrrp 15 priority-level 120\n"
        " vrrp 15 preempt delay minimum 30\n"
        " vrrp 15 tracked-object LAB-PEER-DOWN shutdown\n"
        " vrrp 15 ipv4 10.1.1.1\n",
    )
    assert gateway(model, "Vlan20")["shutdown-track"] == [{"object": "LAB-PEER-DOWN"}]
    rendered = translate("eos", model)
    assert "vrrp 15 tracked-object LAB-PEER-DOWN shutdown" in rendered
    assert parse("eos", rendered) == model
