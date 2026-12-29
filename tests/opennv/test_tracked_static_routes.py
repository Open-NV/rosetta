import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.references import check_references
from opennv_rosetta.render import normalized

ROUTE = "ip route 203.0.113.0 255.255.255.0 192.0.2.2 1 track 101"


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_tracked_static_route_and_backup_with_distance_round_trip(profile):
    native = (
        "hostname ROSETTA-C8000V\n!\n"
        "interface GigabitEthernet1\n description LAB-TRACK-PRIMARY-ETHERNET\n"
        " ip address 192.0.2.1 255.255.255.252\n no shutdown\n"
        "!\n"
        "interface GigabitEthernet2\n description LAB-TRACK-BACKUP-ETHERNET\n"
        " ip address 198.51.100.1 255.255.255.252\n no shutdown\n"
        "!\n"
        + ROUTE
        + "\n"
        + "ip route 203.0.113.0 255.255.255.0 198.51.100.2 250\n"
        + "!\n"
        + "ip sla 101\n icmp-echo 192.0.2.2 source-interface GigabitEthernet1\n"
        + " frequency 10\n timeout 1000\n"
        + "!\ntrack 101 ip sla 101 reachability\n"
    )
    candidate = parse(profile, native)
    rows = candidate[ROOT]["routing"]["static-route"]
    assert rows == [
        {
            "prefix": "203.0.113.0/24",
            "next-hop": "192.0.2.2",
            "profile": profile,
            "distance": 1,
            "track": 101,
        },
        {
            "prefix": "203.0.113.0/24",
            "next-hop": "198.51.100.2",
            "profile": profile,
            "distance": 250,
        },
    ]
    rendered = translate(profile, candidate)
    assert ROUTE in rendered
    assert "ip route 203.0.113.0 255.255.255.0 198.51.100.2 250" in rendered
    assert normalized(parse(profile, rendered)) == normalized(candidate)
    assert not check_references(candidate)


def test_route_track_requires_a_defined_probe_track_object():
    candidate = parse("iosxe", ROUTE)
    assert {issue.code for issue in check_references(candidate)} == {"static-route-track"}
    with pytest.raises(ConfigError):
        # Closed-world device validation is deliberately separate from parsing.
        from opennv_rosetta.references import require_resolved

        require_resolved(candidate)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "native",
    [
        "ip route 203.0.113.0 255.255.255.0 192.0.2.2 0 track 101",
        "ip route 203.0.113.0 255.255.255.0 192.0.2.2 256 track 101",
        "ip route 203.0.113.0 255.255.255.0 192.0.2.2 track nope",
        "ip route 203.0.113.0 255.255.255.0 192.0.2.2 10 track 101 track 102",
    ],
)
def test_malformed_or_out_of_range_tracked_route_fails(profile, native):
    with pytest.raises(ConfigError):
        parse(profile, native)


def test_duplicate_route_key_is_rejected():
    with pytest.raises(ConfigError):
        parse("iosxe", ROUTE + "\n" + ROUTE)


def test_tracked_static_routes_cannot_render_to_another_profile():
    candidate = parse("ios", ROUTE)
    for target in ("iosxe", "eos", "nxos", "vyos"):
        with pytest.raises(ConfigError):
            translate(target, candidate)


@pytest.mark.parametrize(
    "profile,native",
    [
        ("eos", ROUTE),
        ("nxos", ROUTE),
        ("iosxe_sdwan", ROUTE),
    ],
)
def test_tracked_static_route_syntax_is_not_inferred_on_other_profiles(profile, native):
    with pytest.raises(ConfigError):
        parse(profile, native)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize("track", [0, 1, 500, 501, 1000, 1001, 2147483647])
def test_static_route_reference_has_a_narrower_range_than_the_sla_object(profile, track):
    # The independent SLA operation number can exceed the tracking object limit.
    route = f"ip route 203.0.113.0 255.255.255.0 192.0.2.2 track {track}\n"
    obj = f"track {track} ip sla 1200 reachability\n"
    for text, limit in ((route, 500), (obj, 1000)):
        if 1 <= track <= limit:
            model = parse(profile, text)
            assert parse(profile, translate(profile, model)) == model
        else:
            with pytest.raises(ConfigError):
                parse(profile, text)


def test_route_profile_without_options_would_be_lost_on_reparse():
    model = parse("iosxe", ROUTE)
    route = model[ROOT]["routing"]["static-route"][0]
    del route["distance"], route["track"]
    with pytest.raises(ConfigError):
        translate("iosxe", model)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize("mode", ["line-protocol", "ip routing"])
def test_tracking_source_can_be_an_ethernet_interface_but_must_be_unique(profile, mode):
    source = (
        "interface GigabitEthernet1\n ip address 192.0.2.1 255.255.255.252\n!\n"
        f"track 101 interface GigabitEthernet1 {mode}\n"
    )
    model = parse(profile, source + ROUTE)
    assert not check_references(model)
    assert parse(profile, translate(profile, model)) == model
    with pytest.raises(ConfigError, match="multiple sources"):
        parse(profile, source + ROUTE + "\ntrack 101 ip sla 77 reachability\n")


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_resolved_local_tracker_still_needs_a_failover_test(profile):
    from opennv_rosetta import check_device

    cfg = (
        "interface GigabitEthernet1\n ip address 192.0.2.1 255.255.255.252\n!\n"
        "track 101 interface GigabitEthernet1 line-protocol\n" + ROUTE
    )
    check = check_device(profile, cfg, readback=cfg)
    assert check.comparison == "identical"
    assert check.candidate.round_trip and not check.candidate.unresolved
    assert "static-route-tracking-failover-review-required" in check.candidate.issues
    assert not check.passed_offline_checks
