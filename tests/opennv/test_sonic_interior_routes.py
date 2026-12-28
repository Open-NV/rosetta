from copy import deepcopy

import pytest

from lab.sonic.split.interior.guest import neighbor, zebra

OSPF_NEIGHBORS = {
    "red": "192.0.2.2",
    "blue": "192.0.2.1",
}
ISIS_AREAS = {
    "areas": [
        {
            "area": "LAB",
            "circuits": [
                {
                    "circuit": 0,
                    "adj": "example",
                    "interface": "Ethernet0",
                    "level": 2,
                    "state": "Up",
                },
                {"circuit": 0},
            ],
        }
    ]
}


def ospf_neighbor_data(side="red", **changes):
    entry = {
        "neighborId": OSPF_NEIGHBORS[side],
        "state": "Full",
        "interfaceName": "Ethernet0",
        "interfaceState": "PointToPoint",
        "ifState": "PointToPoint",
    }
    entry.update(changes)
    return {"neighbors": [entry]}


def isis_neighbor_data(side="red", **changes):
    data = deepcopy(ISIS_AREAS)
    adjacency = data["areas"][0]["circuits"][0]
    adjacency.update(changes)
    return data


def route_data(prefix, protocol, distance, metric, nexthop, afi):
    return {
        prefix: [
            {
                "prefix": prefix,
                "protocol": protocol,
                "selected": True,
                "destSelected": True,
                "installed": True,
                "distance": distance,
                "metric": metric,
                "table": 254,
                "nexthops": [
                    {
                        "fib": True,
                        "active": True,
                        "ip": nexthop,
                        "afi": afi,
                        "interfaceName": "Ethernet0",
                    }
                ],
            }
        ]
    }


@pytest.mark.parametrize("side", ["red", "blue"])
def test_ospfv3_neighbor_full_on_expected_ethernet(side):
    assert neighbor("ospf6", ospf_neighbor_data(side), side) is True


@pytest.mark.parametrize("side", ["red", "blue"])
def test_isis_neighbor_up_on_expected_ethernet(side):
    assert neighbor("isis", isis_neighbor_data(side), side) is True


@pytest.mark.parametrize(
    ("proto", "data"),
    [
        ("ospf6", {"neighbors": []}),
        ("isis", {"areas": [{"area": "LAB", "circuits": [{"circuit": 0}]}]}),
    ],
)
def test_neighbor_without_adjacency_returns_false(proto, data):
    assert neighbor(proto, data, "red") is False


@pytest.mark.parametrize(
    ("proto", "data"),
    [
        ("ospf6", ospf_neighbor_data(state="Init")),
        ("isis", isis_neighbor_data(state="Down")),
    ],
)
def test_neighbor_not_fully_established_returns_false(proto, data):
    assert neighbor(proto, data, "red") is False


@pytest.mark.parametrize(
    ("proto", "data", "side"),
    [
        ("ospf6", ospf_neighbor_data(interfaceName="Ethernet4"), "red"),
        ("ospf6", ospf_neighbor_data(neighborId="192.0.2.99"), "red"),
        ("ospf6", ospf_neighbor_data(neighborId="2001:db8::2"), "red"),
        (
            "ospf6",
            {"neighbors": [ospf_neighbor_data()["neighbors"][0]] * 2},
            "red",
        ),
        ("isis", isis_neighbor_data(interface="Ethernet4"), "red"),
        ("isis", isis_neighbor_data(level=1), "red"),
        (
            "isis",
            {
                "areas": [
                    {
                        "area": "LAB",
                        "circuits": [
                            isis_neighbor_data()["areas"][0]["circuits"][0],
                            isis_neighbor_data()["areas"][0]["circuits"][0],
                        ],
                    }
                ]
            },
            "red",
        ),
    ],
)
def test_neighbor_rejects_mismatched_or_ambiguous_adjacency(proto, data, side):
    with pytest.raises(ValueError):
        neighbor(proto, data, side)


@pytest.mark.parametrize(
    ("proto", "data", "side"),
    [
        ("bgp", {}, "red"),
        ("ospf6", {}, "green"),
        ("isis", None, "red"),
        ("ospf6", {"neighbors": [None]}, "red"),
        ("isis", {"areas": [{"area": "LAB", "circuits": [None]}]}, "red"),
    ],
)
def test_neighbor_rejects_invalid_protocol_side_or_shape(proto, data, side):
    with pytest.raises(ValueError):
        neighbor(proto, data, side)


