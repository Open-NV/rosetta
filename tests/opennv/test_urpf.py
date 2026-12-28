import json
import re
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.urpf import consume, lines, validate

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "fixtures/research"


EXISTING = {
    "ios": "ios-rpf",
    "iosxe": "iosxe-rpf-check",
    "nxos": "nxos-ip-verify-rpf",
    "iosxr": "iosxr-urpf-loose-interface",
    "eos": "eos-urpf-loose-mode",
    "vyos": "vyos-more-ipv6-source-validation",
}


@pytest.mark.parametrize("profile,case_id", EXISTING.items())
def test_existing_research_example_round_trips(profile, case_id):
    cases = json.loads((FIXTURES / f"{profile}.json").read_text())
    native = next(case["native"] for case in cases if case["id"] == case_id)
    if profile == "vyos":
        match = re.fullmatch(r"set interfaces ethernet (eth[0-9]+(?:\.[0-9]+)?) (.+)", native)
        assert match
        name, command = match.groups()
        expected = native
    else:
        header, command = native.strip().splitlines()
        name = header.removeprefix("interface ")
        command = command.strip()
        expected = command
    config = {}
    assert consume(profile, name, command, config)
    validate(name, config)
    assert lines(profile, name, config) == [expected]


@pytest.mark.parametrize(
    "profile,name,command,family,mode",
    [
        (
            "ios",
            "GigabitEthernet0/1",
            "ip verify unicast source reachable-via any",
            "ipv4",
            "loose",
        ),
        (
            "iosxe",
            "GigabitEthernet0/0/1",
            "ipv6 verify unicast source reachable-via any allow-default",
            "ipv6",
            "loose",
        ),
        ("nxos", "Ethernet1/1", "ipv6 verify unicast source reachable-via rx", "ipv6", "strict"),
        (
            "iosxr",
            "HundredGigE0/0/0/0",
            "ipv6 verify unicast source reachable-via any allow-default",
            "ipv6",
            "loose",
        ),
        (
            "eos",
            "Vlan410",
            "ipv6 verify unicast source reachable-via rx allow-default",
            "ipv6",
            "strict",
        ),
        ("vyos", "eth8.410", "ip source-validation loose", "ipv4", "loose"),
    ],
)
def test_documented_profile_variants(profile, name, command, family, mode):
    config = {}
    assert consume(profile, name, command, config)
    assert config["urpf"]["profile"] == profile
    assert config["urpf"][family]["mode"] == mode
    validate(name, config)
    rendered = lines(profile, name, config)
    assert len(rendered) == 1
    assert command in rendered[0]


@pytest.mark.parametrize(
    "profile,name,command",
    [
        ("ios", "Tunnel10", "ip verify unicast source reachable-via rx"),
        ("iosxe", "Serial0/0/0", "ip verify unicast source reachable-via rx"),
        ("nxos", "Loopback0", "ip verify unicast source reachable-via any"),
        ("iosxr", "ATM0/0", "ipv4 verify unicast source reachable-via rx"),
        ("eos", "Management1", "ip verify unicast source reachable-via any"),
        ("vyos", "pppoe0", "ip source-validation strict"),
        ("ios", "GigabitEthernet0/1", "ip verify unicast source reachable-via strict"),
        ("iosxr", "TenGigE0/0/0/0", "ip verify unicast source reachable-via rx"),
    ],
)
def test_rejects_non_ethernet_or_unqualified_syntax(profile, name, command):
    assert not consume(profile, name, command, {})


def test_duplicate_family_and_unsupported_allow_default_fail_closed():
    cfg = {}
    assert consume("ios", "GigabitEthernet0/1", "ip verify unicast source reachable-via any", cfg)
    with pytest.raises(ConfigError):
        consume("ios", "GigabitEthernet0/1", "ip verify unicast source reachable-via rx", cfg)
    assert not consume(
        "nxos", "Ethernet1/1", "ip verify unicast source reachable-via rx allow-default", {}
    )
    with pytest.raises(ConfigError):
        lines(
            "ios",
            "GigabitEthernet0/1",
            {"urpf": {"ipv4": {"mode": "strict", "allow-default": True}}},
        )


