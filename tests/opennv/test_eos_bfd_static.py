"""Profile and scope checks for static IPv4 BFD and floating routes on EOS."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate
from opennv_rosetta.bfd import render
from opennv_rosetta.render import normalized

FIXTURES = Path(__file__).parents[2] / "fixtures"
EXAMPLES = {x["id"]: x["native"] for x in json.loads((FIXTURES / "research/eos.json").read_text())}
PEER = " bfd static neighbor 192.0.2.1\n"
HEADER = "interface Ethernet2\n no switchport\n"
ROUTE = "ip route 198.51.100.0/24 192.0.2.3"


@pytest.mark.parametrize("distance", [1, 2, 25, 200, 254, 255])
@pytest.mark.parametrize("prefix", ["0.0.0.0/0", "198.51.100.0/24", "198.51.100.255/32"])
def test_explicit_distance_keeps_source_and_value(distance, prefix):
    native = f"ip route {prefix} 192.0.2.3 {distance}\n"
    model = parse("eos", native)
    assert model[ROOT]["routing"]["static-route"] == [
        {"prefix": prefix, "next-hop": "192.0.2.3", "distance": distance, "profile": "eos"}
    ]
    assert translate("eos", model) == native
    assert (
        check_device("eos", native, readback=native.rsplit(" ", 1)[0] + "\n").comparison
        == "different"
    )


@pytest.mark.parametrize(
    "value", ["0", "-1", "256", "1.5", "1 track 2", "1 name UPLINK", "200 250", "1e2"]
)
def test_invalid_route_syntax(value):
    with pytest.raises(ConfigError):
        parse("eos", ROUTE + " " + value + "\n")


@pytest.mark.parametrize(
    "patch",
    [
        {"distance": 0},
        {"distance": 256},
        {"distance": True},
        {"distance": "25"},
        {"distance": 25.5},
        {"profile": "nxos"},
        {"exit-interface": "Ethernet2"},
        {"track": 100},
        {"outgoing-interface": "Ethernet2"},
        {"next-hop": "224.0.0.1"},
        {"next-hop": "0.0.0.0"},
        {"next-hop": "127.0.0.1"},
        {"next-hop": "Null0"},
        {"prefix": "2001:db8::/64", "next-hop": "2001:db8::1"},
    ],
)
def test_illegal_typed_combinations(patch):
    model = parse("eos", ROUTE + " 25\n")
    model[ROOT]["routing"]["static-route"][0].update(patch)
    with pytest.raises(ConfigError):
        validate(model)


@pytest.mark.parametrize(
    "profile", ["ios", "iosxe", "iosxe_sdwan", "nxos", "iosxr", "sonic", "vyos"]
)
@pytest.mark.parametrize("native", [HEADER + PEER, ROUTE + " 200\n"])
def test_source_profile_is_mandatory(profile, native):
    with pytest.raises(ConfigError):
        translate(profile, parse("eos", native))


@pytest.mark.parametrize(
    "line",
    [
        PEER,
        HEADER + PEER + PEER,
        HEADER + PEER.replace(".1\n", ".1 multihop\n"),
        HEADER + PEER.replace("192.0.2.1", "2001:db8::1"),
        HEADER + PEER.replace("192.0.2.1", "0.0.0.0"),
        HEADER + PEER.replace("192.0.2.1", "127.0.0.1"),
        HEADER + PEER.replace("192.0.2.1", "224.0.0.1"),
        HEADER + " bfd echo\n" + PEER,
        HEADER.replace("no switchport", "switchport") + PEER,
        HEADER.replace("Ethernet2", "Loopback2") + PEER,
        HEADER.replace("Ethernet2", "GigabitEthernet2") + PEER,
        HEADER.replace("Ethernet2", "Port-Channel2") + PEER,
        HEADER + " vrf LAB\n" + PEER,
        "ip route static bfd Ethernet2 192.0.2.1\n",
    ],
)
def test_reject_other_binding_scopes_and_invalid_peers(line):
    with pytest.raises(ConfigError):
        parse("eos", line)


def test_config_order_and_peer_association():
    native = EXAMPLES["eos-bfd-static-shared-link"]
    model = parse("eos", native)
    routing = model[ROOT]["routing"]
    assert routing["bfd"]["setting"][0]["static-neighbor"] == ["192.0.2.1", "192.0.2.3"]
    assert render("eos", routing["bfd"])[-2:] == [PEER.rstrip(), " bfd static neighbor 192.0.2.3"]
    assert "distance" not in routing["static-route"][0]
    assert routing["static-route"][1]["distance"] == 200
    assert normalized(parse("eos", translate("eos", model))) == normalized(model)
    assert "ip route static bfd" not in translate("eos", model)


@pytest.mark.parametrize(
    "change",
    [
        lambda s: s.replace(PEER, ""),
        lambda s: s.replace("192.0.2.3 200", "192.0.2.3 201"),
        lambda s: s.replace("192.0.2.3 200", "192.0.2.3"),
        lambda s: s.replace("neighbor 192.0.2.1", "neighbor 192.0.2.4"),
    ],
)
def test_detect_failover_configuration_drift(change):
    native = EXAMPLES["eos-bfd-static-ethernet-request"]
    check = check_device("eos", native, readback=change(native))
    assert check.comparison == "different"
    assert "bfd-static-peer-and-matching-route-review-required" in check.candidate.issues


@pytest.mark.parametrize(
    "name,expect",
    [
        ("ethernet-request", [False, False, False]),
        ("partial-tracking", [False, True, False]),
        ("tracked-request", [True, True, False]),
        ("tracked-two-links", [True, True]),
    ],
)
def test_exact_per_path_tracking_and_review(name, expect):
    native = EXAMPLES["eos-bfd-static-" + name]
    candidate = parse("eos", native)
    routes = candidate[ROOT]["routing"]["static-route"]
    assert [route.get("track-bfd", False) for route in routes] == expect
    assert not any("track-bfd" in row and not row["track-bfd"] for row in routes)
    assert parse("eos", translate("eos", candidate)) == candidate
    issues = check_device("eos", native).candidate.issues
    assert ("eos-static-route-matching-bfd-peer-without-tracking" in issues) == (not expect[0])
    assert ("eos-static-bfd-session-and-route-failover-review-required" in issues) == any(expect)


@pytest.mark.parametrize("distance", ["", " 1", " 25", " 200", " 255"])
def test_tracking_without_declared_peer_is_not_silently_dropped(distance):
    native = ROUTE + distance + " track bfd\n"
    model = parse("eos", native)
    assert translate("eos", model) == ROUTE + " track bfd" + distance + "\n"
    assert check_device("eos", native, readback=ROUTE + distance + "\n").comparison == "different"
    assert check_device("eos", native).candidate.issues == (
        "eos-static-bfd-session-and-route-failover-review-required",
    )


@pytest.mark.parametrize(
    "patch",
    [
        {"track-bfd": False},
        {"track-bfd": 1},
        {"track-bfd": "true"},
        {"profile": "iosxe"},
        {"profile": "ios"},
        {"track": 1},
        {"exit-interface": "Ethernet2"},
    ],
)
def test_numeric_tracking_is_distinct_from_bfd(patch):
    model = parse("eos", ROUTE + " 25 track bfd\n")
    model[ROOT]["routing"]["static-route"][0].update(patch)
    with pytest.raises(ConfigError):
        validate(model)


@pytest.mark.parametrize(
    "suffix",
    [
        "bfd",
        "track",
        "track 2",
        "track bfd 20 25",
        "25 track bfd 25",
        "track bfd 256",
        "track bfd 0",
        "track bfd track bfd",
        "25 track bfd passive",
    ],
)
def test_invalid_tracking_forms(suffix):
    with pytest.raises(ConfigError):
        parse("eos", ROUTE + " " + suffix + "\n")


def test_every_distance_is_independent_of_tracking_position():
    for n in range(1, 256):
        requested = f"{ROUTE} {n} track bfd\n"
        observed = f"{ROUTE} track bfd {n}\n"
        before = parse("eos", requested)
        after = parse("eos", observed)
        assert before == after
        assert after[ROOT]["routing"]["static-route"] == [
            {
                "prefix": "198.51.100.0/24",
                "next-hop": "192.0.2.3",
                "profile": "eos",
                "track-bfd": True,
                "distance": n,
            }
        ]
        assert translate("eos", before) == observed


@pytest.mark.parametrize(
    "native",
    [
        "ip route vrf LAB 198.51.100.0/24 192.0.2.1 track bfd\n",
        "ipv6 route 2001:db8:1::/64 2001:db8::1 track bfd\n",
        "ip route 198.51.100.0/24 Null0 track bfd\n",
        "ip route 198.51.100.0/24 Ethernet2 192.0.2.1 track bfd\n",
    ],
)
def test_unsupported_eos_tracking_context_is_not_reinterpreted(native):
    with pytest.raises(ConfigError):
        parse("eos", native)
