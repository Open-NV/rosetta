"""Portable keys, VyOS-only settings, active path conflicts and route-table isolation."""

from copy import deepcopy
from itertools import permutations

import pytest

from opennv_rosetta import (
    PLATFORMS,
    ROOT,
    ConfigError,
    check_device,
    merge,
    parse,
    translate,
    validate,
)
from opennv_rosetta.references import check_references
from opennv_rosetta.vyos_paths import require_valid

NET = "198.51.100.0/24"
V4 = "set protocols static route " + NET + " "
V6 = "set protocols static route6 2001:db8:21::/64 "
HOP = V4 + "next-hop 192.0.2.1"
BACK = V4 + "next-hop 192.0.2.3"
IP6 = V6 + "next-hop 2001:db8:1::1"
SCOPE = "set vrf name GREEN "


def scoped(line):
    return SCOPE + line.removeprefix("set ")


def read(*commands):
    text = "\n".join(commands) + "\n"
    require_valid(text)
    model = parse("vyos", text)
    native = translate("vyos", model)
    require_valid(native)
    assert parse("vyos", native) == model
    return model


def paths(model, key="static-route"):
    return model[ROOT]["routing"][key]


@pytest.mark.parametrize(
    "order",
    list(
        permutations(
            [
                "distance 12",
                "bfd profile UPLINK",
                "bfd multi-hop source-address 192.0.2.2",
                "interface eth0",
            ]
        )
    ),
)
def test_siblings_are_order_independent_and_preserve_gateway_ownership(order):
    rows = [HOP + " " + tail for tail in order]
    rows.insert(1, BACK + " distance 200")
    rows.insert(3, scoped(HOP) + " distance 99")
    data = read(*rows)
    first, second = paths(data)
    assert first == {
        "prefix": NET,
        "next-hop": "192.0.2.1",
        "profile": "vyos",
        "distance": 12,
        "vyos-options": {
            "bfd": {"profile-name": "UPLINK", "multi-hop-source": "192.0.2.2"},
            "interface": "eth0",
        },
    }
    assert second == {"prefix": NET, "next-hop": "192.0.2.3", "profile": "vyos", "distance": 200}
    assert paths(data, "vrf-static-route") == [
        {"vrf": "GREEN", "prefix": NET, "next-hop": "192.0.2.1", "profile": "vyos", "distance": 99}
    ]
    assert sorted(translate("vyos", data).splitlines()) == sorted(rows)


def test_bare_activation_distance_and_missing_are_distinct():
    simple = read(HOP)
    assert paths(simple) == [{"prefix": NET, "next-hop": "192.0.2.1"}]
    track = read(HOP + " bfd")
    assert paths(track)[0]["vyos-options"] == {"bfd": {}}
    distance = read(HOP + " distance 1")
    assert len({translate("vyos", m) for m in (simple, track, distance)}) == 3
    assert merge(track, simple) == track
    assert merge(distance, track) == read(HOP + " distance 1", HOP + " bfd")
    profiled = read(HOP + " bfd profile UPLINK")
    for old, new in ((track, profiled), (profiled, track)):
        with pytest.raises(ConfigError, match="Review BFD"):
            merge(new, old)
    assert merge(distance, profiled) == read(HOP + " distance 1", HOP + " bfd profile UPLINK")


@pytest.mark.parametrize("target", sorted(set(PLATFORMS) - {"vyos"}))
@pytest.mark.parametrize(
    "native",
    [
        HOP + " distance 8",
        IP6 + " bfd",
        scoped(IP6) + " disable",
        scoped(V4) + "reject",
        V4 + "interface eth0",
    ],
)
def test_nonportable_options_require_source_profile(native, target):
    with pytest.raises(ConfigError):
        translate(target, read(native))


@pytest.mark.parametrize(
    "text",
    [
        HOP + " distance 0",
        HOP + " distance 256",
        HOP + " distance -1",
        HOP + " distance 02",
        HOP + " distance 1.0",
        HOP + " distance 4 bfd",
        HOP + " disable distance 4",
        HOP + " interface eth0.4095",
        HOP + " interface eth000",
        HOP + " interface serial1",
        HOP + " vrf eth0",
        HOP + " vrf 1234",
        HOP + " vrf LONGVRF0123456789",
        HOP + " bfd multi-hop",
        IP6 + " bfd multi-hop source-address 192.0.2.3",
        HOP + " bfd multi-hop source-address 2001:db8::1",
        HOP + " bfd multi-hop source-address 0.0.0.0",
        HOP + " bfd profile",
        HOP + " bfd profile bad/name",
        HOP + " bfd profile x extra",
        HOP + " tag 9",
        V4 + "blackhole tag 0",
        V4 + "reject tag 4294967296",
        V4 + "reject bfd",
        V4 + "blackhole interface eth0",
        V4 + "next-hop 2001:db8::1 distance 1",
        V6 + "next-hop 192.0.2.3",
        V4 + "interface eth0 distance 50 disable",
        V4 + "interface eth0 bfd",
        V4 + "interface eth0.4095",
        HOP + "\n" + HOP,
        HOP + " distance 1\n" + HOP + " distance 2",
        HOP + " bfd\n" + HOP + " bfd profile UP",
        HOP + " bfd profile UP\n" + HOP + " bfd",
        HOP + " bfd profile A\n" + HOP + " bfd profile B",
        IP6 + " disable\n" + IP6.replace("::1", "::01") + " disable",
        V4 + "blackhole\n" + V4 + "blackhole tag 87",
        HOP + " bfd\n" + HOP,
        V4 + "interface eth0\n" + V4 + "interface eth0 distance 4",
        V4 + "interface eth0 disable\n" + V4 + "interface eth0 disable",
        V4 + "next-hop 224.0.0.2 bfd",
        V4 + "next-hop 127.0.0.1 bfd",
    ],
)
def test_unsupported_incomplete_and_duplicate_settings_are_rejected(text):
    with pytest.raises(ConfigError):
        parse("vyos", text + "\n")


