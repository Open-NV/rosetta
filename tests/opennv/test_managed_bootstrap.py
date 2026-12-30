"""Managed cEdge configuration, ordered bootstrap and upgrade review."""

import json
import sys
from pathlib import Path

import pytest

from opennv_rosetta import (
    ROOT,
    ConfigError,
    check_device,
    parse,
    parse_cli_addon,
    render_cli_addon,
    translate,
    validate,
)
from opennv_rosetta.cli import main
from opennv_rosetta.render import normalized
from opennv_rosetta.sdwan_session import audit_sdwan_session

EDGE = "iosxe_sdwan"
BASE = Path(__file__).parents[2] / "fixtures"
SAVED = BASE / "devices/sdwan-onboarding"
CASES = {
    c["id"].removeprefix("iosxe-sdwan-"): c["native"]
    for c in json.loads((BASE / "research/iosxe_sdwan.json").read_bytes())
    if c["feature"]
    in {
        "ethernet-bootstrap",
        "transport-tunnel-source",
        "validator-and-control",
        "upgrade-rollback",
    }
}


@pytest.mark.parametrize("case", CASES)
def test_saved_cases_and_explicit_template_exits(case):
    raw = CASES[case]
    model = parse(EDGE, raw)
    before = normalized(model)
    assert normalized(parse(EDGE, translate(EDGE, model))) == before
    addon = render_cli_addon(model)
    assert normalized(parse_cli_addon(addon)) == before
    assert not any(
        line.strip() in {"config-transaction", "commit", "end"} for line in addon.splitlines()
    )
    assert not check_device(EDGE, raw).passed_offline_checks


def test_identity_and_both_tunnel_layers():
    raw = (SAVED / "ethernet-snapshot.cfg").read_text()
    assert raw == CASES["bootstrap-ethernet"]
    device = parse(EDGE, raw)[ROOT]
    assert device["sd-wan"]["config"] == {
        "system-ip": "192.0.2.17",
        "domain-id": 1,
        "site-id": 17,
        "sp-organization-name": "Branch Provider",
        "organization-name": "Branch Fabric",
        "validator": "198.51.100.10",
        "validator-port": 12346,
        "admin-tech-on-failure": True,
    }
    transport = "GigabitEthernet0/0/0"
    assert device["sd-wan"]["transport"] == [
        {"name": transport, "tunnel": {"encapsulation": "ipsec"}}
    ]
    ports = {i["name"]: i["config"] for i in device["interfaces"]["interface"]}
    assert ports["Tunnel1"]["sdwan-tunnel"] == {
        "profile": EDGE,
        "mode": "sdwan",
        "ipv4-unnumbered": transport,
        "source-interface": transport,
    }
    assert ports[transport]["address"] == ["192.0.2.2/30"]
    assert "ip-tunnel" not in ports["Tunnel1"]
    assert (
        "sdwan-tunnel-source-without-matching-transport"
        not in check_device(EDGE, raw).candidate.issues
    )


@pytest.mark.parametrize(
    "line, expected",
    [
        ("vbond validator.example", {"validator": "validator.example"}),
        (
            "vbond validator.example port 12346",
            {"validator": "validator.example", "validator-port": 12346},
        ),
        ("vbond 2001:db8::1 port 65535", {"validator": "2001:db8::1", "validator-port": 65535}),
        ("no admin-tech-on-failure", {"admin-tech-on-failure": False}),
        ("no upgrade-confirm", {"upgrade-confirm-disabled": True}),
        ("upgrade-confirm 5", {"upgrade-confirm": 5}),
        ("ipv6-strict-control false", {"ipv6-strict-control": False}),
        ("no ipv6-strict-control", {"ipv6-strict-control-reset": True}),
    ],
)
def test_explicit_disable_reset_and_omission_are_different(line, expected):
    model = parse(EDGE, "system\n " + line)
    assert model[ROOT]["sd-wan"]["config"] == expected
    assert translate(EDGE, model) == f"system\n {line}\n!\n"
    with pytest.raises(ConfigError):
        parse(EDGE, f"system\n {line}\n {line}")


@pytest.mark.parametrize("value", [0, 65536, True, "12346", -1])
def test_validator_port_must_be_an_integer_with_a_host(value):
    model = parse(EDGE, CASES["validator-dns"])
    cfg = model[ROOT]["sd-wan"]["config"]
    cfg["validator-port"] = value
    with pytest.raises(ConfigError):
        validate(model)
    cfg["validator-port"] = 12346
    del cfg["validator"]
    with pytest.raises(ConfigError):
        validate(model)


