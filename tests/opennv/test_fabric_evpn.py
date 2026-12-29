"""Integration checks for native EVPN families, fragment references and guest captures."""

import json
from pathlib import Path

import pytest

from lab.eos.campaign.run import filter_readback, get_case_set
from lab.eos.campaign.validate_report import validate_report
from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate
from opennv_rosetta.references import check_references
from opennv_rosetta.render import normalized

FIXTURES = Path(__file__).parents[2] / "fixtures"
FOUR = ("iosxe", "nxos", "iosxr", "eos")


def research(platform, key):
    rows = json.loads((FIXTURES / f"research/{platform}.json").read_text())
    return next(row["native"] for row in rows if row["id"] == f"{platform}-{key}")


@pytest.mark.parametrize(
    ("platform", "case"),
    (
        ("iosxe", "evpn-ibgp-source"),
        ("nxos", "evpn-rr-ibgp"),
        ("iosxr", "evpn-ibgp-source"),
        ("eos", "evpn-two-peers"),
    ),
)
def test_bgp_evpn_stays_in_the_native_scope(platform, case):
    source = research(platform, case)
    data = parse(platform, source)
    assert not check_references(data)
    assert "afi-safi" not in data[ROOT]["routing"]["bgp"]
    assert parse(platform, translate(platform, data)) == data
    for target in {*FOUR, "ios", "iosxe_sdwan", "vyos", "sonic"} - {platform}:
        with pytest.raises(ConfigError):
            translate(target, data)
    result = check_device(platform, source)
    assert result.candidate.round_trip
    assert "fabric-underlay-and-forwarding-review-required" in result.candidate.issues
    assert not result.passed_offline_checks


@pytest.mark.parametrize("platform", FOUR)
def test_evpn_does_not_overwrite_unicast_settings(platform):
    nested = platform in {"iosxr", "nxos"}
    peer = "192.0.2.2"
    lines = ["router bgp 64512"]
    if nested:
        lines += [
            f" neighbor {peer}",
            "  remote-as 64512",
            "  address-family ipv4 unicast",
            "  address-family l2vpn evpn",
            "   route-reflector-client",
        ]
    else:
        lines += [
            f" neighbor {peer} remote-as 64512",
            " address-family ipv4",
            f"  neighbor {peer} activate",
        ]
        if platform == "iosxe":
            lines += [" exit-address-family", " address-family l2vpn evpn"]
        else:
            lines.append(" address-family evpn")
        lines.append(f"  neighbor {peer} activate")
    data = parse(platform, "\n".join(lines))
    bgp = data[ROOT]["routing"]["bgp"]
    assert bgp["evpn"]["evpn-peer"][0]["address"] == peer
    assert (bgp["neighbor"][0]["neighbor-afi-safi"] if nested else bgp["afi-safi"])[0][
        "name"
    ] == "ipv4-unicast"
    assert parse(platform, translate(platform, data)) == data


def test_partial_family_preserves_missing_dependencies_without_inventing_peers():
    part = parse("iosxe", research("iosxe", "evpn-mpls"))
    assert {x.code for x in check_references(part)} == {"evpn-peer"}
    assert "remote-as" not in translate("iosxe", part)
    full = merge(parse("iosxe", "router bgp 64512\n neighbor 192.0.2.2 remote-as 64513"), part)
    assert not check_references(full)
    xr = parse("iosxr", research("iosxr", "evpn-bgp-control-plane"))
    assert {x.code for x in check_references(xr)} == {"bgp-source-interface"}
    eos = parse("eos", research("eos", "bgp-evpn"))
    assert {x.code for x in check_references(eos)} == {"evpn-vlan", "evpn-vlan-vni"}


@pytest.mark.parametrize("platform", ["ios", "iosxe_sdwan", "eos"])
def test_l2vpn_evpn_is_not_a_portable_header(platform):
    with pytest.raises(ConfigError):
        parse(platform, "router bgp 64512\n address-family l2vpn evpn")


