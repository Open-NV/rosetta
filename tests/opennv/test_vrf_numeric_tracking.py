"""A numeric object reference must never turn into a named endpoint tracker."""

import pytest

from opennv_rosetta import PLATFORMS, ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.references import check_references
from opennv_rosetta.render import normalized

CLASSIC = ("ios", "iosxe")
MANAGED = "iosxe_sdwan"
PROFILES = (*CLASSIC, MANAGED)
BASE = "ip route vrf 101 203.0.113.0 255.255.255.0 192.0.2.2"


def settings(profile, number):
    vrf = (
        "ip vrf 101\n rd 64512:101"
        if profile == "ios"
        else "vrf definition 101\n address-family ipv4\n exit-address-family"
    )
    attach = "ip vrf forwarding" if profile == "ios" else "vrf forwarding"
    return (
        f"{vrf}\n!\ninterface GigabitEthernet1\n {attach} 101\n"
        " ip address 192.0.2.1 255.255.255.252\n!\n"
        f"track {number} interface GigabitEthernet1 line-protocol\n"
    )


@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize("number", [1, 101, 500])
def test_router_and_managed_profiles_keep_numeric_identity(profile, number):
    route = f"{BASE} track {number}"
    native = settings(profile, number) + route + "\n"
    model = parse(profile, native)
    assert model[ROOT]["routing"]["vrf-static-route"] == [
        {
            "vrf": "101",
            "prefix": "203.0.113.0/24",
            "next-hop": "192.0.2.2",
            "track": number,
            "profile": profile,
        }
    ]
    assert not check_references(model)
    rendered = translate(profile, model)
    assert route in rendered.splitlines()
    assert "track name" not in rendered
    assert normalized(parse(profile, rendered)) == normalized(model)
    report = check_device(profile, native, readback=rendered)
    assert report.comparison in {"identical", "equivalent-model"}
    assert not report.passed_offline_checks
    assert "static-route-tracking-failover-review-required" in report.candidate.issues
    assert (
        "sdwan-numeric-tracking-manager-readback-review-required" in report.candidate.issues
    ) == (profile == MANAGED)
    fragment = parse(profile, route)
    assert {e.code for e in check_references(fragment)} == {
        "static-route-vrf",
        "vrf-static-route-track",
    }
    assert {e.code for e in check_references(fragment, implicit_vrfs=("101",))} == {
        "vrf-static-route-track"
    }
    for target in set(PLATFORMS) - {profile}:
        with pytest.raises(ConfigError):
            translate(target, fragment)


@pytest.mark.parametrize("profile", CLASSIC)
def test_distance_and_multiple_scoped_routes(profile):
    native = settings(profile, 101) + "\n".join(
        [
            BASE + " 5 track 101",
            BASE.replace("192.0.2.2", "198.51.100.2") + " 230",
            "ip route 203.0.113.0 255.255.255.0 192.0.2.2 200",
        ]
    )
    model = parse(profile, native)
    routes = model[ROOT]["routing"]
    assert routes["static-route"][0]["distance"] == 200
    assert [(r["distance"], r.get("track")) for r in routes["vrf-static-route"]] == [
        (5, 101),
        (230, None),
    ]
    assert not check_references(model)
    assert normalized(parse(profile, translate(profile, model))) == normalized(model)


@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize(
    "tail",
    [
        "track 0",
        "track 501",
        "track 1000",
        "track -1",
        "track 1 track 2",
        "track 2 10",
        "0 track 1",
        "256 track 3",
        "1 track ABC",
        "track name ABC",
    ],
)
def test_invalid_option_does_not_fall_back_to_plain_route(profile, tail):
    with pytest.raises(ConfigError):
        parse(profile, f"{BASE} {tail}")


@pytest.mark.parametrize("vrf", ["0", "512", "65531", "001", "VPN10"])
def test_numeric_managed_tracker_needs_a_service_vpn(vrf):
    with pytest.raises(ConfigError):
        parse(MANAGED, BASE.replace("vrf 101", "vrf " + vrf) + " track 4")


def test_named_and_numeric_managed_bindings_have_distinct_shapes():
    named = parse(MANAGED, BASE + " 10 track name CHECK")
    row = named[ROOT]["routing"]["vrf-static-route"][0]
    assert row["tracker"] == "CHECK" and "track" not in row
    assert {e.code for e in check_references(named, implicit_vrfs=("101",))} == {
        "static-route-endpoint-tracker"
    }
    with pytest.raises(ConfigError):
        parse(MANAGED, BASE + " 10 track 4")
    row["track"] = 4
    with pytest.raises(ConfigError):
        translate(MANAGED, named)


