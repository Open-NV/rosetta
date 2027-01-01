"""Learning, aging and static entries are independent settings."""

from copy import deepcopy

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate

COMMAND = "mac address-table learning vlan "
VLAN = "vlan 314\n   no mac address learning\n"
PORT = "interface Ethernet2\n   no switchport mac address learning\n"
FLAG = "mac-learning-disabled-flooding-review-required"


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_catalyst_list_and_range_with_explicit_enable_and_untouched_vlan(profile):
    raw = (
        "vlan 314\nvlan 315\nvlan 316\nvlan 317\nvlan 318\n"
        "mac address-table aging-time 0 vlan 315\n"
        f"no {COMMAND}314-315, 318\n{COMMAND}317\n"
    )
    candidate = parse(profile, raw)
    assert candidate[ROOT]["mac-learning"] == {
        "profile": profile,
        "vlan": [{"vlan-id": n, "enabled": n == 317} for n in (314, 315, 317, 318)],
    }
    rendered = translate(profile, candidate)
    assert rendered.index("vlan 318\n") < rendered.index(COMMAND)
    assert parse(profile, rendered) == candidate
    review = check_device(profile, raw).candidate
    assert not review.unresolved and not review.passed
    assert {FLAG, "mac-aging-disabled"} <= set(review.issues)
    assert FLAG not in check_device(profile, COMMAND + "314\n").candidate.issues
    assert {r.code for r in check_device(profile, COMMAND + "314\n").candidate.unresolved} == {
        "mac-learning-vlan"
    }
    assert "mac-learning" not in parse(profile, "mac address-table aging-time 0\n")[ROOT]
    with pytest.raises(ConfigError):
        merge(candidate, parse(profile, COMMAND + "314\n"))


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "bad",
    [
        "",
        "-1",
        "0",
        "4095",
        "05",
        "3-2",
        "2,,3",
        "2,3,2",
        "2-4,4",
        "all",
        "none",
        "3 4",
        "1" * 1000,
    ],
)
def test_catalyst_bad_expression(profile, bad):
    with pytest.raises(ConfigError):
        parse(profile, "no " + COMMAND + bad + "\n")


def test_release_specific_vlan_boundaries():
    for p, first in (("ios", 1), ("iosxe", 2)):
        raw = f"no {COMMAND}{first},4094\n"
        candidate = parse(p, raw)
        assert parse(p, translate(p, candidate)) == candidate
    with pytest.raises(ConfigError):
        parse("iosxe", "no " + COMMAND + "1\n")


def test_eos_vlan_block_and_interface_are_separate():
    raw = (
        "vlan 314-315\n   no mac address learning\n"
        "interface Port-Channel21\n   switchport mode trunk\n   switchport mac address learning\n"
        + PORT
        + "   switchport access vlan 314\n"
    )
    model = parse("eos", raw)
    assert model[ROOT]["mac-learning"] == {
        "profile": "eos",
        "vlan": [{"vlan-id": n, "enabled": False} for n in (314, 315)],
        "interface": [
            {"name": "Ethernet2", "enabled": False},
            {"name": "Port-Channel21", "enabled": True},
        ],
    }
    rendered = translate("eos", model)
    assert rendered.count("interface Ethernet2\n") == 1
    assert rendered.splitlines().count("vlan 314") == 1
    assert rendered.splitlines().count(" no mac address learning") == 2
    assert parse("eos", rendered) == model
    assert FLAG in check_device("eos", raw).candidate.issues
    for field in ("vlans", "interfaces"):
        bad = deepcopy(model)
        del bad[ROOT][field]
        with pytest.raises(ConfigError):
            validate(bad)


@pytest.mark.parametrize("profile", ["ios", "iosxe", "nxos", "iosxe_sdwan", "iosxr"])
def test_no_implicit_mapping_between_learning_commands(profile):
    with pytest.raises(ConfigError):
        parse(profile, VLAN)
    with pytest.raises(ConfigError):
        parse(profile, PORT)
    with pytest.raises(ConfigError):
        translate(profile, parse("eos", VLAN + PORT))
    if profile not in {"ios", "iosxe"}:
        with pytest.raises(ConfigError):
            parse(profile, "no " + COMMAND + "314\n")


@pytest.mark.parametrize(
    "profile,raw",
    [
        ("ios", COMMAND + "3\nno " + COMMAND + "3"),
        ("iosxe", "interface GigabitEthernet1\n no " + COMMAND + "3"),
        ("iosxe", "default mac address-table learning"),
        ("eos", "no " + COMMAND + "314"),
        ("eos", "interface Ethernet1\n no mac address learning"),
        ("eos", "vlan 123\n no switchport mac address learning"),
        ("eos", PORT + " switchport mac address learning"),
        ("eos", PORT + " no switchport"),
        ("eos", PORT.replace("Ethernet2", "Vlan314")),
        ("eos", PORT.replace("Ethernet2", "Ethernet2.42")),
        ("eos", VLAN + " mac address learning"),
        ("eos", VLAN.replace("no ", "default ")),
        ("eos", "no mac address learning"),
    ],
)
def test_ambiguous_or_incorrect_scope(profile, raw):
    with pytest.raises(ConfigError):
        parse(profile, raw + "\n")


@pytest.mark.parametrize(
    "row",
    [
        {"vlan-id": 314, "enabled": 0},
        {"vlan-id": 314, "enabled": None},
        {"vlan-id": 314},
        {"vlan-id": True, "enabled": False},
        {"vlan-id": 4095, "enabled": False},
        {"vlan-id": 314, "enabled": False, "mode": "static"},
    ],
)
def test_bad_model_is_never_rendered(row):
    with pytest.raises(ConfigError):
        translate("ios", {ROOT: {"mac-learning": {"profile": "ios", "vlan": [row]}}})