@pytest.mark.parametrize(
    ("platform", "body"),
    [
        ("eos", " address-family evpn\n  neighbor 192.0.2.2 send-community both"),
        (
            "eos",
            " address-family evpn\n  neighbor 192.0.2.2 activate\n  neighbor 192.0.2.2 activate",
        ),
        ("iosxe", " address-family l2vpn evpn\n  neighbor 192.0.2.2 send-community extended"),
        ("iosxe", " address-family l2vpn evpn\n  neighbor 224.0.0.1 activate"),
        ("iosxe", " address-family l2vpn evpn\n  network 192.0.2.0 mask 255.255.255.0"),
        ("nxos", " address-family l2vpn evpn\n address-family l2vpn evpn"),
        ("nxos", " neighbor 192.0.2.2\n  address-family l2vpn evpn"),
        (
            "nxos",
            " neighbor 192.0.2.2\n  remote-as 64513\n  address-family l2vpn evpn\n   route-reflector-client",
        ),
        (
            "nxos",
            " neighbor 192.0.2.2\n  remote-as 64512\n  address-family l2vpn evpn\n   route-policy TEST in",
        ),
        (
            "iosxr",
            " neighbor 192.0.2.2\n  remote-as 64512\n  address-family l2vpn evpn\n   route-map TEST out",
        ),
        (
            "iosxr",
            " neighbor 192.0.2.2\n  remote-as 64512\n  update-source Serial0\n  address-family l2vpn evpn",
        ),
        (
            "iosxr",
            " neighbor 192.0.2.2\n  remote-as 64512\n  address-family l2vpn evpn\n   activate",
        ),
    ],
)
def test_wrong_ancestry_and_unsupported_options_fail_closed(platform, body):
    with pytest.raises(ConfigError):
        parse(platform, "router bgp 64512\n" + body)


def test_evpn_policy_and_merge_boundaries():
    native = research("iosxe", "evpn-ibgp-source")
    original = parse("iosxe", native)
    edited = parse("iosxe", native.replace("send-community both", "route-map EXTERNAL in"))
    assert {issue.code for issue in check_references(edited)} == {"evpn-route-map"}
    assert "EXTERNAL" not in repr(check_references(edited))
    with pytest.raises(ConfigError):
        merge(edited, original)
    assert merge(original, original) == original
    peer = original[ROOT]["routing"]["bgp"]["evpn"]["evpn-peer"][0]
    peer["route-policy-in"] = "WRONG"
    with pytest.raises(ConfigError):
        translate("iosxe", original)


def test_ceos_first_trial_retains_missing_lines_and_second_round_trips():
    base = FIXTURES / "captures/eos/fabric"
    first = validate_report(base / "trial-1.json")
    assert [x[0] for x in first if x[1] == "readback_mismatch"] == ["vxlan-vtep", "varp-svi"]
    plan = get_case_set("eos-fabric-canonical-v1")[1]
    assert validate_report(base / "trial-2.json") == [
        (p["id"], "passed", [], [], "roundtrip") for p in plan
    ]
    initial = get_case_set("eos-fabric-v1")[1]
    report = json.loads((base / "trial-2.json").read_text())
    for expected, old, case in zip(plan, initial, report["cases"], strict=True):
        assert expected["steps"] == old["steps"]
        source = parse("eos", "\n".join(expected["expected"]))
        readback = parse("eos", "\n".join(case["readback"]))
        assert normalized(source) == normalized(readback)
        if case["id"] in {"vxlan-vtep", "varp-svi"}:
            assert normalized(parse("eos", "\n".join(old["expected"]))) == normalized(readback)


@pytest.mark.parametrize(
    ("idx", "old", "new"),
    [
        (1, "interface Vxlan1", "interface Vxlan2"),
        (3, "address-family evpn", "address-family ipv4"),
        (4, "vlan 120", "vlan 220"),
        (5, "interface Ethernet1", "interface Ethernet2"),
    ],
)
def test_ceos_wrong_readback_scope_is_not_accepted(idx, old, new):
    expected = get_case_set("eos-fabric-canonical-v1")[1][idx]["expected"]
    changed = "\n".join(expected).replace(old, new)
    _, missing = filter_readback(changed, expected)
    assert expected[-1] in missing


