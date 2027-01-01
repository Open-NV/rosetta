"""Static and sticky addresses in port-security configuration, not operational state."""

from copy import deepcopy

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate
from opennv_rosetta.openconfig import to_openconfig

P = "switchport port-security"
MAC = "0200.0000.00a1"
SECOND = "0200.0000.00a2"
STATIC = "mac-address " + MAC
LEARN = "mac-address sticky"
STICKY = LEARN + " " + SECOND


def raw(*children, profile="iosxe", mode="access"):
    name = {"nxos": "Ethernet1/17", "eos": "Ethernet17"}.get(profile, "GigabitEthernet1/0/17")
    base = f"interface {name}\n switchport mode {mode}\n {P}\n"
    return base + "".join(f" {P} {line}\n" for line in children)


def entries(model):
    return model[ROOT]["interfaces"]["interface"][0]["config"]["port-security"]["secure-address"]


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_static_and_sticky_bindings_preserve_interleaved_commands(profile):
    cfg = raw("maximum 2", STATIC + " vlan access", "violation restrict", LEARN, STICKY)
    model = parse(profile, cfg)
    assert entries(model) == [
        {"position": 3, "mac-address": MAC, "sticky": False, "vlan-role": "access"},
        {"position": 6, "mac-address": SECOND, "sticky": True},
    ]
    assert translate(profile, model).splitlines() == cfg.splitlines() + ["!"]
    assert parse(profile, translate(profile, model)) == model
    with pytest.raises(ConfigError):
        translate("nxos", model)
    with pytest.raises(ConfigError):
        to_openconfig(model, platform=profile)
    with pytest.raises(ConfigError):
        merge(model, parse(profile, cfg.replace(SECOND, "0200.0000.00b2")))
    result = check_device(profile, cfg, readback=cfg)
    assert not result.passed_offline_checks
    assert "secure-mac-binding-and-persistence-review-required" in result.candidate.issues


@pytest.mark.parametrize("profile", ["ios", "iosxe", "nxos"])
def test_address_identity_includes_explicit_trunk_vlan(profile):
    native = raw(
        "maximum 2", STATIC + " vlan 1", STATIC + " vlan 4094", profile=profile, mode="trunk"
    )
    model = parse(profile, native)
    assert [v["vlan-id"] for v in entries(model)] == [1, 4094]
    assert parse(profile, translate(profile, model)) == model
    with pytest.raises(ConfigError):
        parse(profile, native.replace(" vlan 4094", " vlan 1"))
    with pytest.raises(ConfigError):
        parse(profile, native.replace(" vlan 4094\n", "\n"))
    with pytest.raises(ConfigError):
        parse(profile, native + " switchport trunk allowed vlan 1-40\n")


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize("position", ["before", "after"])
def test_implicit_routed_port_cannot_carry_secure_bindings(profile, position):
    address = " ip address 192.0.2.1 255.255.255.0\n"
    security = f" {P}\n {P} {STATIC}\n"
    children = address + security if position == "before" else security + address
    with pytest.raises(ConfigError):
        parse(profile, "interface GigabitEthernet1/0/17\n" + children)


def test_nexus_short_words_round_trip_to_canonical_mac():
    native = raw("mac-address 0.aB.C vlan 125", profile="nxos", mode="trunk")
    model = parse("nxos", native)
    assert entries(model) == [
        {"position": 2, "mac-address": "0000.00ab.000c", "sticky": False, "vlan-id": 125}
    ]
    assert "mac-address 0000.00ab.000c vlan 125" in translate("nxos", model)
    with pytest.raises(ConfigError):
        parse(
            "nxos",
            raw("maximum 2", "mac-address 0.aB.C", "mac-address 0000.00ab.000c", profile="nxos"),
        )


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "commands",
    [
        (STICKY,),
        (STICKY, LEARN),
        (LEARN, STICKY, STATIC),
        ("maximum 2", STATIC, LEARN, LEARN + " " + MAC.upper()),
        ("maximum 2", STATIC, STATIC + " vlan access"),
        (STATIC, "mac-address " + SECOND, "maximum 2"),
        (STATIC + " vlan 125",),
        (STATIC + " vlan voice",),
        ("mac-address 0.0.1",),
        ("mac-address ffff.ffff.ffff",),
        ("mac-address 0100.5e00.0001",),
        ("mac-address 0000.0000.0000",),
        ("mac-address 0000.000g.0001",),
        (STATIC + " extra",),
    ],
)
def test_invalid_order_limits_and_binding_data(profile, commands):
    with pytest.raises(ConfigError):
        parse(profile, raw(*commands))


@pytest.mark.parametrize(
    "profile,commands",
    [
        ("eos", (STATIC,)),
        ("iosxe_sdwan", (STATIC,)),
        ("iosxe_sdwan", (LEARN, STICKY)),
        ("nxos", ("mac sticky", STICKY)),
        ("nxos", (STATIC + " vlan access",)),
        ("iosxe", (STATIC + " vlan access",)),
        ("ios", (STATIC + " vlan 4095",)),
        ("nxos", (STATIC + " vlan 0",)),
    ],
)
def test_unsupported_profile_or_trunk_selector(profile, commands):
    with pytest.raises(ConfigError):
        parse(profile, raw(*commands, profile=profile, mode="trunk"))


@pytest.mark.parametrize(
    "change",
    [
        {"position": True},
        {"position": 1},
        {"position": 4},
        {"position": 99},
        {"mac-address": "0300.0000.0001"},
        {"mac-address": MAC.upper()},
        {"sticky": 1},
        {"sticky": True},
        {"vlan-role": "voice"},
        {"vlan-id": True},
        {"vlan-role": "access", "vlan-id": 125},
        {"unknown": "field"},
    ],
)
def test_structured_input_cannot_bypass_binding_validation(change):
    model = parse("iosxe", raw("maximum 2", STATIC, "mac-address " + SECOND))
    bad = deepcopy(model)
    entries(bad)[0].update(change)
    with pytest.raises(ConfigError):
        validate(bad)
