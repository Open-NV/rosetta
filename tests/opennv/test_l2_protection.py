import json
from pathlib import Path

import pytest

from opennv_rosetta.model import ROOT, ConfigError, merge
from opennv_rosetta.parsers import parse
from opennv_rosetta.render import translate


def test_ios_dhcp_dai_vlan_ranges_roundtrip():
    native = """ip dhcp snooping
ip dhcp snooping vlan 120-122,130
ip arp inspection vlan 120-122
"""
    candidate = parse("ios", native)
    protection = candidate[ROOT]["l2-protection"]
    assert protection["dhcp-vlan"] == [120, 121, 122, 130]
    assert protection["dai-vlan"] == [120, 121, 122]
    assert parse("ios", translate("ios", candidate)) == candidate


def test_iosxe_interface_trust_rates_and_guard():
    native = """ip dhcp snooping
ip dhcp snooping vlan 10-12
ip arp inspection vlan 10-12
interface GigabitEthernet1/0/1
 switchport
 switchport mode access
 switchport access vlan 10
 ip dhcp snooping limit rate 40
 ip arp inspection limit rate 500 burst interval 4
 ip verify source
!
"""
    candidate = parse("iosxe", native)
    assert parse("iosxe", translate("iosxe", candidate)) == candidate
    row = candidate[ROOT]["l2-protection"]["interface"][0]["config"]
    assert row["dhcp-rate"] == 40
    assert row["dai-rate"] == 500
    assert row["ip-source-guard"] is True


def test_nxos_requires_feature_and_uses_profile_command():
    native = """feature dhcp
ip dhcp snooping
ip dhcp snooping vlan 120
ip arp inspection vlan 120
interface Ethernet1/48
 switchport
 switchport mode access
 switchport access vlan 120
 ip verify source dhcp-snooping-vlan
!
"""
    candidate = parse("nxos", native)
    assert "ip verify source dhcp-snooping-vlan" in translate("nxos", candidate)
    assert parse("nxos", translate("nxos", candidate)) == candidate
    device = candidate[ROOT]
    device["system"]["config"]["nxos-feature"] = []
    with pytest.raises(ConfigError):
        translate("nxos", {ROOT: device})


def test_eos_option82_dai_and_guard():
    native = """ip dhcp snooping
ip dhcp snooping information option
ip dhcp snooping vlan 20-21
ip arp inspection vlan 20-21
interface Ethernet3
 switchport
 switchport mode access
 switchport access vlan 20
 ip arp inspection limit rate 600 burst interval 5
 ip verify source
!
"""
    candidate = parse("eos", native)
    assert parse("eos", translate("eos", candidate)) == candidate


def test_dependency_gaps_fail_closed():
    for platform, native in (
        ("ios", "ip arp inspection vlan 120\n"),
        ("iosxe", "ip dhcp snooping vlan 10\n"),
        ("eos", "ip dhcp snooping\nip dhcp snooping vlan 10\n"),
        (
            "iosxe",
            "ip dhcp snooping\nip dhcp snooping vlan 10\ninterface Gi1/0/2\n ip verify source\n!\n",
        ),
    ):
        with pytest.raises(ConfigError):
            parse(platform, native)


def test_l3_interface_cannot_enable_source_guard():
    native = """ip dhcp snooping
ip dhcp snooping vlan 10
interface Vlan10
 ip address 192.0.2.1/24
 ip verify source
!
"""
    with pytest.raises(ConfigError):
        parse("iosxe", native)


def test_invalid_ranges_rates_duplicates_and_cross_profile():
    for value in ("0", "4095", "12-10", "10,10", "10-12,11", "10,,11"):
        with pytest.raises(ConfigError):
            parse("ios", f"ip dhcp snooping\nip dhcp snooping vlan {value}\n")
    for native in (
        "ip dhcp snooping\nip dhcp snooping vlan 10\ninterface Gi1/0/1\n ip dhcp snooping limit rate 0\n!\n",
        "ip dhcp snooping\nip dhcp snooping vlan 10\nip dhcp snooping vlan 10\n",
    ):
        with pytest.raises(ConfigError):
            parse("iosxe", native)
    candidate = parse("ios", "ip dhcp snooping\nip dhcp snooping vlan 10\n")
    with pytest.raises(ConfigError):
        translate("eos", candidate)


def test_renderer_rejects_explicit_unknown_l2_leaf():
    candidate = parse("ios", "ip dhcp snooping\nip dhcp snooping vlan 10\n")
    candidate[ROOT]["l2-protection"]["unknown"] = True
    with pytest.raises(ConfigError):
        translate("ios", candidate)


def test_unrelated_interface_config_does_not_create_empty_protection_data():
    candidate = parse("iosxe_sdwan", "interface GigabitEthernet1/0/1\n description edge\n!\n")
    assert "l2-protection" not in candidate[ROOT]