def test_sonic_mapped_and_unmapped_captures_remain_distinct():
    directory = FIXTURES / "captures/sonic/campaigns/sonic-fabric-6"
    manifest = json.loads((directory / "manifest.json").read_text())
    assert (manifest["passed"], manifest["failed"]) == (6, 0)
    for entry in manifest["cases"]:
        key = entry["case_id"]
        record = json.loads((directory / f"{key}.json").read_text())
        source = research("sonic", key.removeprefix("sonic-"))
        assert (
            json.loads(translate("sonic", parse("sonic", source)))
            == record["expected_config"]
            == json.loads(source)
        )
    for key in ("vxlan-tunnel", "vxlan-evpn-vlan"):
        with pytest.raises(ConfigError):
            parse("sonic", research("sonic", key))


@pytest.mark.parametrize(
    ("platform", "name", "good", "canonical"),
    [
        ("iosxr", "BVI810", "2.a.b", "0002.000a.000b"),
        ("iosxe", "BDI110", "0200.0000.00BB", "0200.0000.00bb"),
    ],
)
def test_bridge_gateway_mac_scope_and_canonicalization(platform, name, good, canonical):
    source = f"interface {name}\n mac-address {good}"
    candidate = parse(platform, source)
    assert "mac-address " + canonical in translate(platform, candidate)
    assert check_device(platform, source).candidate.issues
    for other in set(FOUR) - {platform}:
        with pytest.raises(ConfigError):
            translate(other, candidate)
    for bad in ("0100.0000.0000", "0000.0000.0000", "0011.2233", "0200.12345.0001"):
        with pytest.raises(ConfigError):
            parse(platform, source.replace(good, bad))


@pytest.mark.parametrize("vni", [1, 4095, 4096, 16777215, 16777216])
def test_xe_member_bounds(vni):
    native = research("iosxe", "vxlan-nve").replace("10120", str(vni))
    if 4096 <= vni <= 16777215:
        assert f"member vni {vni} ingress-replication" in translate("iosxe", parse("iosxe", native))
    else:
        with pytest.raises(ConfigError):
            parse("iosxe", native)


def test_anycast_svi_requires_dependencies_in_device_review():
    data = parse("nxos", "interface Vlan220\n fabric forwarding mode anycast-gateway")
    assert {item.code for item in check_references(data)} == {
        "anycast-gateway-mac",
        "anycast-gateway-vni",
    }


@pytest.mark.parametrize(
    "command",
    [
        "interface nve1\n source-interface loopback\n host-reachability protocol bgp",
        "interface nve1\n source-interface Loopback0\n source-interface Loopback1",
        "interface Port-channel10\n ethernet-segment",
        "interface Port-channel10\n esi system-mac 1",
        "interface port-channel 10\n ethernet-segment\n  esi system-mac",
        "vlan 10,10",
        "vlan 10-7",
        "vlan 20,4095",
    ],
)
def test_bad_context_cannot_disappear(command):
    with pytest.raises(ConfigError):
        parse("nxos", command)
    if command.startswith("vlan "):
        with pytest.raises(ConfigError):
            parse("eos", command)


def test_vyos_fabric_capture():
    directory = FIXTURES / "captures/vyos/fabric"
    source = (directory / "candidate.set").read_text()
    readback = (directory / "running-readback.set").read_text()
    info = json.loads((directory / "provenance.json").read_text())
    result = check_device("vyos", source, readback=readback)
    assert result.comparison == "equivalent-model" and not result.candidate.unresolved
    assert result.readback.statements == info["readback_statement_count"] == 11
    assert info["minisign_verified"] and info["commit_readback_confirmed"]
    assert not any(
        info[key]
        for key in (
            "bgp_session_asserted",
            "evpn_route_exchange_asserted",
            "vxlan_forwarding_asserted",
            "peer_reachability_asserted",
        )
    )