@pytest.mark.parametrize(
    "bad",
    [
        {"profile": "vyos"},
        {"tracker": "OTHER"},
        {"distance": 2},
        {"track": 501},
        {"next-hop": "Null0"},
        {"vrf": "512"},
    ],
)
def test_invalid_external_model_cannot_silently_lose_route_options(bad):
    model = parse(MANAGED, BASE + " track 4")
    model[ROOT]["routing"]["vrf-static-route"][0].update(bad)
    with pytest.raises(ConfigError):
        translate(MANAGED, model)


@pytest.mark.parametrize("profile", CLASSIC)
def test_extranet_probes_distinguish_source_and_route_vrf(profile):
    native = settings(profile, 101).split("track 101 ")[0]
    native += (
        "ip sla 77\n icmp-echo 192.0.2.2 source-interface GigabitEthernet1\n vrf 101\n!\n"
        "track 101 ip sla 77 reachability\n" + BASE + " track 101\n"
    )
    source = "probe-source-interface-vrf-review-required"
    route = "tracked-route-and-probe-vrf-review-required"
    matching = check_device(profile, native).candidate
    assert matching.round_trip and not matching.unresolved
    assert not {source, route}.intersection(matching.issues)
    # A global operation cannot infer the source VRF from a route that uses it.
    global_op = check_device(profile, native.replace(" vrf 101\n!", "\n!")).candidate
    assert {source, route} <= set(global_op.issues)
    global_route = check_device(profile, native.replace("ip route vrf 101 ", "ip route ")).candidate
    assert source not in global_route.issues
    assert route in global_route.issues


@pytest.mark.parametrize("profile", CLASSIC)
@pytest.mark.parametrize("tail", ["", " 250", " track 101", " 1 track 101"])
def test_global_next_hop_does_not_move_the_route_to_another_table(profile, tail):
    from opennv_rosetta.openconfig import to_openconfig

    base = settings(profile, 101)
    uplink = base.replace(" ip vrf forwarding 101\n", "").replace(" vrf forwarding 101\n", "")
    native = uplink + BASE + " global" + tail + "\n"
    model = parse(profile, native)
    (route,) = model[ROOT]["routing"]["vrf-static-route"]
    assert route["vrf"] == "101" and route["global"] is True
    assert route["profile"] == profile and route["next-hop"] == "192.0.2.2"
    assert route.get("track") == (101 if "track" in tail else None)
    assert route.get("distance") == {" 250": 250, " 1 track 101": 1}.get(tail)
    assert not check_references(model)
    rendered = translate(profile, model)
    assert BASE + " global" + tail + "\n" in rendered
    assert parse(profile, rendered) == model
    changed = native.replace(" global", "")
    result = check_device(profile, native, readback=changed)
    assert result.comparison == "different"
    if "track" in tail:
        warning = "tracked-route-and-interface-vrf-review-required"
        assert warning not in result.candidate.issues and warning in result.readback.issues
        assert warning in check_device(profile, base + BASE + " global" + tail).candidate.issues
    with pytest.raises(ConfigError):
        to_openconfig(parse(profile, BASE + " global" + tail), platform=profile)


@pytest.mark.parametrize("profile", CLASSIC)
@pytest.mark.parametrize(
    "tail",
    [
        "global global",
        "1 global",
        "global 0",
        "global 256",
        "global track 0",
        "global track 501",
        "global track 101 1",
        "global 1 track name X",
    ],
)
def test_ambiguous_or_invalid_global_qualifiers(profile, tail):
    with pytest.raises(ConfigError):
        parse(profile, BASE + " " + tail)


@pytest.mark.parametrize("suffix", ["global", "global 1", "global track 101"])
def test_no_managed_edge_global_lookup_by_inference(suffix):
    with pytest.raises(ConfigError):
        parse(MANAGED, BASE + " " + suffix)


@pytest.mark.parametrize(
    "bad",
    [
        {"global": False},
        {"global": 1},
        {"next-hop": "Null0"},
        {"profile": "iosxe_sdwan"},
        {"profile": "vyos"},
        {"prefix": "2001:db8:1::/64", "next-hop": "2001:db8::2"},
    ],
)
def test_invalid_structured_global_routes_are_rejected(bad):
    model = parse("iosxe", BASE + " global")
    model[ROOT]["routing"]["vrf-static-route"][0].update(bad)
    with pytest.raises(ConfigError):
        translate("iosxe", model)
