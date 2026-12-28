"""A single active-link fragment cannot establish two-switch consistency."""

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate
from opennv_rosetta.cli import main
from opennv_rosetta.peer_check import check_pair

BASE = Path(__file__).parents[2]


def pair(p):
    return [
        r["native"]
        for r in json.loads((BASE / "fixtures/hardware" / (p + ".json")).read_text())
        if r["id"].startswith(p + "-ethernet-pair-")
    ]


@pytest.mark.parametrize("profile,other", [("eos", "nxos"), ("nxos", "eos")])
def test_peer_halves_roundtrip_and_keep_device_review_open(profile, other):
    left, right = pair(profile)
    for s in [left, right]:
        model = parse(profile, s)
        assert parse(profile, translate(profile, model)) == model
        mc = model[ROOT]["multi-chassis"]
        assert mc["profile"] == profile
        assert mc["mc-member"][0]["id"] == 120
        assert mc["peer-link"].lower() == "port-channel100"
        assert check_device(profile, s).candidate.issues == ("multichassis-peer-review-required",)
        with pytest.raises(ConfigError):
            translate(other, model)
    assert check_pair(profile, left, right).passed_pair_checks
    assert check_pair(profile, right, left).passed_pair_checks
    assert "control-endpoint-mismatch" in check_pair(profile, left, left).issues
    with pytest.raises(ConfigError):
        merge(parse(profile, left), parse(profile, right))


@pytest.mark.parametrize("profile", ["nxos", "eos"])
@pytest.mark.parametrize(
    "old,new,code",
    [
        ("allowed vlan 120,130", "allowed vlan 120", "peer-trunk-mismatch"),
        (
            "channel-group 100 mode active",
            "channel-group 100 mode passive",
            "insufficient-active-lacp-members",
        ),
        (
            "channel-group 120 mode active",
            "channel-group 121 mode active",
            "insufficient-active-lacp-members",
        ),
        ("allowed vlan 120,130", "allowed vlan 120,140", "downstream-policy-mismatch"),
        (
            "channel-group 120 mode active",
            "shutdown\n channel-group 120 mode active",
            "insufficient-active-lacp-members",
        ),
        ("switchport mode trunk", "switchport mode trunk\n shutdown", "disabled-bundle"),
        ("interface Ethernet", "interface Loopback", "ambiguous-bundle-member"),
        ("switchport mode trunk", "unsupported command", "invalid-or-incomplete-peer"),
    ],
)
def test_drift_on_one_side_fails_closed(profile, old, new, code):
    a, b = pair(profile)
    report = check_pair(profile, a, b.replace(old, new))
    assert not report.passed_pair_checks
    assert code in report.issues
    assert "192.0.2" not in str(report)


@pytest.mark.parametrize(
    "profile,old,new,code",
    [
        ("eos", "domain-id LAB-PAIR", "domain-id OTHER", "domain-mismatch"),
        ("nxos", "vpc domain 10", "vpc domain 11", "domain-mismatch"),
        ("eos", "peer-address 192.0.2.1", "peer-address 192.0.2.9", "control-endpoint-mismatch"),
        ("nxos", "source 192.0.2.22", "source 192.0.2.44", "control-endpoint-mismatch"),
        (
            "eos",
            "allowed vlan 120,130\n",
            "allowed vlan 120,130,4094\n",
            "control-vlan-on-downstream-link",
        ),
        ("eos", "allowed vlan 120,130,4094", "allowed vlan 120,130", "missing-control-vlan"),
        ("nxos", "feature vpc\n", "", "unresolved-local-reference"),
        ("nxos", "feature lacp\n", "", "missing-lacp-feature"),
    ],
)
def test_domain_specific_dependencies(profile, old, new, code):
    a, b = pair(profile)
    assert code in check_pair(profile, a, b.replace(old, new)).issues


@pytest.mark.parametrize(
    "profile,native",
    [
        ("nxos", "vpc domain 0"),
        ("nxos", "vpc domain 1001"),
        ("nxos", "vpc domain 10\n role priority 65536"),
        (
            "nxos",
            "vpc domain 10\n peer-keepalive destination 192.0.2.1 source 192.0.2.1 vrf management",
        ),
        ("nxos", "interface port-channel10\n vpc 4097"),
        ("nxos", "interface port-channel10\n vpc peer-link\n vpc 10"),
        (
            "nxos",
            "interface port-channel10\n vpc peer-link\ninterface port-channel11\n vpc peer-link",
        ),
        ("eos", "interface Port-Channel10\n mlag 2001"),
        ("eos", "interface Port-Channel10\n mlag 10\ninterface Port-Channel11\n mlag 10"),
        ("eos", "mlag configuration\n peer-address 192.0.2.2"),
        ("eos", "mlag configuration\n domain-id A\n local-interface Vlan4095"),
        ("eos", "mlag configuration\n domain-id A\n peer-address 224.0.0.1"),
        (
            "eos",
            "mlag configuration\n domain-id A\n peer-link Port-Channel10\ninterface port-channel10\n mlag 17",
        ),
        ("eos", "interface Ethernet1\n mlag 10"),
        ("nxos", "interface Ethernet1/1\n vpc 10"),
    ],
)
def test_bad_scopes_or_bindings(profile, native):
    with pytest.raises(ConfigError):
        parse(profile, native + "\n")


def test_ethernet_pair_cli_never_displays_input(tmp_path, monkeypatch, capsys):
    a, b = pair("eos")
    left, right = tmp_path / "left", tmp_path / "right"
    left.write_text(a)
    right.write_text(b)
    monkeypatch.setattr(sys, "argv", ["rosetta", "check-pair", "eos", str(left), str(right)])
    main()
    assert json.loads(capsys.readouterr().out)["passed_pair_checks"]
    right.write_text(b.replace("LAB-PAIR", "PRIVATE-CANARY"))
    with pytest.raises(SystemExit) as ex:
        main()
    assert ex.value.code == 1
    captured = capsys.readouterr()
    assert "PRIVATE-CANARY" not in captured.out + captured.err
    assert json.loads(captured.out)["issues"] == ["domain-mismatch"]