@pytest.mark.parametrize(
    "invalid",
    [
        "set interfaces vxlan eth0 vni 10120",
        "set interfaces vxlan vxlan1 vlan-to-vni 120 vni 10120",
        "set interfaces vxlan vxlan1 remote 2001:db8::1\nset interfaces vxlan vxlan1 source-address 192.0.2.22",
        "set interfaces vxlan vxlan1 remote 192.0.2.22\nset interfaces vxlan vxlan1 group 239.0.0.22",
        "set interfaces bridge br110 member interface vxlan1\nset interfaces bridge br120 member interface vxlan1",
        "set protocols bgp address-family l2vpn-evpn flooding disable\nset protocols bgp address-family l2vpn-evpn flooding head-end-replication",
    ],
)
def test_vyos_conflicts_and_scope(invalid):
    with pytest.raises(ConfigError):
        parse("vyos", invalid)


def test_sonic_global_fields_equal_loaded_and_rendered_fields():
    directory = FIXTURES / "captures/sonic/campaigns/sonic-fabric-globals-3"
    report = json.loads((directory / "manifest.json").read_text())
    assert report["passed"] == len(report["cases"]) == 3
    for row in report["cases"]:
        capture = json.loads((directory / (row["case_id"] + ".json")).read_text())
        expected = capture["expected_config"]
        assert expected == capture["sanitized_readback_config"]
        assert json.loads(translate("sonic", parse("sonic", json.dumps(expected)))) == expected


@pytest.mark.parametrize("count", [1, 2])
@pytest.mark.parametrize("site_id", ["1", "100", "281474976710655"])
def test_nexus_bgw_nested_replication_and_dependencies(count, site_id):
    case = "evpn-bgw-one-vni" if count == 1 else "evpn-bgw-two-vnis"
    native = research("nxos", case).replace("border-gateway 100", "border-gateway " + site_id)
    model = parse("nxos", native)
    nve = model[ROOT]["cisco-nve"]
    assert nve["multisite-site-id"] == site_id
    members = nve["nve-interface"][0]["member-vni"]
    assert [item.get("multisite-ingress-replication") for item in members] == [True] + [None] * (
        count - 1
    )
    rendered = translate("nxos", model)
    assert (
        " member vni 50120\n  ingress-replication protocol bgp\n  multisite ingress-replication"
        in rendered
    )
    report = check_device("nxos", native, readback=rendered)
    assert report.candidate.round_trip and not report.candidate.unresolved
    assert (
        "nxos-evpn-multisite-platform-license-underlay-and-site-consistency-review-required"
        in report.candidate.issues
    )
    assert parse("nxos", rendered) == model
    missing = native.replace("interface loopback10\n ip address 192.0.2.10/32\n", "")
    assert {r.code for r in check_device("nxos", missing).candidate.unresolved} == {
        "nve-multisite-loopback"
    }


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("50120", "16777215"),
        (
            "  multisite ingress-replication",
            "  multisite ingress-replication\n  multisite ingress-replication",
        ),
        ("  ingress-replication protocol bgp\n", ""),
        ("  multisite ingress-replication", " multisite ingress-replication"),
        ("  multisite ingress-replication", "  multisite ingress-replication optimized"),
        ("border-gateway 100", "border-gateway " + "9" * 4500),
    ],
)
def test_bgw_member_syntax_and_site_id_fail_closed(old, new):
    with pytest.raises(ConfigError):
        parse("nxos", research("nxos", "evpn-bgw-one-vni").replace(old, new))


def test_nxos_multisite_maximum_member_per_107_guide():
    native = research("nxos", "evpn-bgw-one-vni").replace("50120", "16777214")
    model = parse("nxos", native)
    assert "member vni 16777214" in translate("nxos", model)
    assert check_device("nxos", native).candidate.round_trip