@pytest.mark.parametrize("route", [HOP, V4 + "interface eth0", IP6, V6 + "interface eth0"])
@pytest.mark.parametrize("scope", [lambda x: x, scoped])
def test_discard_conflicts_are_per_table_and_ignore_explicitly_disabled_paths(route, scope):
    base = V4 if route.startswith(V4) else V6
    reject, black = base + "reject", base + "blackhole"
    for options in (
        (black, reject + " distance 250"),
        (route, reject + " distance 1"),
        (route + " distance 200", black + " distance 200"),
    ):
        with pytest.raises(ConfigError):
            parse("vyos", "\n".join(map(scope, options)) + "\n")
    read(scope(black + " disable"), scope(reject + " distance 2"), scope(route))
    read(scope(route + " disable"), scope(black))
    read(scope(route), scope(black + " distance 250"))
    read(route, scoped(black))


def test_vrf_and_gateway_dependencies_resolve_in_independent_scopes():
    data = read(
        scoped(HOP) + " vrf RED",
        scoped(HOP) + " interface eth0",
        scoped(HOP) + " bfd profile DIRECT",
    )
    assert {r.code for r in check_references(data)} == {
        "static-route-vrf",
        "vrf-static-route-next-hop-vrf",
        "vrf-static-route-interface",
        "vrf-static-route-bfd-profile",
    }
    context = read(
        "set vrf name GREEN table 101",
        "set vrf name RED table 102",
        "set interfaces ethernet eth0 address 192.0.2.2/29",
        "set protocols bfd profile DIRECT interval multiplier 4",
    )
    assert not check_references(merge(data, context))
    assert not check_references(read(HOP + " vrf default"))
    assert {r.code for r in check_references(read(scoped(V6) + "interface eth0 vrf RED"))} == {
        "vyos-interface-route-vrf",
        "vyos-interface-route-next-hop-vrf",
        "vyos-interface-route-interface",
    }


def test_readback_drift_and_keyed_overlay():
    source = HOP + " bfd profile DIRECT\n" + BACK + " distance 200\n"
    for changed in (
        source.replace("200", "201"),
        source.replace("DIRECT", "LOCAL"),
        source.replace(" bfd profile DIRECT", ""),
        source.replace("192.0.2.3", "192.0.2.4"),
    ):
        assert check_device("vyos", source, readback=changed).comparison == "different"
    base = parse("vyos", source)
    assert merge(read(BACK + " distance 254"), base) == parse("vyos", source.replace("200", "254"))
    assert merge(base, base) == base
    with pytest.raises(ConfigError):
        merge(read(V4 + "blackhole"), base)


@pytest.mark.parametrize(
    "changes",
    [
        {"profile": "eos"},
        {"profile": "iosxe"},
        {"track-bfd": True},
        {"exit-interface": "Ethernet1"},
        {"outgoing-interface": "eth1"},
        {"sonic-options": {"bfd": True}},
        {"track": 1},
        {"distance": True},
        {"distance": 256},
        {"vyos-options": {}},
        {"vyos-options": {"bfd": {"unexpected": "ignored"}}},
        {"vyos-options": {"bfd": []}},
        {"vyos-options": {"tag": 1}},
        {"vyos-options": {"disabled": False}},
        {"vyos-options": {"bfd": {"multi-hop-source": "2001:db8::1"}}},
        {"vyos-options": {"bfd": {"profile-name": "bad/name"}}},
        {"vyos-options": {"interface": "eth0.4095"}},
    ],
)
def test_model_injection_cannot_bypass_profile_or_option_validation(changes):
    candidate = deepcopy(read(HOP + " bfd"))
    paths(candidate)[0].update(changes)
    with pytest.raises(ConfigError):
        validate(candidate)


def test_flag_disabled_and_multihop_while_retaining_values():
    text = IP6 + " bfd multi-hop source-address 2001:db8:1::2\n" + BACK + " distance 255\n"
    check = check_device("vyos", text)
    assert check.candidate.round_trip and not check.passed_offline_checks
    assert {
        "vyos-static-bfd-multihop-source-review-required",
        "vyos-static-path-disabled-review-required",
    } <= set(check.candidate.issues)
    assert paths(parse("vyos", text))[1]["distance"] == 255