def test_existing_complete_security_examples_parse():
    root = Path(__file__).parents[2] / "fixtures" / "research"
    supported = {
        "ios": {"ios-dhcp-snooping", "ios-dai"},
        "nxos": {"nxos-dhcp-snooping-alternate"},
        "eos": {"eos-dhcp-snooping-option82"},
    }
    for platform, ids in supported.items():
        cases = json.loads((root / f"{platform}.json").read_text())
        for case in cases:
            if case["id"] in ids:
                assert "l2-protection" in parse(platform, case["native"])[ROOT]


def test_existing_incomplete_security_examples_are_rejected():
    root = Path(__file__).parents[2] / "fixtures" / "research"
    incomplete = {
        "iosxe": {
            "iosxe-arp-inspection-source-guard",
            "iosxe-dhcp-snooping",
            "iosxe-dhcp-snooping-alternate",
        },
        "nxos": {"nxos-dai-ipsg", "nxos-dhcp-snooping"},
        "eos": {"eos-ip-source-guard"},
    }
    for platform, ids in incomplete.items():
        cases = json.loads((root / f"{platform}.json").read_text())
        for case in cases:
            if case["id"] in ids:
                with pytest.raises(ConfigError):
                    parse(platform, case["native"])


BASE = "ip dhcp snooping\nip dhcp snooping vlan 10\n"
PORT = "interface GigabitEthernet1/0/1\n switchport\n"
ACCESS = PORT + " switchport mode access\n switchport access vlan 10\n"


@pytest.mark.parametrize(
    "mode", ["", " no switchport\n", " switchport\n channel-group 1 mode active\n"]
)
@pytest.mark.parametrize(
    "setting",
    [
        "ip dhcp snooping trust",
        "ip dhcp snooping limit rate 1",
        "ip arp inspection trust",
        "ip arp inspection limit rate 20",
    ],
)
def test_require_explicit_standalone_switchport(mode, setting):
    with pytest.raises(ConfigError):
        parse(
            "ios",
            BASE + "ip arp inspection vlan 10\ninterface Gi0/1\n" + mode + " " + setting + "\n",
        )


@pytest.mark.parametrize(
    "native",
    [
        PORT + " ip arp inspection trust\n",
        PORT + " ip arp inspection limit rate 20\n",
        PORT + " ip verify source\n",
        ACCESS.replace("vlan 10", "vlan 11") + " ip verify source\n",
        ACCESS + " ip dhcp snooping trust\n ip verify source\n",
        ACCESS.replace("GigabitEthernet1/0/1", "Loopback1") + " ip verify source\n",
        PORT + " ip dhcp snooping limit rate " + "1" * 5000 + "\n",
        PORT + " ip dhcp snooping limit rate 2049\n",
        "ip arp inspection vlan 10\n"
        + ACCESS
        + " ip arp inspection limit rate 100 burst interval 16\n",
    ],
)
def test_reject_missing_scope_and_invalid_limits(native):
    with pytest.raises(ConfigError):
        parse("iosxe", BASE + native)


def test_reject_profile_drift_and_unreviewed_scope_change():
    for profile in ("iosxr", "iosxe_sdwan"):
        with pytest.raises(ConfigError):
            parse(profile, BASE)
    original = parse("ios", BASE + ACCESS + " ip verify source\n")
    for profile in ("sonic", "vyos", "iosxe"):
        with pytest.raises(ConfigError):
            translate(profile, original)
    with pytest.raises(ConfigError):
        merge(parse("ios", BASE.replace("10", "10-20")), original)
    original[ROOT]["l2-protection"]["interface"][0]["config"] = {}
    with pytest.raises(ConfigError):
        translate("ios", original)


@pytest.mark.parametrize(
    "profile,command",
    [
        ("eos", "ip dhcp snooping trust"),
        ("nxos", "ip dhcp snooping limit rate 10"),
        ("nxos", "ip arp inspection limit rate 10"),
    ],
)
def test_unqualified_platform_variants_rejected(profile, command):
    native = ("feature dhcp\n" if profile == "nxos" else "") + BASE.replace(
        "ip dhcp snooping vlan", "ip dhcp snooping information option\nip dhcp snooping vlan"
    )
    with pytest.raises(ConfigError):
        parse(
            profile,
            native
            + "ip arp inspection vlan 10\ninterface Ethernet1\n switchport\n "
            + command
            + "\n",
        )


@pytest.mark.parametrize("profile", ["ios", "iosxe", "nxos", "eos"])
def test_mixed_port_examples_and_activation_order(profile):
    research = Path(__file__).parents[2] / "fixtures" / "research"
    cases = json.loads((research / f"{profile}.json").read_text())
    examples = [
        r
        for r in cases
        if r["id"].startswith(profile + "-l2-")
        and r["id"].endswith(("dai-boundary", "vlan-scope", "guard-client"))
    ]
    assert len(examples) == 3
    for case in examples:
        model = parse(profile, case["native"])
        native = translate(profile, model)
        if profile == "nxos":
            assert native.index("feature dhcp") < native.index("ip dhcp snooping")
        for interface in model[ROOT]["interfaces"]["interface"]:
            assert native.splitlines().count("interface " + interface["name"]) == 1
        if " ip verify source" in native:
            assert native.index(" switchport access vlan") < native.index(" ip verify source")
        assert parse(profile, native) == model
