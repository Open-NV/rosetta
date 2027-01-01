"""Check the links, groups and consumers separately before checking failover settings."""

from copy import deepcopy

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, merge, parse, translate, validate
from opennv_rosetta.references import check_references
from opennv_rosetta.render import normalized

MANAGED = "iosxe_sdwan"
PLATFORMS = ("ios", "iosxe", MANAGED)
SOURCES = (
    "interface GigabitEthernet1\n description PRIMARY\n"
    "interface GigabitEthernet2\n description SECONDARY\n"
    "track 11 interface GigabitEthernet1 line-protocol\n"
    "track 12 interface GigabitEthernet2 ip routing\n"
)
AND = "track 100 list boolean and\n object 11\n object 12 not\n"
ROUTE = "ip route 203.0.113.0 255.255.255.0 192.0.2.2 track 100\n"
GROUP = (
    "interface GigabitEthernet3\n ip address 192.0.2.2 255.255.255.0\n"
    " vrrp 10 address-family ipv4\n  address 192.0.2.1 primary\n  priority 125\n"
)


def round_trip(platform, text):
    candidate = parse(platform, text)
    rendered = translate(platform, candidate)
    assert normalized(parse(platform, rendered)) == normalized(candidate)
    return candidate, rendered


@pytest.mark.parametrize("profile", PLATFORMS)
@pytest.mark.parametrize("operator", ("and", "or"))
def test_boolean_negation_and_track_identity(profile, operator):
    text = SOURCES + AND.replace(" and", " " + operator)
    candidate, rendered = round_trip(profile, text)
    assert not check_references(candidate)
    system = candidate[ROOT]["system"]["config"]
    assert system["track-list"] == [
        {
            "profile": profile,
            "id": 100,
            "mode": operator,
            "track-member": [{"id": 11}, {"id": 12, "negate": True}],
        }
    ]
    assert " object 11\n object 12 not\n" in rendered
    assert rendered.index("track 12 interface") < rendered.index("track 100 list")
    review = check_device(profile, text).candidate
    assert "tracking-list-failover-review-required" in review.issues
    assert ("sdwan-tracking-manager-preview-and-readback-required" in review.issues) == (
        profile == MANAGED
    )
    assert not review.passed
    for target in set(PLATFORMS + ("nxos", "sonic", "vyos", "eos", "iosxr")) - {profile}:
        with pytest.raises(ConfigError):
            translate(target, candidate)


@pytest.mark.parametrize("profile", PLATFORMS)
@pytest.mark.parametrize(
    "kind,members,up,down",
    [
        ("weight", " object 11 weight 255\n object 12 weight 1\n", 255, 254),
        ("percentage", " object 11\n object 12\n", 100, 0),
        ("weight", " object 11 weight 30\n object 12 weight 10\n", 35, 22),
        ("percentage", " object 11\n object 12\n", 1, 0),
    ],
)
def test_ranges_and_separate_thresholds(profile, kind, members, up, down):
    text = (
        SOURCES
        + f"track 100 list threshold {kind}\n{members} threshold {kind} up {up} down {down}\n"
    )
    model, rendered = round_trip(profile, text)
    row = model[ROOT]["system"]["config"]["track-list"][0]
    assert row["mode"] == kind and row["up"] == up and row["down"] == down
    assert f" threshold {kind} up {up} down {down}\n" in rendered
    assert not check_references(model)


@pytest.mark.parametrize("profile", PLATFORMS)
def test_omitted_defaults_and_unreachable_weight_remain_distinct(profile):
    head = SOURCES + "track 100 list threshold weight\n"
    text = head + " object 11\n object 12 weight 5\n"
    model, rendered = round_trip(profile, text)
    assert "up" not in model[ROOT]["system"]["config"]["track-list"][0]
    assert " object 11\n object 12 weight 5\n" in rendered
    assert {
        "tracking-list-threshold-unspecified",
        "tracking-list-member-weight-unspecified",
    } <= set(check_device(profile, text).candidate.issues)
    text = head + " object 11 weight 5\n object 12 weight 5\n threshold weight up 11\n"
    assert "tracking-list-up-threshold-unreachable" in check_device(profile, text).candidate.issues


@pytest.mark.parametrize("profile", PLATFORMS)
def test_ipv6_tracking_and_spaced_ethernet_name(profile):
    text = (
        "interface GigabitEthernet1/0/0\ntrack 1000 interface GigabitEthernet 1/0/0 ipv6 routing\n"
    )
    model, rendered = round_trip(profile, text)
    assert model[ROOT]["system"]["config"]["interface-track"] == [
        {"id": 1000, "interface": "GigabitEthernet1/0/0", "mode": "ipv6-routing"}
    ]
    assert "track 1000 interface GigabitEthernet1/0/0 ipv6 routing" in rendered
    assert not check_references(model)
    with pytest.raises(ConfigError):
        translate("nxos", model)


