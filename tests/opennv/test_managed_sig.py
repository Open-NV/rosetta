"""Synthetic Manager and device checks. No live policy attachment or provider access."""

import json
import sys
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import (
    ROOT,
    ConfigError,
    check_device,
    controller,
    merge,
    parse,
    parse_cli_addon,
    render_cli_addon,
    translate,
    validate,
)
from opennv_rosetta.cli import main

BASE = Path(__file__).parents[2] / "fixtures"
EDGE = "iosxe_sdwan"
BRANCH = (BASE / "devices/managed/regional-sig.cfg").read_text()
POLICY = (BASE / "controller/regional-sig.cfg").read_text()
ROUTE = "ip sdwan route vrf 40 203.0.113.0/24 service sig\n"
HEADER = "sdwan service sig vrf global\n ha-pairs\n"
PAIR = "  interface-pair Tunnel601 Tunnel602\n"


def test_branch_model_device_and_explicit_addon_boundaries():
    model = parse(EDGE, BRANCH)
    sig = model[ROOT]["managed-sig"]
    assert sig["sig-route"] == [{"vrf": "40", "prefix": "203.0.113.0/24"}]
    assert sig["sig-service"] == [
        {
            "vrf": "global",
            "interface-pair": [
                {
                    "active": "Tunnel100101",
                    "backup": "Tunnel100102",
                    "active-weight": 100,
                    "backup-weight": 100,
                },
                {
                    "active": "Tunnel100103",
                    "backup": "Tunnel100104",
                    "active-weight": 200,
                    "backup-weight": 200,
                },
            ],
        }
    ]
    assert parse(EDGE, translate(EDGE, model)) == model
    addon = render_cli_addon(model)
    assert addon.endswith(" exit\nexit\n")
    assert "!" not in addon
    assert parse_cli_addon("\n".join(line.strip() for line in addon.splitlines())) == model
    report = check_device(EDGE, BRANCH, readback=translate(EDGE, model))
    assert report.comparison == "equivalent-model"
    assert not report.candidate.unresolved
    assert not report.passed_offline_checks
    assert {
        "managed-sig-provider-tunnels-and-failover-review-required",
        "managed-sig-ha-load-sharing-and-weights-review-required",
        "managed-sig-routing-and-controller-policy-precedence-review-required",
    } <= set(report.candidate.issues)


@pytest.mark.parametrize(
    "old,new",
    [
        ("203.0.113.0/24", "0.0.0.0/0"),
        ("active-interface-weight 100", "active-interface-weight 101"),
        ("backup-interface-weight 200", "backup-interface-weight 1"),
        ("Tunnel100104", "Tunnel100105"),
        ("vrf global", "vrf 40"),
    ],
)
def test_detect_changes_and_prevent_implicit_merge(old, new):
    changed = BRANCH.replace(old, new)
    report = check_device(EDGE, BRANCH, readback=changed)
    assert report.comparison == "different"
    with pytest.raises(ConfigError):
        merge(parse(EDGE, changed), parse(EDGE, BRANCH))


def test_explicit_defaults_reserved_vpns_and_missing_dependencies():
    plain = parse(EDGE, HEADER + PAIR)
    weighted = parse(EDGE, HEADER + PAIR.rstrip() + " backup-interface-weight 1\n")
    assert plain != weighted
    for model in (plain, weighted):
        assert parse_cli_addon(render_cli_addon(model)) == model
    fragment = ROUTE.replace("203.0.113.0/24", "0.0.0.0/0") + HEADER.replace("global", "513") + PAIR
    report = check_device(EDGE, fragment).candidate
    assert {r.code for r in report.unresolved} == {
        "managed-sig-route-vrf",
        "managed-sig-service-vrf",
    }
    assert "managed-sig-default-route-and-loss-of-inspection-review-required" in report.issues
    v6 = BRANCH.replace("address-family ipv4", "address-family ipv6")
    assert "managed-sig-route-ipv4-family" in {
        r.code for r in check_device(EDGE, v6).candidate.unresolved
    }


@pytest.mark.parametrize(
    "text",
    [
        ROUTE + ROUTE,
        ROUTE.replace("203.0.113.0/24", "203.0.113.1/24"),
        ROUTE.replace("203.0.113.0/24", "2001:db8::/32"),
        ROUTE.replace("203.0.113.0/24", "203.0.113.0/255.255.255.0"),
        ROUTE.replace("service sig", "service sig extra"),
        "no " + ROUTE,
        "sdwan\n " + ROUTE,
        "interface GigabitEthernet1\n " + ROUTE,
        HEADER,
        HEADER + PAIR + PAIR,
        HEADER + PAIR + HEADER + PAIR,
        HEADER + PAIR + " ha-pairs\n" + PAIR,
        HEADER + PAIR + "  interface-pair Tunnel603 Tunnel601\n",
        HEADER + PAIR.replace("Tunnel602", "Tunnel601"),
        HEADER + PAIR.replace("Tunnel601", "GigabitEthernet1"),
        HEADER + PAIR.replace("Tunnel601", "Tunnel0001"),
        HEADER + PAIR.replace("Tunnel601", "Tunnel2147483648"),
        HEADER + PAIR.replace("Tunnel601", "Tunnel601 active-interface-weight 256"),
        HEADER + PAIR.replace("Tunnel601", "Tunnel601 backup-interface-weight 1"),
        HEADER + PAIR.rstrip() + " backup-interface-weight 0\n",
        HEADER + PAIR.rstrip() + " backup-interface-weight 01\n",
        HEADER + "  interface-pair Tunnel601\n",
        HEADER + "  no interface-pair\n",
        POLICY,
    ],
)
def test_reject_ambiguous_or_wrong_context(text):
    with pytest.raises(ConfigError):
        parse(EDGE, text)