def test_empty_invalid_and_unknown_typed_values_fail_validation():
    for config in (
        {"urpf": {}},
        {"urpf": {"profile": "ios"}},
        {"urpf": {"profile": "ios", "ipv4": {}}},
        {"urpf": {"profile": "ios", "ipv4": {"mode": "strict", "unknown": True}}},
        {"urpf": {"profile": "vyos", "ipv4": {"mode": "disabled", "allow-default": True}}},
    ):
        with pytest.raises(ConfigError):
            validate("GigabitEthernet0/1", config)


def test_cross_profile_rendering_rejects_unrepresentable_state():
    config = {"urpf": {"profile": "vyos", "ipv4": {"mode": "disabled"}}}
    assert lines("vyos", "eth0", config) == [
        "set interfaces ethernet eth0 ip source-validation disable"
    ]
    with pytest.raises(ConfigError):
        lines("ios", "GigabitEthernet0/1", config)
    config = {"urpf": {"profile": "eos", "ipv6": {"mode": "strict", "allow-default": True}}}
    assert lines("eos", "Vlan100", config) == [
        "ipv6 verify unicast source reachable-via rx allow-default"
    ]
    with pytest.raises(ConfigError):
        lines("nxos", "Ethernet1/1", config)
    with pytest.raises(ConfigError):
        lines("ios", "Vlan100", config)


@pytest.mark.parametrize(
    "profile,native",
    [
        ("ios", "interface GigabitEthernet0/1\n ip verify unicast source reachable-via rx\n"),
        ("iosxe", "interface GigabitEthernet0/1\n ipv6 verify unicast source reachable-via any\n"),
        ("nxos", "interface ethernet 1/1\n ip verify unicast source reachable-via any\n"),
        ("iosxr", "interface TenGigE0/0/0/1\n ipv4 verify unicast source reachable-via rx\n"),
        ("eos", "interface vlan 100\n ip verify unicast source reachable-via any\n"),
        ("vyos", "set interfaces ethernet eth1 ipv6 source-validation strict\n"),
    ],
)
def test_public_parser_and_renderer_keep_profile_boundaries(profile, native):
    model = parse(profile, native)
    rendered = translate(profile, model)
    assert parse(profile, rendered) == model
    with pytest.raises(ConfigError):
        translate(next(item for item in EXISTING if item != profile), model)


def test_packaged_schema_limits_urpf_to_interface_config():
    from opennv_rosetta import validate

    setting = {"profile": "ios", "ipv4": {"mode": "strict"}, "ipv6": {"mode": "loose"}}
    cfg = {"name": "GigabitEthernet0/1", "urpf": setting}
    port = {"name": cfg["name"], "config": cfg}
    model = {"opennv-rosetta:device": {"interfaces": {"interface": [port]}}}
    assert validate(model) == model
    with pytest.raises(ConfigError):
        validate({"opennv-rosetta:device": {"system": {"config": {"urpf": setting}}}})
    del setting["profile"]
    with pytest.raises(ConfigError):
        validate(model)


def test_managed_defect_reproduction_is_inspectable_but_cannot_render():
    from opennv_rosetta import inspect

    cases = json.loads((FIXTURES / "iosxe_sdwan.json").read_text())
    case = next(row for row in cases if row["id"] == "iosxe-sdwan-urpf-cli-addon-defect-reproducer")
    assert "CSCwj48608" in case["source"]
    statements = inspect("iosxe_sdwan", case["native"]).statements
    assert len(statements) == 2
    assert statements[1].parents == ("interface GigabitEthernet0/0/1",)
    assert statements[1].command == "ip verify unicast source reachable-via any allow-default"
    with pytest.raises(ConfigError, match="outside the typed profile"):
        parse("iosxe_sdwan", case["native"])
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", parse("iosxe", case["native"]))
