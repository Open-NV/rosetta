"""Independent checks of local isolation, egress flood control and scope."""

import json
from itertools import product
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate
from opennv_rosetta.openconfig import to_openconfig

FIXTURES = Path(__file__).parents[2] / "fixtures"
PORT = "GigabitEthernet1/0/1"
PROTECT = "switchport protected"
SECURE = "switchport port-security"
UCAST = "switchport block unicast"
MCAST = "switchport block multicast"
CONTROL = ("protected", "block-unknown-unicast", "block-unknown-multicast")


def native(*commands, name=PORT):
    return f"interface {name}\n" + "".join(f" {command}\n" for command in commands)


def config(model):
    return model[ROOT]["interfaces"]["interface"][0]["config"]


@pytest.mark.parametrize("platform", ["ios", "iosxe", "nxos"])
@pytest.mark.parametrize(("unicast", "multicast"), list(product([None, False, True], repeat=2)))
def test_egress_controls_independent_of_local_protection(platform, unicast, multicast):
    settings = [None, False, True] if platform != "nxos" else [None]
    name = "Ethernet1/3" if platform == "nxos" else PORT
    for protected in settings:
        states = [protected, unicast, multicast]
        values = {k: v for k, v in zip(CONTROL, states, strict=True) if v is not None}
        if not values:
            continue
        commands = [
            ("" if v else "no ") + c
            for c, v in zip((PROTECT, UCAST, MCAST), states, strict=True)
            if v is not None
        ]
        model = parse(platform, native(*reversed(commands), name=name))
        assert config(model)["port-isolation"] == {"profile": platform, **values}
        rendered = translate(platform, model)
        assert [s.strip() for s in rendered.splitlines()[1:-1]] == commands
        assert parse(platform, rendered) == model


@pytest.mark.parametrize("platform", ["ios", "iosxe", "nxos"])
def test_port_channel_cannot_be_exported_as_an_unrestricted_port(platform):
    raw = native(
        "switchport mode access", "switchport access vlan 125", UCAST, name="Port-channel5"
    )
    parsed = parse(platform, raw)
    assert parse(platform, translate(platform, parsed)) == parsed
    with pytest.raises(ConfigError):
        to_openconfig(parsed, platform=platform)
    with pytest.raises(ConfigError):
        translate("iosxe" if platform == "ios" else "ios", parsed)
    result = check_device(platform, raw, readback=raw)
    assert "switchport-unknown-flooding-review-required" in result.candidate.issues
    assert not result.passed_offline_checks


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
@pytest.mark.parametrize("commands", [(SECURE, PROTECT), (PROTECT, SECURE)])
def test_autonomous_catalyst_protection_excludes_secure_ports(platform, commands):
    with pytest.raises(ConfigError):
        parse(platform, native(*commands))
    model = parse(platform, native(SECURE, "no " + PROTECT, UCAST))
    assert parse(platform, translate(platform, model)) == model
    config(model)["port-isolation"]["protected"] = True
    with pytest.raises(ConfigError):
        validate(model)


@pytest.mark.parametrize("sticky", [True, False])
def test_manager_example_requires_review_even_if_cli_matches(sticky):
    commands = [SECURE, SECURE + " mac-address sticky"] if sticky else [SECURE]
    raw = native(*commands, PROTECT)
    model = parse("iosxe_sdwan", raw)
    port = config(model)
    assert port["port-isolation"] == {"profile": "iosxe_sdwan", "protected": True}
    assert port["port-security"].get("sticky", False) == sticky
    assert parse("iosxe_sdwan", translate("iosxe_sdwan", model)) == model
    report = check_device("iosxe_sdwan", raw, readback=raw)
    assert {
        "managed-protected-port-module-and-preview-required",
        "protected-port-local-forwarding-review-required",
    } <= set(report.candidate.issues)
    assert not report.passed_offline_checks
    with pytest.raises(ConfigError):
        translate("iosxe", model)


@pytest.mark.parametrize(
    "platform,raw",
    [
        ("ios", native(PROTECT, "no " + PROTECT)),
        ("iosxe", native(UCAST, UCAST)),
        ("ios", native("no switchport", PROTECT)),
        ("iosxe", native(PROTECT, "ip address 192.0.2.1 255.255.255.0")),
        ("iosxe", native(PROTECT, name="Vlan125")),
        ("iosxe", native(PROTECT, name="Port-channel0")),
        ("iosxe", native(UCAST, name="GigabitEthernet1/0/1.125")),
        ("iosxe", native("switchport block broadcast")),
        ("iosxe", native("switchport protected vlan 5")),
        ("iosxe_sdwan", native(PROTECT)),
        ("iosxe_sdwan", native(SECURE, "no " + PROTECT)),
        ("iosxe_sdwan", native(SECURE, UCAST)),
        ("iosxe_sdwan", native(SECURE, PROTECT, name="Port-channel1")),
        ("iosxe_sdwan", native("switchport mode trunk", SECURE, PROTECT)),
        ("nxos", native(PROTECT, name="Ethernet1/1")),
        ("nxos", native(UCAST, name=PORT)),
        ("eos", native(PROTECT, name="Ethernet1")),
        ("iosxr", native(PROTECT, name="GigabitEthernet0/0/0/1")),
        ("iosxe", PROTECT + "\n"),
    ],
)
def test_wrong_context_conflict_or_unqualified_command(platform, raw):
    with pytest.raises(ConfigError):
        parse(platform, raw)


def test_structured_validation_and_policy_replacement():
    model = parse("iosxe", native(PROTECT))
    other = parse("iosxe", native("no " + PROTECT))
    assert merge(model, model) == model
    with pytest.raises(ConfigError):
        merge(other, model)
    for invalid in [
        {"profile": "iosxe"},
        {"profile": "iosxe", "protected": "false"},
        {"profile": "nxos", "protected": True},
        {"profile": "iosxe_sdwan", "protected": True},
        {"profile": "iosxe", "block-broadcast": True},
    ]:
        config(model)["port-isolation"] = invalid
        with pytest.raises(ConfigError):
            validate(model)


def test_two_protected_access_ports_and_one_ordinary_port_are_distinct():
    inputs = json.loads((FIXTURES / "hardware/iosxe_sdwan.json").read_bytes())
    raw = next(r["native"] for r in inputs if r["id"] == "iosxe-sdwan-isolation-module-pair")
    model = parse("iosxe_sdwan", raw)
    ports = [row["config"] for row in model[ROOT]["interfaces"]["interface"]]
    assert [p["access-vlan"] for p in ports] == [125, 125, 125]
    assert [p.get("port-isolation", {}).get("protected") for p in ports] == [True, True, None]
    assert "sticky" in ports[0]["port-security"]
    assert "sticky" not in ports[1]["port-security"]
    assert "port-security" not in ports[2]
    assert "private-vlan" not in model[ROOT]


def test_vyos_member_flags_survive_on_the_correct_bridge_member():
    rows = json.loads((FIXTURES / "research/vyos.json").read_bytes())
    for key, expected in [("one", {"eth0"}), ("reverse", {"eth1"}), ("two", {"eth0", "eth1"})]:
        raw = next(r["native"] for r in rows if r["id"] == "vyos-isolation-bridge-" + key)
        model = parse("vyos", raw)
        members = config(model)["vyos-bridge"]["bridge-member"]
        assert {p["interface"] for p in members if p.get("isolated")} == expected
        assert parse("vyos", translate("vyos", model)) == model
