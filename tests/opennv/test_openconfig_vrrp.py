"""VRRPv2 over routed Ethernet through the bundled OpenConfig IPv4 address model."""

import json
import sys
from copy import deepcopy
from itertools import product
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, cli, parse, translate
from opennv_rosetta.openconfig import INTERFACES, IPV4, from_openconfig, to_openconfig

BASE = Path(__file__).resolve().parents[2] / "fixtures/portable/vrrp-v2"
SOURCES = json.loads((BASE / "sources.json").read_text())
GOLDEN = json.loads((BASE / "openconfig.json").read_text())
PROFILES = ("ios", "iosxe", "iosxr", "iosxe_sdwan", "nxos", "eos", "vyos", "sonic")


def native(profile):
    ext = {"sonic": "json", "vyos": "set"}.get(profile, "cfg")
    return (BASE / f"{profile}.{ext}").read_text()


def expected(profile):
    tree = deepcopy(GOLDEN)
    port = tree[INTERFACES]["interface"][0]
    port["name"] = port["config"]["name"] = SOURCES[profile]["port"]
    return tree


def address(tree):
    port = tree[INTERFACES]["interface"][0]
    return port["subinterfaces"]["subinterface"][0][IPV4]["addresses"]["address"][0]


def settings(tree):
    return address(tree)["vrrp"]["vrrp-group"][0]["config"]


def export(model, profile):
    return to_openconfig(
        model, platform=profile, vrrp_version="2+3" if profile == "iosxe_sdwan" else None
    )


def convert(tree, target):
    port = tree[INTERFACES]["interface"][0]["name"]
    return from_openconfig(
        tree,
        platform=target,
        interface_map={port: SOURCES[target]["port"]},
        vrrp_version="2+3" if target == "iosxe_sdwan" else 2,
        vrrp_group="EDGE" if target == "vyos" else None,
    )


@pytest.mark.parametrize(("source", "target"), list(product(PROFILES, repeat=2)))
def test_documented_native_to_openconfig_to_all_targets(source, target):
    original = parse(source, native(source))
    tree = export(original, source)
    assert tree == expected(source)
    result = convert(tree, target)
    assert result == parse(target, native(target))
    assert parse(target, translate(target, result)) == result
    assert export(result, target) == expected(target)
    assert tree == expected(source)
    assert original == parse(source, native(source))


@pytest.mark.parametrize("target", PROFILES)
@pytest.mark.parametrize("number,priority", [(1, 1), (255, 254), (42, None)])
def test_boundary_vrids_and_priorities(target, number, priority):
    tree = expected("ios")
    group = address(tree)["vrrp"]["vrrp-group"][0]
    group["virtual-router-id"] = settings(tree)["virtual-router-id"] = number
    if priority is None:
        del settings(tree)["priority"]
    else:
        settings(tree)["priority"] = priority
    result = convert(tree, target)
    assert parse(target, translate(target, result)) == result
    assert address(export(result, target)) == address(tree)


@pytest.mark.parametrize("target", ["ios", "iosxe", "eos", "iosxr", "sonic"])
@pytest.mark.parametrize("seconds", [1, 40])
def test_whole_seconds_to_centiseconds(target, seconds):
    tree = expected("ios")
    settings(tree)["advertisement-interval"] = seconds * 100
    result = convert(tree, target)
    rendered = translate(target, result)
    assert parse(target, rendered) == result
    assert settings(export(result, target)) == settings(tree)
    if target == "eos":
        assert f"vrrp 42 advertisement interval {seconds}\n" in rendered
    if target in ("ios", "iosxe"):
        assert f"vrrp 42 timers advertise {seconds}\n" in rendered


@pytest.mark.parametrize("target", ["eos", "sonic", "vyos"])
def test_no_preemption_survives_conversion(target):
    tree = expected("ios")
    settings(tree)["preempt"] = False
    result = convert(tree, target)
    assert parse(target, translate(target, result)) == result
    assert settings(export(result, target))["preempt"] is False


@pytest.mark.parametrize("target", ["ios", "iosxe", "iosxr", "vyos"])
def test_preempt_delay(target):
    tree = expected("ios")
    settings(tree)["preempt-delay"] = 12
    if target in {"ios", "iosxe"}:
        settings(tree)["preempt"] = True
    result = convert(tree, target)
    assert parse(target, translate(target, result)) == result
    assert settings(export(result, target)) == settings(tree)


@pytest.mark.parametrize("version", [None, True, "2", 2.0, 3])
def test_import_needs_explicit_vrrp_protocol_version(version):
    with pytest.raises(ConfigError):
        from_openconfig(GOLDEN, platform="ios", vrrp_version=version)