@pytest.mark.parametrize(
    ("side", "prefix", "nexthop"),
    [
        ("red", "192.0.2.2/32", "203.0.113.2"),
        ("blue", "192.0.2.1/32", "203.0.113.1"),
    ],
)
def test_isis_ipv4_host_route_is_selected_and_installed(side, prefix, nexthop):
    data = route_data(prefix, "isis", 115, 40, nexthop, "ipv4")
    assert zebra("isis", data, side, 4) is True


@pytest.mark.parametrize(
    ("side", "prefix", "nexthop"),
    [
        ("red", "2001:db8:2::1/128", "fe80::2"),
        ("blue", "2001:db8:1::1/128", "fe80::1"),
    ],
)
def test_ospfv3_ipv6_host_route_is_selected_and_installed(side, prefix, nexthop):
    data = route_data(prefix, "ospf6", 110, 40, nexthop, "ipv6")
    assert zebra("ospf6", data, side, 6) is True


@pytest.mark.parametrize(
    ("proto", "side", "af"),
    [("isis", "red", 4), ("isis", "red", 6), ("ospf6", "red", 6)],
)
def test_no_route_returns_false(proto, side, af):
    assert zebra(proto, {}, side, af) is False


@pytest.mark.parametrize(
    ("proto", "side", "af", "data"),
    [
        (
            "isis",
            "red",
            4,
            route_data("192.0.2.2/32", "ospf6", 115, 40, "203.0.113.2", "ipv4"),
        ),
        (
            "ospf6",
            "red",
            6,
            route_data("2001:db8:2::1/128", "isis", 110, 40, "fe80::2", "ipv6"),
        ),
        (
            "isis",
            "red",
            4,
            route_data("192.0.2.2/32", "isis", 115, 41, "203.0.113.2", "ipv4"),
        ),
        (
            "isis",
            "red",
            4,
            route_data("192.0.2.99/32", "isis", 115, 40, "203.0.113.2", "ipv4"),
        ),
        (
            "isis",
            "red",
            4,
            route_data("192.0.2.2/32", "isis", 115, 40, "203.0.113.2", "ipv6"),
        ),
        (
            "ospf6",
            "red",
            6,
            route_data("2001:db8:2::1/128", "ospf6", 110, 40, "fe80::2", "ipv4"),
        ),
    ],
)
def test_route_rejects_wrong_protocol_metric_or_family(proto, data, side, af):
    with pytest.raises(ValueError):
        zebra(proto, data, side, af)


@pytest.mark.parametrize(
    "field,value", [("installed", False), ("selected", False), ("destSelected", False)]
)
def test_route_rejects_not_selected_or_installed(field, value):
    data = route_data("192.0.2.2/32", "isis", 115, 40, "203.0.113.2", "ipv4")
    data["192.0.2.2/32"][0][field] = value
    with pytest.raises(ValueError):
        zebra("isis", data, "red", 4)


@pytest.mark.parametrize(
    ("proto", "side", "af", "data"),
    [
        ("isis", "red", 4, route_data("192.0.2.2/32", "isis", 115, 40, "203.0.113.2", "ipv4")),
        ("ospf6", "red", 6, route_data("2001:db8:2::1/128", "ospf6", 110, 40, "fe80::2", "ipv6")),
    ],
)
def test_route_rejects_wrong_ethernet(proto, side, af, data):
    route = next(iter(data.values()))[0]
    route["nexthops"][0]["interfaceName"] = "Ethernet4"
    with pytest.raises(ValueError):
        zebra(proto, data, side, af)


@pytest.mark.parametrize(
    ("proto", "data", "side", "af"),
    [
        ("bgp", {}, "red", 4),
        ("ospf6", {}, "red", 4),
        ("isis", {}, "red", 5),
        ("isis", None, "red", 4),
        ("ospf6", {"2001:db8:2::1/128": [None]}, "red", 6),
    ],
)
def test_zebra_rejects_invalid_protocol_family_or_shape(proto, data, side, af):
    with pytest.raises(ValueError):
        zebra(proto, data, side, af)
