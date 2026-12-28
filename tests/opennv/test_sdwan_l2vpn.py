"""Managed Ethernet transport, independently from local switching controls."""

import pytest

from opennv_rosetta import (
    ROOT,
    ConfigError,
    check_device,
    merge,
    parse,
    parse_cli_addon,
    render_cli_addon,
    translate,
    validate,
)

PROFILE = "iosxe_sdwan"
PTP = "l2vpn sdwan instance 222 point-to-point\n l2protocol peer stp cdp\n!\n"
MP = "l2vpn sdwan instance 221 multipoint\n l2protocol forward vtp dtp\n!\n"


def test_mixed_services_require_manager_review_and_round_trip():
    native = PTP + MP
    tree = parse(PROFILE, native)
    assert set(tree[ROOT]) == {"sdwan-l2vpn"}
    multi, single = tree[ROOT]["sdwan-l2vpn"]["sdwan-l2vpn-instance"]
    assert multi == {
        "id": 221,
        "mode": "multipoint",
        "control": {"action": "forward", "protocol": ["dtp", "vtp"]},
    }
    assert single["control"] == {"action": "peer", "protocol": ["cdp", "stp"]}
    rendered = translate(PROFILE, tree)
    assert parse(PROFILE, rendered) == tree
    report = check_device(PROFILE, native, readback=rendered)
    assert report.comparison == "equivalent-model"
    assert not report.passed_offline_checks
    assert "sdwan-l2vpn-manager-bridge-and-peer-review-required" in report.candidate.issues
    for readback in (PTP, MP + PTP.replace("stp cdp", "stp"), native.replace("222", "223")):
        assert check_device(PROFILE, native, readback=readback).comparison == "different"
    with pytest.raises(ConfigError):
        merge(tree, parse(PROFILE, PTP))
    with pytest.raises(ConfigError):
        translate("iosxe", tree)
    with pytest.raises(ConfigError):
        parse("iosxe", native)


@pytest.mark.parametrize("number", [1, 511, 513, 65527])
def test_unspecified_control_action_stays_unspecified(number):
    native = f"l2vpn sdwan instance {number} multipoint\n"
    tree = parse(PROFILE, native)
    assert tree[ROOT]["sdwan-l2vpn"]["sdwan-l2vpn-instance"] == [
        {"id": number, "mode": "multipoint"}
    ]
    assert translate(PROFILE, tree) == native + "!\n"


@pytest.mark.parametrize(
    "protocol",
    "R4 R5 R6 R8 R9 RA RB RC RD RF cdp dot1x dtp elmi esmc lacp lldp ptppd stp udld vtp".split(),
)
def test_documented_controls_on_both_modes(protocol):
    for native in (PTP.replace("stp cdp", protocol), MP.replace("vtp dtp", protocol)):
        assert translate(PROFILE, parse(PROFILE, native)) == native


@pytest.mark.parametrize(
    "native",
    [MP.replace("221", s) for s in ("0", "512", "65528", "0221", "-1")]
    + [
        MP + MP,
        PTP + MP.replace("221", "222"),
        PTP.replace("peer", "forward"),
        MP.replace("forward", "peer"),
        MP.replace("vtp dtp", "vtp vtp"),
        MP.replace("vtp dtp", "reserved"),
        MP.replace("vtp dtp", ""),
        MP.replace("vtp dtp", "vtp\n l2protocol forward dtp"),
        MP.replace("vtp dtp", "vtp\n  l2protocol forward dtp"),
        MP.replace(" l2protocol", " no l2protocol"),
        "l2protocol peer stp\n",
        "interface GigabitEthernet1\n l2protocol forward cdp\n",
    ],
)
def test_reject_unqualified_or_ambiguous_commands(native):
    with pytest.raises(ConfigError):
        parse(PROFILE, native)


@pytest.mark.parametrize(
    "changes",
    [
        {"id": 512},
        {"id": True},
        {"mode": "multipoint"},
        {"control": {"action": "forward", "protocol": ["stp"]}},
        {"control": {"action": "peer", "protocol": []}},
        {"control": {"action": "peer", "protocol": ["stp", "stp"]}},
        {"control": {"action": "peer", "protocol": ["other"]}},
    ],
)
def test_external_candidate_cannot_bypass_validation(changes):
    tree = parse(PROFILE, PTP)
    tree[ROOT]["sdwan-l2vpn"]["sdwan-l2vpn-instance"][0].update(changes)
    with pytest.raises(ConfigError):
        validate(tree)