@pytest.mark.parametrize(
    "field,value",
    [
        ("priority", 255),
        ("priority", 0),
        ("virtual-router-id", 41),
        ("virtual-address", ["192.0.2.96"]),
        ("virtual-address", ["192.0.2.97"]),
        ("virtual-address", ["192.0.2.103"]),
        ("virtual-address", ["198.51.100.1"]),
        ("virtual-address", ["2001:db8::1"]),
        ("virtual-address", []),
        ("virtual-address", ["192.0.2.100", "192.0.2.101"]),
        ("advertisement-interval", 101),
        ("advertisement-interval", 4100),
        ("accept-mode", True),
        ("preempt-delay", 42),
    ],
)
def test_unsafe_or_lossy_import_fails(field, value):
    tree = expected("ios")
    settings(tree)[field] = value
    with pytest.raises(ConfigError):
        convert(tree, "eos")


def test_missing_virtual_address():
    tree = expected("ios")
    del settings(tree)["virtual-address"]
    with pytest.raises(ConfigError):
        convert(tree, "eos")


def test_second_group_on_same_link_must_be_distinct():
    tree = expected("ios")
    groups = address(tree)["vrrp"]["vrrp-group"]
    other = deepcopy(groups[0])
    other["virtual-router-id"] = other["config"]["virtual-router-id"] = 43
    groups.append(other)
    with pytest.raises(ConfigError):
        convert(tree, "eos")
    other["config"]["virtual-address"] = ["192.0.2.99"]
    target = convert(tree, "eos")
    assert parse("eos", translate("eos", target)) == target
    assert address(to_openconfig(target, platform="eos")) == address(tree)
    with pytest.raises(ConfigError):
        convert(tree, "vyos")


@pytest.mark.parametrize(
    "options",
    [
        {"platform": "ios", "vrrp_group": "EDGE"},
        {"platform": "vyos", "interface_map": {"GigabitEthernet0/1": "eth0"}},
        {"platform": None},
    ],
)
def test_local_group_label_rules(options):
    with pytest.raises(ConfigError):
        from_openconfig(GOLDEN, vrrp_version=2, **options)


@pytest.mark.parametrize(
    "profile,old,new",
    [
        ("iosxr", " version 2", " version 3"),
        ("iosxr", " version 2", ""),
        ("iosxe_sdwan", "  vrrpv2", ""),
        ("eos", " no switchport", ""),
        ("nxos", "feature vrrp", ""),
        ("nxos", "no shutdown", "shutdown"),
        ("nxos", "no shutdown", ""),
        ("sonic", '"version": "2"', '"version": "3"'),
        ("vyos", "192.0.2.100/29", "192.0.2.100/30"),
        ("eos", " vrrp 42 ipv4 ", " vrrp 42 disabled\n vrrp 42 ipv4 "),
        ("ios", "192.0.2.100", "192.0.2.97"),
        ("ios", "192.0.2.100", "192.0.2.107"),
    ],
)
def test_ambiguous_or_incompatible_native_input(profile, old, new):
    text = native(profile)
    assert old in text
    candidate = parse(profile, text.replace(old, new))
    with pytest.raises(ConfigError):
        export(candidate, profile)


def test_cli_translation_and_validation(monkeypatch, capsys):
    for command, target in [("validate", ["--target", "eos"]), ("translate", ["eos"])]:
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "rosetta",
                command,
                *target,
                str(BASE / "openconfig.json"),
                "--openconfig",
                "--vrrp-version",
                "2",
                "--rename-interface",
                "GigabitEthernet0/1=Ethernet1",
            ],
        )
        cli.main()
        output = capsys.readouterr().out
        if command == "validate":
            assert json.loads(output) == GOLDEN
        else:
            assert parse("eos", output) == parse("eos", native("eos"))


def test_options_cannot_be_ignored():
    tree = expected("ios")
    del address(tree)["vrrp"]
    with pytest.raises(ConfigError):
        convert(tree, "eos")
    with pytest.raises(ConfigError):
        to_openconfig(parse("ios", native("ios")), platform="iosxe")


@pytest.mark.parametrize("version", [None, 2])
def test_mixed_version_requires_explicit_confirmation(version):
    model = parse("iosxe_sdwan", native("iosxe_sdwan"))
    with pytest.raises(ConfigError, match="2\\+3"):
        to_openconfig(model, platform="iosxe_sdwan", vrrp_version=version)
    with pytest.raises(ConfigError, match="2\\+3"):
        from_openconfig(expected("iosxe_sdwan"), platform="iosxe_sdwan", vrrp_version=version)
    with pytest.raises(ConfigError):
        from_openconfig(GOLDEN, platform="ios", vrrp_version="2+3")


def test_managed_compatibility_cli(monkeypatch, capsys):
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "rosetta",
            "parse",
            "iosxe_sdwan",
            str(BASE / "iosxe_sdwan.cfg"),
            "--openconfig",
            "--vrrp-version",
            "2+3",
        ],
    )
    cli.main()
    assert json.loads(capsys.readouterr().out) == expected("iosxe_sdwan")
