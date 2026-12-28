"""Focused literals for Ethernet-only DHCP snooping, DAI, and IP source guard."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import check_device
from opennv_rosetta.model import ROOT
from opennv_rosetta.parsers import parse
from opennv_rosetta.render import translate


@pytest.mark.parametrize(
    "profile,native",
    [
        (
            "ios",
            """ip dhcp snooping
ip dhcp snooping vlan 120
ip arp inspection vlan 120
interface GigabitEthernet0/24
 switchport
 switchport mode trunk
 ip dhcp snooping trust
 ip arp inspection trust
!
interface GigabitEthernet0/3
 switchport
 switchport mode access
 switchport access vlan 120
 ip verify source
!
""",
        ),
        (
            "iosxe",
            """ip dhcp snooping
ip dhcp snooping vlan 120
ip arp inspection vlan 120
interface GigabitEthernet1/0/24
 switchport
 switchport mode trunk
 ip dhcp snooping trust
 ip arp inspection trust
!
interface GigabitEthernet1/0/3
 switchport
 switchport mode access
 switchport access vlan 120
 ip verify source
!
""",
        ),
        (
            "nxos",
            """feature dhcp
ip dhcp snooping
ip dhcp snooping vlan 120
ip arp inspection vlan 120
interface Ethernet1/24
 switchport
 switchport mode trunk
 ip dhcp snooping trust
 ip arp inspection trust
!
interface Ethernet1/3
 switchport
 switchport mode access
 switchport access vlan 120
 ip verify source dhcp-snooping-vlan
!
""",
        ),
    ],
)
def test_switch_security_variants_roundtrip(profile, native):
    candidate = parse(profile, native)
    protection = candidate[ROOT]["l2-protection"]
    assert protection["dhcp-vlan"] == [120]
    assert protection["dai-vlan"] == [120]
    assert any(row["config"].get("dhcp-trust") for row in protection["interface"])
    assert any(row["config"].get("dai-trust") for row in protection["interface"])
    assert any(row["config"].get("ip-source-guard") for row in protection["interface"])
    assert parse(profile, translate(profile, candidate)) == candidate


@pytest.mark.parametrize("profile", ["ios", "iosxe", "nxos"])
@pytest.mark.parametrize("trusted", [True, False])
def test_snooping_bindings_and_trust_need_separate_evidence(profile, trusted):
    suffix = (
        "dhcp-snooping-trusted-trunk"
        if trusted
        else ("dai-ipsg-access" if profile == "nxos" else "dai-ip-source-guard-access")
    )
    rows = json.loads(
        (
            Path(__file__).resolve().parents[2] / "fixtures/research" / (profile + ".json")
        ).read_text()
    )
    native = next(r["native"] for r in rows if r["id"] == profile + "-" + suffix)
    observed = translate(profile, parse(profile, native))
    check = check_device(profile, native, readback=observed)
    assert check.candidate.round_trip and not check.candidate.unresolved
    assert check.comparison == "equivalent-model"
    issue = "trusted-port-and-server-path" if trusted else "endpoint-binding"
    assert f"l2-protection-{issue}-review-required" in check.candidate.issues
    assert not check.passed_offline_checks
    missing = "\n".join(line for line in native.splitlines() if not line.startswith("vlan ")) + "\n"
    assert "snooping-vlan" in {i.code for i in check_device(profile, missing).candidate.unresolved}


def test_trust_is_an_explicit_port_decision_independent_of_trunk_mode():
    native = """vlan 10
ip dhcp snooping
ip dhcp snooping vlan 10
interface GigabitEthernet1/0/48
 switchport
 switchport mode access
 switchport access vlan 10
 ip dhcp snooping trust
!
"""
    check = check_device("iosxe", native, readback=native.replace(" ip dhcp snooping trust\n", ""))
    assert check.comparison == "different"
    assert not check.candidate.issues


@pytest.mark.parametrize(
    "allowed,dhcp,dai,review",
    [
        ("120", True, True, set()),
        ("119-122", True, False, set()),
        ("121", True, True, {"trusted-port-and-server-path", "endpoint-binding"}),
        ("120", False, True, {"endpoint-binding"}),
        ("none", False, True, {"trusted-port-and-server-path", "endpoint-binding"}),
        ("all", True, True, set()),
    ],
)
def test_explicit_trust_scope_requires_matching_client_vlan(allowed, dhcp, dai, review):
    native = f"""vlan 120
ip dhcp snooping
ip dhcp snooping vlan 120
ip arp inspection vlan 120
interface GigabitEthernet1/0/48
 switchport
 switchport mode trunk
 switchport trunk allowed vlan {allowed}
"""
    if dhcp:
        native += " ip dhcp snooping trust\n"
    if dai:
        native += " ip arp inspection trust\n"
    native += """interface GigabitEthernet1/0/1
 switchport
 switchport mode access
 switchport access vlan 120
 ip verify source
"""
    check = check_device("iosxe", native)
    assert check.candidate.round_trip
    assert set(check.candidate.issues) == {
        f"l2-protection-{code}-review-required" for code in review
    }