@pytest.mark.parametrize(
    "cmd",
    [
        "vbond validator.lab port 0",
        "vbond validator.lab port 065",
        "vbond validator.lab port 65536",
        "vbond validator.lab port 3 local",
        "vbond validator.lab ztp-server",
        "vbond 2001:db8::12%lo0",
        "vbond [2001:db8::12]",
        "vbond abc:12346",
        "vbond 192.0.2.1\n vbond 192.0.2.1 port 2",
        "domain-id 4294967296",
        "no upgrade-confirm 5",
        "no upgrade-confirm\n upgrade-confirm 5",
        "upgrade-confirm 60\n no upgrade-confirm",
        "upgrade-confirm 0",
        "ipv6-strict-control true\n no ipv6-strict-control",
        "ipv6-strict-control 1",
        "admin-tech-on-failure\n no admin-tech-on-failure",
        "sp-organization-name bad;name",
    ],
)
def test_invalid_and_wrong_role_settings(cmd):
    with pytest.raises(ConfigError):
        parse(EDGE, "system\n " + cmd)


@pytest.mark.parametrize(
    "case, issue",
    [
        ("boot-disabled", "sdwan-upgrade-confirmation-explicitly-disabled"),
        (
            "boot-failure-diagnostics",
            "sdwan-reboot-diagnostics-storage-and-privacy-review-required",
        ),
        ("transport-wrong-source", "sdwan-tunnel-source-without-matching-transport"),
        ("transport-wrong-donor", "sdwan-tunnel-donor-and-source-differ"),
        ("transport-no-encapsulation", "sdwan-transport-encapsulation-not-in-fragment"),
        ("transport-disabled", "sdwan-bootstrap-physical-interface-disabled"),
        ("transport-disabled", "sdwan-overlay-tunnel-disabled"),
        ("transport-ipv6-incomplete", "sdwan-ipv6-control-without-tunnel-ipv6-enable"),
        ("transport-ipv6-addon", "sdwan-overlay-tunnel-source-not-in-fragment"),
        ("bootstrap-minimum", "sdwan-bootstrap-physical-interface-not-in-fragment"),
    ],
)
def test_cross_checks_survive_exact_readback(case, issue):
    raw = CASES[case]
    check = check_device(EDGE, raw, readback=raw)
    assert check.comparison == "identical"
    assert issue in check.candidate.issues
    assert issue in check.readback.issues
    assert not check.passed_offline_checks


@pytest.mark.parametrize(
    "change",
    [
        "tunnel mode sdwan",
        "tunnel source GigabitEthernet0/0/0",
        "tunnel mode gre ip",
        "ip address 192.0.2.1 255.255.255.0",
        "tunnel destination 192.0.2.1",
        "vrf forwarding 20",
    ],
)
def test_overlay_tunnel_rejects_mixed_configuration(change):
    port = "interface Tunnel10\n tunnel mode sdwan\n tunnel source GigabitEthernet0/0/0\n"
    with pytest.raises(ConfigError):
        parse(EDGE, port + " " + change)


def test_tunnel_requires_ethernet_transport_and_managed_renderer():
    overlay = "interface Tunnel10\n tunnel source GigabitEthernet0/0/0\n tunnel mode sdwan\n"
    model = parse(EDGE, overlay)
    for other in ("iosxe", "ios", "iosxr", "vyos", "sonic", "nxos", "eos"):
        with pytest.raises(ConfigError):
            translate(other, model)
        with pytest.raises(ConfigError):
            parse(other, overlay)
    with pytest.raises(ConfigError):
        parse(EDGE, "interface Tunnel10\n tunnel mode sdwan")
    with pytest.raises(ConfigError):
        parse(EDGE, overlay.replace("GigabitEthernet0/0/0", "Tunnel11"))
    with pytest.raises(ConfigError):
        parse(EDGE, overlay.replace("Tunnel10", "GigabitEthernet0/0/1"))


def test_session_cli_only_returns_review_information(monkeypatch, capsys, tmp_path):
    source = SAVED / "ethernet-committed.cfg"
    monkeypatch.setattr(sys, "argv", ["rosetta", "audit-sdwan-session", str(source)])
    main()
    result = json.loads(capsys.readouterr().out)
    assert result == {
        "round_trip": True,
        "stages": ["commit", "commit"],
        "ended": True,
        "reviews": ["manager-ownership-and-device-commit-state-unverified"],
    }
    for name in ("ethernet-pending", "identity-pending", "identity-committed"):
        report = audit_sdwan_session((SAVED / f"{name}.cfg").read_text())
        assert report["stages"][-1] == ("pending" if name.endswith("pending") else "commit")
        assert not report["ended"]
    incorrect = audit_sdwan_session((SAVED / "source-before-wan.cfg").read_text())
    assert "transport-interface-not-in-earlier-commit" in incorrect["reviews"]
    invalid = tmp_path / "private-input.cfg"
    invalid.write_text("config-transaction\nsystem\n host-name PRIVATE-DEMO\ncommit force")
    monkeypatch.setattr(sys, "argv", ["rosetta", "audit-sdwan-session", str(invalid)])
    with pytest.raises(SystemExit) as exc:
        main()
    captured = capsys.readouterr()
    assert exc.value.code == 2 and not captured.out
    assert "PRIVATE-DEMO" not in captured.err and str(invalid) not in captured.err
