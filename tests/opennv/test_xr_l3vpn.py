"""Independent assertions for customer and provider MP-BGP hierarchy on XR."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from opennv_rosetta import (
    ROOT,
    ConfigError,
    check_device,
    merge,
    parse,
    parse_xr_session,
    translate,
)
from opennv_rosetta.references import check_references, require_resolved
from opennv_rosetta.render import normalized

CASES = {
    r["id"].removeprefix("iosxr-l3vpn-"): r["native"]
    for r in json.loads((Path(__file__).parents[2] / "fixtures/research/iosxr.json").read_bytes())
}
XR = "iosxr"


@pytest.mark.parametrize("version", [4, 6])
def test_retain_the_negative_hierarchy_and_correct_scope_separately(version):
    key = "vrf-rd-route-targets" if version == 4 else "vrf-ipv6-route-target"
    with pytest.raises(ConfigError):
        parse(XR, CASES[key])
    data = parse(XR, CASES[f"ipv{version}-separate-target-scope"])
    require_resolved(data)
    model = data[ROOT]
    config = model["network-instances"]["network-instance"][0]["config"]
    vpn = model["routing"]["bgp"]["vpn-instance"][0]
    number = 101 if version == 4 else 106
    assert vpn == {
        "profile": XR,
        "vrf": config["name"],
        "route-distinguisher": f"192.0.2.1:{number}",
        "afi-safi": [{"name": f"ipv{version}-unicast"}],
    }
    assert "route-distinguisher" not in config
    assert config["vpn-targets"]["target-set"] == [
        {"family": f"ipv{version}", "direction": dir_, "value": [f"64512:{number}"]}
        for dir_ in ("import", "export")
    ]
    rendered = translate(XR, data)
    top, bgp = rendered.split("router bgp ")
    assert "route-target" not in bgp and " rd " not in top
    assert parse(XR, rendered) == data


def test_independent_redistribution_order_and_label_mode():
    data = parse(XR, CASES["dual-stack-vrf-labels"])
    vrf = data[ROOT]["routing"]["bgp"]["vpn-instance"][0]
    assert vrf["afi-safi"] == [
        {"name": "ipv4-unicast", "label-mode": "per-vrf", "redistribute": ["static", "connected"]},
        {"name": "ipv6-unicast", "label-mode": "per-vrf", "redistribute": ["connected", "static"]},
    ]
    assert data == parse(XR, translate(XR, data))
    assert merge(data, data) == data
    changed = copy.deepcopy(data)
    del changed[ROOT]["routing"]["bgp"]["vpn-instance"][0]["afi-safi"][0]["label-mode"]
    with pytest.raises(ConfigError):
        merge(data, changed)


@pytest.mark.parametrize("version", [4, 6])
def test_repeated_customer_peer_across_vrfs_is_not_a_provider_neighbor(version):
    text = CASES[f"ipv{version}-overlap-two-ce"]
    model = parse(XR, text)
    require_resolved(model)
    routing = model[ROOT]["routing"]["bgp"]
    assert len(routing["neighbor"]) == 1 and len(routing["vpn-instance"]) == 2
    assert routing["neighbor"][0]["address"] == "192.0.2.10"
    assert routing["afi-safi"] == [{"name": f"vpnv{version}-unicast", "profile": XR}]
    assert routing["neighbor"][0]["neighbor-afi-safi"][0]["name"] == f"vpnv{version}-unicast"
    addr = "198.51.100.2" if version == 4 else "2001:db8:101::2"
    for vrf, number in zip(routing["vpn-instance"], [101, 202], strict=True):
        assert vrf["vrf"] == f"EDGE{number}"
        assert vrf["route-distinguisher"] == f"192.0.2.1:{number}"
        assert vrf["neighbor"] == [
            {
                "address": addr,
                "config": {"remote-as": 64512 + number, "description": f"PARTNER-{number}"},
                "neighbor-afi-safi": [
                    {
                        "profile": XR,
                        "name": f"ipv{version}-unicast",
                        "config": {
                            "activate": True,
                            "route-policy-in": f"IN{number}",
                            "route-policy-out": f"OUT{number}",
                        },
                    }
                ],
            }
        ]
    rendered = translate(XR, model)
    assert normalized(parse(XR, rendered)) == normalized(model)
    result = check_device(XR, text, readback=rendered)
    assert result.comparison == "equivalent-model"
    assert not result.passed_offline_checks
    assert not [issue for issue in result.candidate.issues if issue.endswith("unconfirmed")]
    assert "iosxr-vpn-provider-peering-and-label-review-required" in result.candidate.issues


@pytest.mark.parametrize("version", [4, 6])
def test_overlapping_partner_bindings_keep_tags_and_policy_references_per_vrf(version):
    text = CASES[f"ipv{version}-overlap-two-ce"]
    model = parse(XR, text)
    device = model[ROOT]

    # These two interfaces reuse the same address. Their VLAN tags and VRFs
    # must remain paired rather than being collapsed by the overlapping address.
    tagged = [
        (row["config"]["dot1q"]["outer-id"], row["config"]["vrf"])
        for row in device["interfaces"]["interface"]
        if row["name"].startswith("TenGigE0/0/0/4.")
    ]
    assert tagged == [(101, "EDGE101"), (202, "EDGE202")]

    # Both partner policies resolve in the complete candidate. Removing the
    # first VRF's import policy definition leaves only that binding unresolved.
    assert not check_references(model)
    missing_first_policy = text.replace("route-policy IN101\n", "route-policy IN101-RENAMED\n", 1)
    issues = check_references(parse(XR, missing_first_policy))
    assert [(issue.code, issue.item) for issue in issues] == [
        ("iosxr-vpn-customer-route-policy", 1)
    ]


@pytest.mark.parametrize("version", [4, 6])
@pytest.mark.parametrize(
    "old,new",
    [
        ("route-policy IN202 in", "route-policy IN101 in"),
        ("remote-as 64714", "remote-as 64613"),
        ("192.0.2.1:202", "192.0.2.1:203"),
        ("64512:202", "64512:101"),
        ("label mode per-vrf", "redistribute connected"),
    ],
)
def test_changes_are_visible_even_if_every_reference_still_resolves(version, old, new):
    text = CASES[f"ipv{version}-overlap-two-ce"]
    other = text.replace(old, new, 1)
    result = check_device(XR, text, readback=other)
    assert result.comparison == "different"
    assert result.readback.round_trip and not result.readback.unresolved


@pytest.mark.parametrize("version", [4, 6])
def test_external_policy_dependencies_and_incomplete_families(version):
    partial = CASES[f"ipv{version}-ce-import-only"]
    result = check_device(XR, partial)
    assert result.candidate.round_trip
    assert "iosxr-vpn-customer-policy-pair-unconfirmed" in result.candidate.issues
    assert [u.code for u in result.candidate.unresolved] == ["iosxr-vpn-customer-route-policy"]
    with pytest.raises(ConfigError):
        require_resolved(parse(XR, partial))
    text = CASES[f"ipv{version}-ce-ethernet"]
    missing = text.replace(f"  address-family ipv{version} unicast\n   label mode per-vrf\n", "")
    assert "iosxr-vpn-customer-bgp-family-unconfirmed" in check_device(XR, missing).candidate.issues


def test_xr_session_boundary_preserves_the_missing_rd():
    session = parse_xr_session(CASES["iosxr-vrf-bgp"])
    rendered = translate(XR, session.candidate)
    assert "commit" not in rendered and " rd " not in rendered
    assert parse_xr_session(rendered + session.boundary) == session
    assert (
        "iosxr-vpn-route-distinguisher-unconfirmed" in check_device(XR, rendered).candidate.issues
    )


def test_both_provider_families_share_only_their_transport():
    model = parse(XR, CASES["vpnv4-vpnv6-provider-policy"])
    peer = model[ROOT]["routing"]["bgp"]["neighbor"][0]
    assert peer["config"]["update-source"] == {"profile": "iosxr", "interface": "Loopback0"}
    assert {a["name"] for a in peer["neighbor-afi-safi"]} == {"vpnv4-unicast", "vpnv6-unicast"}
    assert all(
        a["config"]
        == {"activate": True, "route-policy-in": "CORE-IN", "route-policy-out": "CORE-OUT"}
        for a in peer["neighbor-afi-safi"]
    )
    assert {r.code for r in check_references(model)} == {"bgp-route-policy"}
    fragment = CASES["bgp-vpnv4-neighbor-af"]
    result = check_device(XR, fragment)
    assert "iosxr-vpn-provider-global-family-unconfirmed" in result.candidate.issues
    assert [u.code for u in result.candidate.unresolved] == ["bgp-source-interface"]


@pytest.mark.parametrize("target", ["nxos", "ios", "iosxe", "iosxe_sdwan", "eos", "sonic", "vyos"])
@pytest.mark.parametrize(
    "key", ["ipv4-ce-ethernet", "vpnv4-vpnv6-provider", "bgp-vpnv4-neighbor-af"]
)
def test_no_cross_profile_flattening_of_vpn_intent(target, key):
    with pytest.raises(ConfigError):
        translate(target, parse(XR, CASES[key]))


@pytest.mark.parametrize(
    "repeated",
    [
        " vrf EDGE101",
        "  rd 192.0.2.1:101",
        "  address-family ipv4 unicast",
        "   label mode per-vrf",
        "  neighbor 198.51.100.2",
        "   remote-as 64613",
        "   address-family ipv4 unicast",
        "    route-policy IN101 in",
    ],
)
def test_duplicate_customer_declarations_are_rejected(repeated):
    text = CASES["ipv4-ce-ethernet"]
    assert repeated in text.splitlines()
    edited = "\n".join(row if row != repeated else row + "\n" + row for row in text.splitlines())
    with pytest.raises(ConfigError):
        parse(XR, edited)


@pytest.mark.parametrize(
    "bad",
    [
        " vrf EDGE\n  address-family vpnv4 unicast",
        " vrf EDGE\n  neighbor 192.0.2.2\n   remote-as 64514",
        " vrf EDGE\n  neighbor 192.0.2.2\n   address-family ipv4 unicast",
        " vrf EDGE\n  address-family ipv4 unicast\n   redistribute static\n   redistribute static",
        " vrf EDGE\n  address-family ipv4 unicast\n   redistribute connected route-policy MISSING",
        " vrf EDGE\n  address-family ipv4 unicast\n   label mode per-prefix",
        " address-family vpnv4 unicast\n address-family vpnv4 unicast",
        " address-family vpnv4 unicast\n  network 192.0.2.0/24",
        " neighbor 192.0.2.1\n  remote-as 64514\n  address-family vpnv4 unicast\n  address-family vpnv4 unicast",
    ],
)
def test_wrong_scope_or_partial_session_fails_without_discarding_commands(bad):
    with pytest.raises(ConfigError):
        parse(XR, "router bgp 64512\n" + bad + "\n")


@pytest.mark.parametrize("version,n", [(4, 101), (6, 202)])
@pytest.mark.parametrize("mode", ["timers", "disabled-timers", "multihop", "implicit-multihop"])
def test_vrf_neighbor_session_preferences_are_independent_of_global_sessions(version, n, mode):
    text = CASES[f"ipv{version}-ce-{mode}"]
    data = parse(XR, text)
    require_resolved(data)
    bgp = data[ROOT]["routing"]["bgp"]
    assert "neighbor" not in bgp
    cfg = bgp["vpn-instance"][0]["neighbor"][0]["config"]
    assert parse(XR, translate(XR, data)) == data
    check = check_device(XR, text).candidate
    if "timers" in mode:
        assert (cfg["keepalive"], cfg["hold-time"]) == ((10, 30) if mode == "timers" else (0, 0))
        assert "iosxr-vpn-customer-negotiated-timers-review-required" in check.issues
    else:
        assert cfg["update-source"] == f"Loopback{n}"
        if mode == "multihop":
            assert cfg["ebgp-multihop"] == 3 and "ebgp-multihop-default" not in cfg
        else:
            assert cfg["ebgp-multihop-default"] is True and "ebgp-multihop" not in cfg
        assert "iosxr-vpn-customer-multihop-path-review-required" in check.issues
        changed = text.replace(f" vrf EDGE{n}\n", "", 1)
        review = check_device(XR, changed).candidate
        assert (
            not review.unresolved
            and "iosxr-vpn-customer-source-vrf-review-required" in review.issues
        )
        missing = text.replace(f"update-source Loopback{n}", "update-source Loopback55")
        assert [r.code for r in check_references(parse(XR, missing))] == [
            "iosxr-vpn-customer-source-interface"
        ]


@pytest.mark.parametrize(
    "op",
    [
        "timers 65535 65535",
        "timers 0 3",
        "ebgp-multihop 1",
        "ebgp-multihop 255",
        "update-source TenGigE0/0/0/4.101",
    ],
)
def test_customer_timer_and_hop_boundaries(op):
    text = CASES["ipv4-ce-timers"].replace("timers 10 30", op)
    result = parse(XR, text)
    assert op in translate(XR, result)
    assert not check_references(result)


@pytest.mark.parametrize(
    "op",
    [
        "timers 1 1",
        "timers 1 2",
        "timers 65536 10",
        "timers 1 65536",
        "ebgp-multihop 0",
        "ebgp-multihop 256",
        "ebgp-multihop\n   ebgp-multihop 2",
        "update-source Loopback10 extra",
        "timers 1 3\n   timers 1 3",
    ],
)
def test_customer_timer_and_hop_rejections(op):
    with pytest.raises(ConfigError):
        parse(XR, CASES["ipv4-ce-timers"].replace("timers 10 30", op))


@pytest.mark.parametrize("op", ["ebgp-multihop 2", "ebgp-multihop"])
def test_ibgp_customer_neighbor_cannot_request_ebgp_hops(op):
    with pytest.raises(ConfigError):
        parse(
            XR,
            CASES["ipv4-ce-timers"]
            .replace("timers 10 30", op)
            .replace("remote-as 64613", "remote-as 64512"),
        )
