"""Closed-world comparison of two Ethernet partner fragments and their separate contract."""

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta import parse, translate
from opennv_rosetta.cli import main
from opennv_rosetta.extranet import check_extranet

REPO = Path(__file__).parents[2]
BASE = REPO / "fixtures/devices/extranet"
AGREEMENT = (BASE / "agreement.json").read_text()
LEFT = (BASE / "ios.cfg").read_text()
RIGHT = (BASE / "iosxe.cfg").read_text()


def test_real_input_and_both_round_trips_obey_independent_agreement():
    captured = (REPO / "lab/c8000v/rip.cfg").read_text()
    assert (
        "".join(line for line in RIGHT.splitlines(True) if "RIP-LOCAL-BLOCK" not in line)
        == captured
    )
    assert check_extranet(AGREEMENT, LEFT, captured).issues == (
        "right-passive-port-filter-missing",
    )
    assert check_extranet(AGREEMENT, LEFT, RIGHT).passed_agreement_checks
    for platform in ("ios", "iosxe"):
        data = json.loads(AGREEMENT)
        data["left"]["platform"] = data["right"]["platform"] = platform
        rendered = [translate(platform, parse(platform, text)) for text in (LEFT, RIGHT)]
        assert check_extranet(json.dumps(data), *rendered).passed_agreement_checks


def test_31_link_multiple_connected_exports_and_shared_major_network():
    data = json.loads(AGREEMENT)
    data["left"].update(address="192.0.2.0/31", export=["10.20.1.0/24", "10.20.2.0/24"])
    data["right"]["address"] = "192.0.2.1/31"
    left = LEFT.replace("192.0.2.1 255.255.255.252", "192.0.2.0 255.255.255.254")
    left = left.replace("198.51.100.", "10.20.1.").replace("network 10.20.1.0", "network 10.0.0.0")
    left = (
        """interface GigabitEthernet0/2
 ip address 10.20.2.1 255.255.255.0
 no shutdown
!
ip prefix-list SEND-LOCAL seq 10 permit 10.20.2.0/24
"""
        + left
    )
    assert (
        "left-passive-port-filter-missing" in check_extranet(json.dumps(data), left, RIGHT).issues
    )
    left += " distribute-list prefix RIP-LOCAL-BLOCK in GigabitEthernet0/2\n"
    right = RIGHT.replace("192.0.2.2 255.255.255.252", "192.0.2.1 255.255.255.254")
    right = right.replace("198.51.100.0/24", "10.20.1.0/24")
    added = "ip prefix-list PARTNER-IN seq 20 permit 10.20.2.0/24\n"
    assert check_extranet(json.dumps(data), left, added + right).passed_agreement_checks
    report = check_extranet(json.dumps(data), left, right)
    assert report.issues == ("right-import-policy-mismatch",)


@pytest.mark.parametrize(
    "before,after",
    [
        ("192.0.2.1 ", "192.0.2.2 "),
        ("255.255.255.252", "255.255.255.248"),
        ("no shutdown", "shutdown"),
        ("no shutdown", ""),
        ("198.51.100.1 ", "198.51.100.0 "),
        ("198.51.100.1 ", "198.51.100.255 "),
        ("198.51.100.1 ", "198.51.101.1 "),
        ("interface GigabitEthernet0/0", "interface Loopback1"),
        ("no passive-interface GigabitEthernet0/1", "no passive-interface GigabitEthernet0/0"),
        ("no auto-summary", "auto-summary"),
        ("no auto-summary", "default-information originate"),
        ("ip rip send version 2", "ip rip send version 1"),
        ("ip rip receive version 2", "ip rip receive version 1 2"),
        ("network 192.0.2.0", "network 192.0.3.0"),
        ("network 198.51.100.0", "network 198.51.100.0\n network 203.0.113.0"),
        ("passive-interface default", ""),
        (
            "passive-interface default",
            "passive-interface default\n no passive-interface GigabitEthernet0/0",
        ),
        ("distribute-list prefix SEND-LOCAL", "distribute-list prefix UNKNOWN"),
        ("distribute-list prefix SEND-LOCAL", "distribute-list prefix ACCEPT-REMOTE"),
        ("permit 203.0.113.0/24", "deny 203.0.113.0/24"),
        ("permit 203.0.113.0/24", "permit 203.0.113.0/24 le 32"),
        ("permit 198.51.100.0/24", "permit 0.0.0.0/0 le 32"),
        (
            "permit 198.51.100.0/24",
            "permit 198.51.100.0/24\nip prefix-list SEND-LOCAL seq 10 permit 192.0.2.0/24",
        ),
        ("router rip", "router rip\n offset-list 0 out 16"),
        ("router rip", "router rip\n unrecognized command"),
        ("router rip", "router rip\n timers basic 30 180 180 240"),
    ],
)
def test_no_one_sided_drift_passes(before, after):
    assert before in LEFT
    result = check_extranet(AGREEMENT, LEFT.replace(before, after), RIGHT)
    assert not result.passed_agreement_checks
    assert result.issues and all(issue.startswith("left-") for issue in result.issues)