@pytest.mark.parametrize("profile", ("ios", "iosxe"))
def test_track_vs_interface_carrier_delay_and_notification(profile):
    raw = (
        "interface GigabitEthernet1\n carrier-delay msec 250\n"
        "track 1 interface GigabitEthernet1 line-protocol\n carrier-delay\n delay up 180 down 0\n"
        "track 7 list boolean or\n object 1\n delay down 7\n"
    )
    model, rendered = round_trip(profile, raw)
    device = model[ROOT]
    assert device["cisco-carrier"]["interface"][0]["timer"] == [
        {"direction": "both", "value": 250, "unit": "milliseconds"}
    ]
    track = device["system"]["config"]["interface-track"][0]
    assert track["carrier-delay"] is True and track["delay-up"] == 180 and track["delay-down"] == 0
    assert rendered.count("interface GigabitEthernet1\n") == 1
    assert " delay down 0 up 180\n" in rendered
    assert {
        "tracking-notification-timing-review-required",
        "carrier-delay-interface-and-platform-review-required",
    } <= set(check_device(profile, raw).candidate.issues)


@pytest.mark.parametrize("profile", ("ios", "iosxe"))
def test_ip_sla_must_precede_the_group_and_static_route(profile):
    probes = "ip sla 22\n icmp-echo 192.0.2.2 source-interface GigabitEthernet1\n frequency 10\n timeout 1000\ntrack 22 ip sla 22 reachability\n"
    raw = (
        SOURCES + "track 100 list boolean and\n object 90\n object 22\n"
        "track 90 list boolean or\n object 11\n object 12\n" + ROUTE + probes
    )
    model, rendered = round_trip(profile, raw)
    assert not check_references(model)
    assert rendered.index("track 22 ip sla") < rendered.index("track 100 list")
    assert (
        rendered.index("track 90 list") < rendered.index("track 100 list") < rendered.index(ROUTE)
    )
    assert "tracking-list-nesting-support-unverified" in check_device(profile, raw).candidate.issues


def test_vrf_mismatch_and_missing_links_survive_transitive_list_references():
    base = (
        "vrf definition 101\n address-family ipv4\n exit-address-family\n"
        "interface GigabitEthernet1\n vrf forwarding 101\n"
        "track 11 interface GigabitEthernet1 line-protocol\n"
        "track 12 interface GigabitEthernet2 ip routing\n"
        "track 90 list boolean or\n object 11\n object 12\n"
        "track 100 list boolean and\n object 90\n object 20\n"
    )
    review = check_device("iosxe", base + ROUTE).candidate
    assert {item.code for item in review.unresolved} == {"tracked-interface", "track-list-member"}
    assert "tracked-route-and-interface-vrf-review-required" in review.issues


@pytest.mark.parametrize("profile", ("iosxe", MANAGED))
@pytest.mark.parametrize("tail", ["", " decrement 45", " shutdown"])
def test_vrrp_client_uses_the_named_list_with_exact_action(profile, tail):
    raw = SOURCES + AND + GROUP + "  track 100" + tail + "\n"
    model, rendered = round_trip(profile, raw)
    group = model[ROOT]["interfaces"]["interface"][-1]["config"]["gateway-group"][0]
    action = "shutdown-track" if tail == " shutdown" else "priority-track"
    assert group[action] == [
        {"object": "100", **({"decrement": 45} if "decrement" in tail else {})}
    ]
    assert "  track 100" + tail + "\n" in rendered
    assert not check_references(model)
    missing = parse(profile, GROUP + "  track 100" + tail + "\n")
    assert {i.code for i in check_references(missing)} == {"gateway-track"}
    issues = check_device(profile, raw).candidate.issues
    assert ("vrrp-tracking-shutdown-review-required" in issues) == (tail == " shutdown")
    assert ("vrrp-default-track-decrement-unconfirmed" in issues) == (tail == "")


def test_managed_service_and_preference_increase_are_isolated_from_numeric_links():
    raw = (
        "track 1 service global\ntrack 2 service global\ntrack 100 list boolean or\n object 1\n object 2\n"
        + GROUP
        + "  track 100 decrement 10\n  tloc-change increase-preference 4294967295\n"
    )
    model, rendered = round_trip(MANAGED, raw)
    assert "  tloc-change increase-preference 4294967295\n" in rendered
    assert model[ROOT]["system"]["config"]["service-track"] == [1, 2]
    assert not check_references(model)
    assert (
        "sdwan-vrrp-tloc-preference-and-site-policy-review-required"
        in check_device(MANAGED, raw).candidate.issues
    )
    for other in ("ios", "iosxe", "nxos", "eos", "sonic"):
        with pytest.raises(ConfigError):
            translate(other, model)
    with pytest.raises(ConfigError):
        parse(
            MANAGED,
            raw
            + GROUP.replace("GigabitEthernet3", "GigabitEthernet4").replace("vrrp 10", "vrrp 11")
            + "  tloc-change increase-preference 1\n",
        )