@pytest.mark.parametrize("vpn", ["0", "01", "512", "65526", "65531", "70000", "blue"])
def test_vpn_scope(vpn):
    for bad in (ROUTE.replace("vrf 40", f"vrf {vpn}"), HEADER.replace("global", vpn) + PAIR):
        with pytest.raises(ConfigError):
            parse(EDGE, bad)


@pytest.mark.parametrize("vpn", ["1", "511", "513", "65525"])
def test_valid_vpn_intervals(vpn):
    model = parse(
        EDGE, ROUTE.replace("vrf 40", f"vrf {vpn}") + HEADER.replace("global", vpn) + PAIR
    )
    assert parse_cli_addon(render_cli_addon(model)) == model


@pytest.mark.parametrize(
    "pair",
    [
        {"active-weight": True},
        {"backup-weight": "1"},
        {"active-weight": 0},
        {"backup": "Tunnel601"},
        {"backup": "Tunnel602\nend"},
        {"active": "Tunnel2147483648"},
        {"unexpected": 1},
    ],
)
def test_structured_input_and_cross_profile_rejection(pair):
    good = parse(EDGE, HEADER + PAIR)
    model = deepcopy(good)
    model[ROOT]["managed-sig"]["sig-service"][0]["interface-pair"][0].update(pair)
    with pytest.raises(ConfigError):
        translate(EDGE, model)
    with pytest.raises(ConfigError):
        validate(model)
    assert good != model


def test_manager_addon_requires_both_exits_and_local_ownership():
    good = parse(EDGE, ROUTE + HEADER + PAIR)
    for text in (HEADER + PAIR, HEADER + PAIR + "exit\n", HEADER + PAIR + "exit\nexit\nexit\n"):
        with pytest.raises(ConfigError):
            parse_cli_addon(text)
    for other in ("ios", "iosxe", "iosxr", "nxos", "eos", "vyos", "sonic"):
        with pytest.raises(ConfigError):
            translate(other, good)
        with pytest.raises(ConfigError):
            parse(other, ROUTE + HEADER + PAIR)


def test_controller_scope_and_routing_are_checked_independently():
    assert "edge_scope" not in controller.audit(POLICY)
    result = controller.audit(POLICY, data_edge=BRANCH)
    assert result["unresolved"] == []
    assert result["edge_scope"] == {
        "site_attachments": 1,
        "vpn_matched_attachments": 1,
        "matching_vpns": 1,
        "sig_policy_vpns": 1,
        "sig_policy_and_route_vpns": 1,
    }
    assert "sig-service-route-and-policy-share-vpn" in result["reviews"]
    policy_only = controller.audit(POLICY, data_edge=BRANCH.split(ROUTE)[0])
    assert not policy_only["unresolved"]
    assert "sig-tunnel-pairing-not-in-edge-input" in policy_only["reviews"]
    assert policy_only["edge_scope"]["sig_policy_and_route_vpns"] == 0
    partial = POLICY.replace("vpn-list CORP vpn 40", "vpn-list CORP\n   vpn 40\n   vpn 42")
    assert (
        "other-policy-vpns-absent-on-edge" in controller.audit(partial, data_edge=BRANCH)["reviews"]
    )


@pytest.mark.parametrize("site", [100, 199, 301])
def test_both_range_ends_and_single_site_match(site):
    result = controller.audit(POLICY, data_edge=BRANCH.replace("site-id 140", f"site-id {site}"))
    assert result["edge_scope"]["site_attachments"] == 1


@pytest.mark.parametrize(
    "edge,problem",
    [
        (BRANCH.replace("site-id 140", "site-id 200"), "edge-data-policy-attachment"),
        (BRANCH.replace(" site-id 140\n", ""), "edge-site-id"),
        (BRANCH.replace(" 40", " 41"), "edge-data-policy-vpn"),
        (BRANCH.replace("route vrf 40", "route vrf 42"), "edge-configuration-reference"),
    ],
)
def test_cli_reports_unresolved_scope_without_exposing_values(
    edge, problem, tmp_path, capsys, monkeypatch
):
    path = tmp_path / "private-edge"
    path.write_text(edge)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "rosetta",
            "audit-controller",
            str(BASE / "controller/regional-sig.cfg"),
            "--data-edge",
            str(path),
        ],
    )
    with pytest.raises(SystemExit) as status:
        main()
    assert status.value.code == 1
    result = capsys.readouterr().out
    assert problem in json.loads(result)["unresolved"]
    assert not any(
        word in result
        for word in ("REGIONAL", "LAB-BRANCH", "192.0.2.", "Tunnel100101", "private-edge")
    )