def test_reciprocal_but_unagreed_prefix_changes_fail_in_both_directions():
    a, b = (s.replace("198.51.100.", "198.51.101.") for s in (LEFT, RIGHT))
    assert set(check_extranet(AGREEMENT, a, b).issues) == {
        "left-connected-export-mismatch",
        "left-export-policy-mismatch",
        "left-rip-network-selection-mismatch",
        "right-import-policy-mismatch",
    }


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "null",
        "[]",
        "{}",
        AGREEMENT.replace('"left":', '"left": {}, "left":'),
        AGREEMENT.replace("192.0.2.2/30", "192.0.2.1/30"),
        AGREEMENT.replace("192.0.2.2/30", "192.0.2.3/30"),
        AGREEMENT.replace("192.0.2.2/30", "192.0.2.2/29"),
        AGREEMENT.replace("192.0.2.2/30", "192.0.2.6/30"),
        AGREEMENT.replace("198.51.100.0/24", "198.51.100.1/24"),
        AGREEMENT.replace("198.51.100.0/24", "203.0.113.0/25"),
        AGREEMENT.replace("198.51.100.0/24", "224.0.0.0/24"),
        AGREEMENT.replace("198.51.100.0/24", "192.0.2.0/24"),
        AGREEMENT.replace("198.51.100.0/24", "0.0.0.0/0"),
        AGREEMENT.replace("198.51.100.0/24", "2001:db8::/32"),
        AGREEMENT.replace("iosxe", "iosxe_sdwan"),
        AGREEMENT.replace("GigabitEthernet1", "Tunnel1"),
        AGREEMENT.replace('"iosxe"', "null"),
        AGREEMENT.replace('"203.0.113.0/24"', "[]"),
    ],
)
def test_unsafe_or_malformed_agreement(bad):
    assert check_extranet(bad, LEFT, RIGHT).issues == ("invalid-agreement",)


@pytest.mark.parametrize("mode", ["pass", "mismatch", "invalid", "missing"])
def test_cli_reports_only_issue_codes(tmp_path, monkeypatch, capsys, mode):
    path = tmp_path / "SENSITIVE_PATH"
    if mode == "pass":
        path.write_text(LEFT)
    elif mode == "mismatch":
        path.write_text(LEFT.replace("198.51.100.0/24", "198.51.101.0/24"))
    elif mode == "invalid":
        path.write_text("unknown SENSITIVE_CONFIGURATION")
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "rosetta",
            "check-extranet",
            str(BASE / "agreement.json"),
            str(path),
            str(BASE / "iosxe.cfg"),
        ],
    )
    if mode == "pass":
        main()
    else:
        with pytest.raises(SystemExit) as exc:
            main()
        assert exc.value.code == (2 if mode == "missing" else 1)
    out, err = capsys.readouterr()
    for sensitive in ("SENSITIVE", "198.51.", "GigabitEthernet", "SEND-LOCAL", "ROSETTA-PARTNER"):
        assert sensitive not in out + err
    if mode != "missing":
        report = json.loads(out)
        assert report["passed_agreement_checks"] == (mode == "pass")


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize("selector", ["10.0.0.0", "172.16.0.0", "192.0.2.0"])
def test_classic_rip_selects_whole_major_networks(profile, selector):
    source = "router rip\n version 2\n network " + selector + "\n"
    assert " network " + selector + "\n" in translate(profile, parse(profile, source))


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "selector", ["10.1.0.0", "172.16.1.0", "192.0.2.1", "127.0.0.0", "224.0.0.0", "255.255.255.255"]
)
def test_classic_rip_does_not_silently_widen_a_selector(profile, selector):
    from opennv_rosetta import ROOT, ConfigError

    source = "router rip\n version 2\n network 192.0.2.0\n"
    with pytest.raises(ConfigError):
        parse(profile, source.replace("192.0.2.0", selector))
    model = parse(profile, source)
    model[ROOT]["rip"]["rip-process"][0]["rip-network"][0]["address"] = selector
    with pytest.raises(ConfigError):
        translate(profile, model)