def test_managed_list_size_limit():
    raw = "track 200 list boolean or\n" + "".join(f" object {n}\n" for n in range(1, 17))
    round_trip(MANAGED, raw)
    with pytest.raises(ConfigError):
        parse(MANAGED, raw + " object 17\n")


@pytest.mark.parametrize(
    "bad",
    [
        "track 0 interface GigabitEthernet1 line-protocol",
        "track 1001 interface GigabitEthernet1 line-protocol",
        "track 1 interface GigabitEthernet1 line-protocol\n delay up 181",
        "track 1 interface GigabitEthernet1 line-protocol\n delay up 3 up 5",
        "track 1 interface GigabitEthernet1 line-protocol\n delay up 3\n delay down 5",
        "track 1 interface GigabitEthernet1 line-protocol\n carrier-delay 100",
        "track 1 list boolean and",
        "track 1 list boolean or\n object 1",
        "track 1 list boolean or\n object 2\ntrack 2 list boolean and\n object 1",
        "track 1 list boolean or\n object 2\n object 2 not",
        "track 1 list boolean and\n object 2 weight 5",
        "track 1 list boolean or\n object 2\n threshold weight up 5",
        "track 1 list threshold percentage\n object 2 not",
        "track 1 list threshold weight\n object 2 weight 0",
        "track 1 list threshold weight\n object 2 weight 256",
        "track 1 list threshold weight\n object 2\n threshold percentage up 1",
        "track 1 list threshold weight\n object 2\n threshold weight up 1 down 1",
        "track 1 list threshold percentage\n object 2\n threshold percentage up 101",
        "track 1 list threshold percentage\n object 2\n threshold percentage up 75 down 76",
        "track 1 list boolean or\n object 2\n carrier-delay",
        "track 1 list boolean and\n object 2\ntrack 1 ip sla 33 reachability",
        "track 1 interface GigabitEthernet1 line-protocol\ntrack 1 list boolean and\n object 2",
        "track 1 list boolean or\n object 2\n  object 3",
        "track 1 list boolean or\n object " + "9" * 5000,
        "object 2",
        "track 1 service global",
        GROUP + "  track 1 shutdown\n  track 1 decrement 10",
        GROUP + "  track 1001 shutdown",
        GROUP + "  tloc-change increase-preference 1",
    ],
)
def test_reject_unknown_or_conflicting_cli(bad):
    with pytest.raises(ConfigError):
        parse("iosxe", bad + "\n")


@pytest.mark.parametrize(
    "bad",
    [
        SOURCES + " carrier-delay\n",
        AND + " delay up 5\n",
        GROUP + "  tloc-change increase-preference 0\n",
        GROUP + "  tloc-change increase-preference 4294967296\n",
        "track 1 service global\ntrack 1 interface GigabitEthernet1 line-protocol\n",
    ],
)
def test_reject_unknown_managed_cli(bad):
    with pytest.raises(ConfigError):
        parse(MANAGED, bad)


def test_direct_candidates_must_obey_the_same_rules_and_merge_stays_atomic():
    model = parse("iosxe", SOURCES + AND)
    for invalid in [
        {"up": 50},
        {"delay-up": True},
        {"mode": "weight"},
        {"track-member": []},
        {"track-member": [{"id": 11, "weight": 12}]},
        {"profile": "nxos"},
    ]:
        copy = deepcopy(model)
        copy[ROOT]["system"]["config"]["track-list"][0].update(invalid)
        with pytest.raises(ConfigError):
            validate(copy)
    with pytest.raises(ConfigError):
        merge(model, parse("iosxe", SOURCES + AND.replace("and", "or")))


@pytest.mark.parametrize("profile", ("ios", "iosxe"))
@pytest.mark.parametrize("mode", ["", " state", " reachability"])
def test_probe_sources_precede_dependent_lists(profile, mode):
    raw = (
        "ip sla 41\n icmp-echo 192.0.2.2\n frequency 10\n timeout 1000\n"
        "ip sla schedule 41 life forever start-time now\n"
        f"track 17 ip sla 41{mode}\n delay up 12 down 5\n"
        "track 100 list boolean or\n object 17\n" + ROUTE
    )
    model, rendered = round_trip(profile, raw)
    assert not check_references(model)
    assert rendered.index(f"track 17 ip sla 41{mode}\n delay down 5 up 12") < rendered.index(
        "track 100 list"
    )
    assert (
        "tracking-sla-default-mode-unconfirmed" in check_device(profile, raw).candidate.issues
    ) == (not mode)
    assert model[ROOT]["active-probes"]["track"] == [
        {
            "id": 17,
            "operation-id": 41,
            "delay-up": 12,
            "delay-down": 5,
            **({"mode": mode.strip()} if mode else {}),
        }
    ]


