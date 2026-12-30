"""Regression checks for BFD settings that precede or follow a static route."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate

FIXTURES = Path(__file__).parents[2] / "fixtures"
ROUTE = "ip route 198.51.100.0 255.255.255.0 192.0.2.2\n"
BASE = "interface GigabitEthernet0/0\n no ip redirects\n bfd interval 300 min_rx 300 multiplier 3\n no bfd echo\n!\n"
BIND = "ip route static bfd GigabitEthernet 0/0 192.0.2.2\n"


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
@pytest.mark.parametrize("text", [BASE + BIND + ROUTE, ROUTE + BASE + BIND, BIND + ROUTE + BASE])
def test_static_route_and_timer_are_both_retained(platform, text):
    candidate = parse(platform, text)
    routing = candidate[ROOT]["routing"]
    assert routing["static-route"] == [{"prefix": "198.51.100.0/24", "next-hop": "192.0.2.2"}]
    (row,) = routing["bfd"]["setting"]
    assert row["interface"] == "GigabitEthernet0/0"
    assert row["transmit-interval-ms"] == row["receive-interval-ms"] == 300
    assert row["multiplier"] == 3 and row["echo-mode"] is False
    assert row["static-neighbor"] == ["192.0.2.2"]
    native = translate(platform, candidate)
    for line in (BIND, ROUTE, " bfd interval 300 min_rx 300 multiplier 3\n", " no bfd echo\n"):
        assert native.count(line) == 1
    assert parse(platform, native) == candidate
    before = check_device(platform, native, readback=native.replace(BIND, ""))
    assert before.comparison == "different"
    assert "bfd-static-peer-and-matching-route-review-required" in before.candidate.issues


@pytest.mark.parametrize("platform", ["ios", "iosxe"])
def test_static_bfd_multiple_peers_keep_their_interface(platform):
    example = next(
        r["native"]
        for r in json.loads((FIXTURES / f"research/{platform}.json").read_text())
        if r["id"] == platform + "-bfd-static-pair"
    )
    data = parse(platform, example)
    routes = data[ROOT]["routing"]
    assert routes["bfd"]["setting"][0]["static-neighbor"] == ["192.0.2.2", "192.0.2.3"]
    assert [r["next-hop"] for r in routes["static-route"]] == ["192.0.2.2", "192.0.2.3"]
    assert parse(platform, translate(platform, data)) == data


@pytest.mark.parametrize(
    "native",
    [
        BASE + BIND + BIND,
        BASE + BIND.replace("0/0", "0/1"),
        BIND,
        BASE
        + "interface Loopback0\n bfd interval 300 min_rx 300 multiplier 3\n!\n"
        + BIND.replace("GigabitEthernet 0/0", "Loopback0"),
        BASE + BIND.replace("192.0.2.2", "224.0.0.9"),
        BASE + BIND.replace("192.0.2.2", "0.0.0.0"),
        BASE + BIND.replace("192.0.2.2", "2001:db8::2"),
        BASE + BIND.replace("192.0.2.2", "127.0.0.1"),
        BASE + BIND.replace("192.0.2.2", "192.0.2.2 group LAB passive"),
        BASE + BIND.replace("192.0.2.2", "192.0.2.2 unassociate"),
        BASE.replace(" no ip redirects", " switchport") + BIND,
    ],
)
@pytest.mark.parametrize("platform", ["ios", "iosxe"])
def test_static_bfd_rejects_invalid_or_unsupported_context(platform, native):
    with pytest.raises(ConfigError):
        parse(platform, native)


@pytest.mark.parametrize(
    "profile,port,timer,route",
    [
        ("ios", "GigabitEthernet0/0", "bfd interval 300 min_rx 300 multiplier 3", ROUTE),
        ("iosxe", "GigabitEthernet1", "bfd interval 300 min_rx 300 multiplier 3", ROUTE),
        (
            "nxos",
            "Ethernet1/1",
            "bfd interval 300 min_rx 300 multiplier 3",
            "ip route 198.51.100.0/24 192.0.2.2\n",
        ),
        (
            "eos",
            "Ethernet1",
            "bfd interval 300 min-rx 300 multiplier 3",
            "ip route 198.51.100.0/24 192.0.2.2\n",
        ),
    ],
)
def test_direct_route_must_not_erase_ethernet_bfd(profile, port, timer, route):
    text = f"interface {port}\n {timer}\n!\n" + route
    data = parse(profile, text)
    assert data[ROOT]["routing"]["bfd"]["setting"][0]["interface"] == port
    assert data[ROOT]["routing"]["static-route"][0]["prefix"] == "198.51.100.0/24"
    assert timer in translate(profile, data)