TAGGED = BASE / "tagged"
TAGGED_AGREEMENT = (TAGGED / "agreement.json").read_text()
TAGGED_LEFT = (TAGGED / "ios.cfg").read_text()
TAGGED_RIGHT = (TAGGED / "iosxe.cfg").read_text()


@pytest.mark.parametrize("vlan", [1, 217, 4094])
@pytest.mark.parametrize(
    "left_profile,right_profile",
    [("ios", "iosxe"), ("iosxe", "ios"), ("ios", "ios"), ("iosxe", "iosxe")],
)
def test_tagged_partners_use_distinct_local_units_and_one_explicit_wire_tag(
    vlan, left_profile, right_profile
):
    data = json.loads(TAGGED_AGREEMENT)
    data["left"].update(platform=left_profile, vlan=vlan)
    data["right"].update(platform=right_profile, vlan=vlan)
    candidates = []
    for platform, native in ((left_profile, TAGGED_LEFT), (right_profile, TAGGED_RIGHT)):
        candidate = native.replace("dot1Q 217", f"dot1Q {vlan}")
        candidates.append(translate(platform, parse(platform, candidate)))
    assert check_extranet(json.dumps(data), *candidates).passed_agreement_checks


@pytest.mark.parametrize("bad", [None, True, False, 0, -1, 4095, "217", 217.0, {}, []])
def test_tagged_agreement_requires_canonical_vlan_number(bad):
    data = json.loads(TAGGED_AGREEMENT)
    for side in data.values():
        side["vlan"] = bad
    assert check_extranet(json.dumps(data), TAGGED_LEFT, TAGGED_RIGHT).issues == (
        "invalid-agreement",
    )


@pytest.mark.parametrize(
    "name",
    [
        "GigabitEthernet1",
        "GigabitEthernet1.",
        "GigabitEthernet1.0",
        "GigabitEthernet1.0909",
        "GigabitEthernet1.65536",
        "GigabitEthernet1.9.9",
        "Loopback1.909",
        1,
        None,
    ],
)
def test_tagged_agreement_requires_ethernet_subinterface(name):
    data = json.loads(TAGGED_AGREEMENT)
    data["right"]["interface"] = name
    assert check_extranet(json.dumps(data), TAGGED_LEFT, TAGGED_RIGHT).issues == (
        "invalid-agreement",
    )


def test_tagged_contract_rejects_translation_and_implicit_tags():
    data = json.loads(TAGGED_AGREEMENT)
    data["right"]["vlan"] = 218
    assert check_extranet(
        json.dumps(data), TAGGED_LEFT, TAGGED_RIGHT.replace("dot1Q 217", "dot1Q 218")
    ).issues == ("invalid-agreement",)
    del data["right"]["vlan"]
    assert check_extranet(json.dumps(data), TAGGED_LEFT, TAGGED_RIGHT).issues == (
        "invalid-agreement",
    )
    data["right"] = json.loads(AGREEMENT)["right"]
    assert check_extranet(json.dumps(data), TAGGED_LEFT, RIGHT).issues == ("invalid-agreement",)
    assert not check_extranet(AGREEMENT, TAGGED_LEFT, TAGGED_RIGHT).passed_agreement_checks


@pytest.mark.parametrize(
    "before,after",
    [
        (" encapsulation dot1Q 217\n", ""),
        ("dot1Q 217", "dot1Q 909"),
        ("dot1Q 217", "dot1Q 217 native"),
        ("dot1Q 217", "dot1Q 217 second-dot1q 218"),
        ("interface GigabitEthernet1\n no shutdown\n!\n", ""),
        ("interface GigabitEthernet1\n no shutdown", "interface GigabitEthernet1\n shutdown"),
        (
            "interface GigabitEthernet1\n no shutdown",
            "interface GigabitEthernet1\n ip address 192.0.2.1 255.255.255.252\n no shutdown",
        ),
        ("GigabitEthernet1.909", "GigabitEthernet1.217"),
        ("no passive-interface GigabitEthernet1.909", "no passive-interface GigabitEthernet1"),
        ("PARTNER-OUT out GigabitEthernet1.909", "PARTNER-OUT out GigabitEthernet1"),
        ("permit 203.0.113.0/24", "permit 0.0.0.0/0 le 32"),
        ("interface GigabitEthernet2\n", "interface GigabitEthernet2\n encapsulation dot1Q 217\n"),
    ],
)
def test_tagged_exchange_fails_closed_on_parent_encapsulation_or_policy_drift(before, after):
    assert before in TAGGED_RIGHT
    result = check_extranet(TAGGED_AGREEMENT, TAGGED_LEFT, TAGGED_RIGHT.replace(before, after))
    assert not result.passed_agreement_checks
    assert result.issues and all(code.startswith("right-") for code in result.issues)
    assert "GigabitEthernet" not in str(result)