ENDPOINT = """l2vpn sdwan instance 217 point-to-point
!
interface GigabitEthernet5
 service instance 21 ethernet
  encapsulation dot1q 217
 !
!
bridge-domain 312
 member GigabitEthernet5 service-instance 21
 member sdwan-instance 217 remote-site 501 vc-id 119 single-homing
!
"""


@pytest.mark.parametrize("homing", ["single-homing", "dual-homing"])
@pytest.mark.parametrize("multipoint", [True, False])
@pytest.mark.parametrize("port", ["GigabitEthernet5", "GigabitEthernet0/0/1", "Vlan217"])
def test_complete_service_and_balanced_manager_modes(port, multipoint, homing):
    text = ENDPOINT.replace("GigabitEthernet5", port).replace("single-homing", homing)
    if multipoint:
        text = text.replace("point-to-point", "multipoint").replace(" remote-site 501", "")
    tree = parse(PROFILE, text)
    (service,) = tree[ROOT]["sdwan-l2vpn"]["sdwan-bridge"]
    assert ("remote-site" in service) != multipoint
    assert service["instance-id"] == 217 and service["homing"] == homing
    assert translate(PROFILE, tree) == text
    addon = render_cli_addon(tree)
    assert addon == text.replace("!", "exit")
    assert parse_cli_addon(addon) == tree
    with pytest.raises(ConfigError):
        parse_cli_addon(addon.replace(" exit\n", "", 1))
    assert (
        check_device(PROFILE, text, readback=text.replace("119", "120")).comparison == "different"
    )


@pytest.mark.parametrize(
    ("old", "new"),
    [
        (" remote-site 501", ""),
        ("point-to-point", "multipoint"),
        (" remote-site 501", " remote-site 4294967296"),
        ("vc-id 119", "vc-id 4294967296"),
        ("single-homing", "triple-homing"),
        ("sdwan-instance 217", "sdwan-instance 216"),
        ("service-instance 21", "service-instance 22"),
        ("service instance 21 ethernet", "service instance 20 ethernet"),
        ("member GigabitEthernet5", "member GigabitEthernet4"),
        ("GigabitEthernet5", "Vlan218"),
        ("GigabitEthernet5", "Loopback1"),
        ("domain 312", "domain 16001"),
        ("dot1q 217", "dot1q 4095"),
        ("dot1q 217", "dot1q 0"),
        ("  encapsulation dot1q 217\n", ""),
        ("dot1q 217", "dot1q 217\n  encapsulation dot1q 217"),
        (
            " member GigabitEthernet5",
            " member GigabitEthernet6 service-instance 1\n member GigabitEthernet5",
        ),
        (" service instance", " ip address 192.0.2.3 255.255.255.0\n service instance"),
        (" member sdwan-instance 217 remote-site 501 vc-id 119 single-homing\n", ""),
    ],
)
def test_reject_unlinked_or_unsafe_attachments(old, new):
    assert old in ENDPOINT
    with pytest.raises(ConfigError):
        parse(PROFILE, ENDPOINT.replace(old, new))


def test_shared_port_and_independent_tagged_circuits():
    src = ENDPOINT.replace(
        " !\n!\nbridge",
        " !\n service instance 22 ethernet\n  encapsulation dot1q 218\n !\n!\nbridge",
    )
    with pytest.raises(ConfigError):
        parse(PROFILE, src)
    extra = """bridge-domain 313
 member GigabitEthernet5 service-instance 22
 member sdwan-instance 217 remote-site 501 vc-id 120 single-homing
!
"""
    text = src + extra
    tree = parse(PROFILE, text)
    assert translate(PROFILE, tree) == text
    assert parse_cli_addon(render_cli_addon(tree)) == tree
    for collision in (
        ("313", "312"),
        ("120", "119"),
        ("218", "217"),
        ("service-instance 22", "service-instance 21"),
    ):
        with pytest.raises(ConfigError):
            parse(PROFILE, text.replace(*collision))
    del tree[ROOT]["interfaces"]
    with pytest.raises(ConfigError):
        validate(tree)