@pytest.mark.parametrize("profile", ("ios", "iosxe"))
@pytest.mark.parametrize(("family", "prefix"), [("ip", "192.0.2.0/24"), ("ipv6", "2001:db8::/48")])
def test_prefix_tracks_use_their_own_vrf(profile, family, prefix):
    head = f"track 11 {family} route {prefix} "
    raw = (
        head
        + "metric threshold\n"
        + f" {family} vrf BLUE\n threshold metric down 255 up 0\n delay up 10\n"
        "track 100 list boolean or\n object 11\n" + ROUTE
    )
    model, rendered = round_trip(profile, raw)
    assert {i.code for i in check_references(model)} == {"tracked-prefix-vrf"}
    assert (
        "tracked-route-and-prefix-vrf-review-required"
        in check_device(profile, raw).candidate.issues
    )
    assert " threshold metric up 0 down 255\n" in rendered
    row = model[ROOT]["system"]["config"]["route-track"][0]
    assert row == {
        "id": 11,
        "profile": profile,
        "prefix": prefix,
        "vrf": "BLUE",
        "mode": "metric-threshold",
        "metric-up": 0,
        "metric-down": 255,
        "delay-up": 10,
    }
    for other in ("nxos", MANAGED, "eos"):
        with pytest.raises(ConfigError):
            translate(other, model)
    plain = head + "reachability\n delay down 0\n"
    model, rendered = round_trip(profile, plain)
    assert not check_references(model)
    assert "metric" not in rendered
    assert (
        "tracking-route-resolution-and-metric-review-required"
        in check_device(profile, plain).candidate.issues
    )


@pytest.mark.parametrize(
    "bad",
    [
        "track 1 ip route 192.0.2.1/24 reachability",
        "track 1 ipv6 route 192.0.2.0/24 reachability",
        "track 1 ip route 192.0.2.0/24 reachability\n ipv6 vrf BLUE",
        "track 1 ip route 192.0.2.0/24 reachability\n threshold metric up 2",
        "track 1 ip route 192.0.2.0/24 metric threshold\n threshold metric up 3 down 3",
        "track 1 ip route 192.0.2.0/24 metric threshold\n threshold metric down 256",
        "track 1 ip route 192.0.2.0/24 metric threshold\n threshold metric up 1 up 2",
        "track 1 ip route 192.0.2.0/24 reachability\ntrack 1 ip sla 3 state",
        "track 1 ip sla 41 state\n delay up 181",
        "track 1 ip sla 41 state\n object 12",
        "track 1 ip sla 41 state\n carrier-delay",
        "track 1 ip sla 41 state\n delay up 2 down 1\n delay up 5",
    ],
)
def test_malformed_route_and_probe_sources(bad):
    with pytest.raises(ConfigError):
        parse("iosxe", bad + "\n")


@pytest.mark.parametrize(
    ("profile", "vrf"),
    [
        ("ios", "ip vrf BLUE\n rd 65001:7\n"),
        ("iosxe", "vrf definition BLUE\n address-family ipv4\n exit-address-family\n"),
    ],
)
def test_declared_vrf_precedes_its_route_tracker(profile, vrf):
    raw = vrf + "!\ntrack 1 ip route 192.0.2.0/24 reachability\n ip vrf BLUE\n"
    model, rendered = round_trip(profile, raw)
    assert rendered.index(vrf.splitlines()[0]) < rendered.index("track 1 ip route")
    assert not check_references(model)


def test_managed_gateway_needs_a_service_vpn_and_suitable_uplink():
    raw = SOURCES + AND + GROUP + "  track 100 shutdown\n"
    flag = "sdwan-vrrp-service-vpn-unconfirmed"
    assert flag in check_device(MANAGED, raw).candidate.issues
    bound = "vrf definition 101\n address-family ipv4\n exit-address-family\n!\n" + raw.replace(
        "GigabitEthernet3\n", "GigabitEthernet3\n vrf forwarding 101\n"
    )
    assert flag not in check_device(MANAGED, bound).candidate.issues
    subinterface = bound.replace("GigabitEthernet1", "GigabitEthernet1.77")
    assert (
        "sdwan-tracking-physical-uplink-or-tunnel-review-required"
        in check_device(MANAGED, subinterface).candidate.issues
    )