VYOS_TAGGED = REPO / "docs/examples/extranet-vyos-tagged"
VYOS_TAGGED_AGREEMENT = (VYOS_TAGGED / "agreement.json").read_text()
VYOS_TAGGED_XE = (VYOS_TAGGED / "iosxe.cfg").read_text()
VYOS_TAGGED_VYOS = (VYOS_TAGGED / "vyos.set").read_text()


def test_tagged_vyos_and_autonomous_xe_partner_agreement_round_trips():
    result = check_extranet(VYOS_TAGGED_AGREEMENT, VYOS_TAGGED_XE, VYOS_TAGGED_VYOS)
    assert result.passed_agreement_checks
    for profile, source in (("iosxe", VYOS_TAGGED_XE), ("vyos", VYOS_TAGGED_VYOS)):
        rendered = translate(profile, parse(profile, source))
        assert check_extranet(
            VYOS_TAGGED_AGREEMENT,
            rendered if profile == "iosxe" else VYOS_TAGGED_XE,
            rendered if profile == "vyos" else VYOS_TAGGED_VYOS,
        ).passed_agreement_checks


@pytest.mark.parametrize("vlan", [1, 4094])
def test_tagged_vyos_accepts_vlan_id_boundaries(vlan):
    data = json.loads(VYOS_TAGGED_AGREEMENT)
    data["left"]["vlan"] = data["right"]["vlan"] = vlan
    data["right"]["interface"] = f"eth0.{vlan}"
    xe = VYOS_TAGGED_XE.replace("dot1Q 217", f"dot1Q {vlan}")
    vyos = VYOS_TAGGED_VYOS.replace("vif 217", f"vif {vlan}").replace("eth0.217", f"eth0.{vlan}")
    assert check_extranet(json.dumps(data), xe, vyos).passed_agreement_checks


@pytest.mark.parametrize(
    "interface,vlan",
    [("eth0.0217", 217), ("eth0.0", 0), ("eth0.4095", 4095), ("eth0.218", 217)],
)
def test_tagged_vyos_agreement_requires_canonical_parent_and_vid(interface, vlan):
    data = json.loads(VYOS_TAGGED_AGREEMENT)
    data["right"]["interface"] = interface
    data["right"]["vlan"] = vlan
    assert check_extranet(json.dumps(data), VYOS_TAGGED_XE, VYOS_TAGGED_VYOS).issues == (
        "invalid-agreement",
    )
    data["right"]["interface"] = "eth1.217"
    assert not check_extranet(
        json.dumps(data), VYOS_TAGGED_XE, VYOS_TAGGED_VYOS
    ).passed_agreement_checks


def test_tagged_vyos_requires_present_enabled_parent_and_address_only_on_vif():
    disabled = VYOS_TAGGED_VYOS + "set interfaces ethernet eth0 disable\n"
    result = check_extranet(VYOS_TAGGED_AGREEMENT, VYOS_TAGGED_XE, disabled)
    assert "right-handoff-parent-not-enabled" in result.issues
    parent_address = VYOS_TAGGED_VYOS + "set interfaces ethernet eth0 address '198.51.100.9/24'\n"
    result = check_extranet(VYOS_TAGGED_AGREEMENT, VYOS_TAGGED_XE, parent_address)
    assert "right-outside-exchange-profile" in result.issues
    extra_vif_address = (
        VYOS_TAGGED_VYOS + "set interfaces ethernet eth0 vif 217 address '192.0.2.6/30'\n"
    )
    result = check_extranet(VYOS_TAGGED_AGREEMENT, VYOS_TAGGED_XE, extra_vif_address)
    assert "right-outside-exchange-profile" in result.issues


def test_vyos_tagged_alias_collision_is_rejected():
    from opennv_rosetta import extranet

    partner = extranet._partner(json.loads(VYOS_TAGGED_AGREEMENT)["right"])
    device = {
        "interfaces": {
            "interface": [
                {"name": "eth0", "config": {"name": "eth0", "alias": "eth2"}},
                {
                    "name": "eth0.217",
                    "config": {
                        "name": "eth0.217",
                        "dot1q": {"outer-id": 217},
                        "address": ["192.0.2.2/30"],
                    },
                },
                {
                    "name": "eth2",
                    "config": {"name": "eth2", "address": ["198.51.100.1/24"]},
                },
            ]
        }
    }
    from opennv_rosetta import ConfigError

    with pytest.raises(ConfigError):
        extranet._interface_addresses(device, partner, set())
