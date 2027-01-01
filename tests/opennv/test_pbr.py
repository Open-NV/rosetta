"""Cross-subtree policy-based routing invariants."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate
from opennv_rosetta.references import check_references
from opennv_rosetta.render import normalized

ACL = "ip access-list extended SOURCES\n permit ip 192.0.2.0 0.0.0.255 any\n"
MAP = "route-map WAN permit 10\n match ip address SOURCES\n set ip next-hop 198.51.100.1\n"
ATTACH = "interface GigabitEthernet1\n ip policy route-map WAN\n"
HOPS = """route-map WAN permit 10
 match ip address SOURCES
 set ip next-hop verify-availability 198.51.100.1 10 track 101
 set ip next-hop verify-availability 198.51.100.2 20 track 102
"""
TRACK = """interface GigabitEthernet2
 description FIRST
interface GigabitEthernet3
 description SECOND
track 101 interface GigabitEthernet2 ip routing
track 102 interface GigabitEthernet3 line-protocol
"""


def case(platform, case_id, folder="research"):
    path = Path(__file__).parents[2] / "fixtures" / folder / (platform + ".json")
    return next(r["native"] for r in json.loads(path.read_text()) if r["id"] == case_id)


@pytest.mark.parametrize(
    "platform,case_id",
    [
        ("ios", "ios-pbr"),
        ("iosxe", "iosxe-pbr-track"),
        ("iosxe", "iosxe-route-map-pbr"),
        ("nxos", "nxos-pbr-ipv4-next-hop"),
        ("nxos", "nxos-pbr-ipv6-next-hop"),
        ("iosxr", "iosxr-pbr-interface-route-policy"),
        ("eos", "eos-pbr-class-and-policy"),
        ("eos", "eos-pbr-ipv6-policy"),
        ("iosxe_sdwan", "iosxe-sdwan-l3-pbr"),
    ],
)
def test_reviewed_examples_replay_but_need_data_plane_evidence(platform, case_id):
    source = case(platform, case_id, "hardware" if platform == "iosxe_sdwan" else "research")
    data = parse(platform, source)
    native = translate(platform, data)
    assert normalized(parse(platform, native)) == normalized(data)
    report = check_device(platform, source, readback=native)
    assert report.candidate.round_trip and not report.passed_offline_checks
    assert "pbr-forwarding-review-required" in report.candidate.issues
    if platform == "iosxe_sdwan":
        assert "pbr-manager-delivery-review-required" in report.candidate.issues
        assert {i.code for i in report.candidate.unresolved} == {"pbr-route-map"}
    if platform == "nxos":
        assert {i.code for i in report.candidate.unresolved} == {"pbr-svi-feature"}
        assert not check_references(parse(platform, "feature interface-vlan\n" + source))
    if platform in {"eos", "iosxr"}:
        assert native.index("access-list") < native.index("class-map") < native.index("policy-map")
        if "service-policy" in source:
            assert native.index("policy-map") < native.index("service-policy")
        else:
            assert "service-policy" not in native
        with pytest.raises(ConfigError):
            parse(platform, source[source.index("class-map") :])


def test_multi_hop_order_and_reference_closure():
    full = TRACK + ACL + HOPS + ATTACH
    data = parse("iosxe", full)
    assert not check_references(data)
    assert {i.code for i in check_references(parse("iosxe", HOPS + ATTACH))} == {
        "pbr-acl",
        "pbr-track",
    }
    assert {i.code for i in check_references(parse("iosxe", ATTACH))} == {"pbr-route-map"}
    native = translate("iosxe", data)
    assert native.index("track 101 interface") < native.index("route-map WAN permit")
    assert (
        native.index("10 track 101")
        < native.index("20 track 102")
        < native.index("ip policy route-map")
    )
    changed = deepcopy(data)
    changed[ROOT]["routing-policy"]["route-map"][0]["statement"][0]["pbr"]["pbr-hop"].reverse()
    with pytest.raises(ConfigError):
        validate(changed)
    assert normalized(parse("iosxe", native)) == normalized(data)


@pytest.mark.parametrize(
    "bad",
    [
        MAP.replace("198.51.100.1", "2001:db8::1"),
        MAP.replace("198.51.100.1", "224.0.0.1"),
        MAP.replace("198.51.100.1", "0.0.0.0"),
        MAP.replace("198.51.100.1", "127.0.0.1"),
        MAP.replace("permit", "deny"),
        MAP.replace(" match ip address SOURCES\n", ""),
        MAP + " set local-preference 200\n",
        MAP + " match ip address OTHER\n",
        MAP + " set ip next-hop 198.51.100.2\n",
        MAP + " match ip address prefix-list OTHER\n",
        MAP + "route-map WAN permit 20\n set local-preference 200\n",
        HOPS.replace("20 track", "10 track"),
        HOPS.replace("20 track", "5 track"),
        HOPS.replace("track 102", "track 1001"),
        HOPS.replace("198.51.100.2", "198.51.100.1"),
        ATTACH + " ip policy route-map OTHER\n",
        ATTACH + " switchport mode access\n",
        ATTACH.replace("GigabitEthernet1", "Loopback1"),
        ATTACH + " switchport\n",
        ATTACH + "route-map WAN permit 10\n set local-preference 300\n",
    ],
)
def test_conflicting_forwarding_policies_fail_closed(bad):
    with pytest.raises(ConfigError):
        parse("iosxe", bad)


def test_replacement_and_retargeting_require_review():
    data = parse("iosxe", ACL + MAP + ATTACH)
    for change in [MAP.replace("100.1", "100.2"), ATTACH.replace("WAN", "BACKUP")]:
        with pytest.raises(ConfigError):
            merge(parse("iosxe", change), data)
    for platform in ("ios", "iosxe_sdwan", "nxos", "eos", "vyos", "sonic"):
        with pytest.raises(ConfigError):
            translate(platform, data)
    assert merge(data, data) == data


@pytest.mark.parametrize("family", ["ipv4", "ipv6"])
@pytest.mark.parametrize("table", ["1", "200", "main"])
def test_vyos_table_boundaries(family, table):
    source = case("vyos", f"vyos-policy-route-{family}-{table}")
    data = parse("vyos", source)
    assert normalized(parse("vyos", translate("vyos", data))) == normalized(data)
    assert {i.code for i in check_references(data)} == {"pbr-interface"}
    assert not check_references(
        parse("vyos", "set interfaces ethernet eth1 description INGRESS\n" + source)
    )
    with pytest.raises(ConfigError):
        parse("vyos", case("vyos", "vyos-policy-route"))


@pytest.mark.parametrize(
    "profile,case_id",
    [("iosxr", "iosxr-pbr-interface-route-policy"), ("eos", "eos-pbr-class-and-policy")],
)
def test_duplicate_classifier_match_is_not_silently_dropped(profile, case_id):
    source = case(profile, case_id)
    match = next(line for line in source.splitlines() if line.lstrip().startswith("match "))
    with pytest.raises(ConfigError):
        parse(profile, source.replace(match, match + "\n" + match))


def test_route_map_uses_group_after_its_vrf_and_tracking_sources():
    raw = (
        "vrf definition BLUE\n address-family ipv4\n exit-address-family\n!\n"
        "track 41 ip route 192.0.2.0/24 reachability\n ip vrf BLUE\n"
        "track 102 interface GigabitEthernet1 line-protocol\n"
        "track 101 list boolean and\n object 41\n object 102\n" + ACL + HOPS + ATTACH
    )
    model = parse("iosxe", raw)
    assert not check_references(model)
    rendered = translate("iosxe", model)
    expected = (
        "vrf definition BLUE",
        "track 41 ip route",
        "track 101 list",
        "route-map WAN permit",
        "ip policy route-map",
    )
    positions = [rendered.index(line) for line in expected]
    assert positions == sorted(positions)
