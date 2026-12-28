from types import SimpleNamespace

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.xr_nat64 import Projection, render, validate


def stmt(command, parents=()):
    return SimpleNamespace(command=command, parents=parents)


def project(rows):
    projection = Projection("iosxr")
    for command, parents in rows:
        projection.consume(stmt(command, parents))
    return projection


CGN = "service cgn LAB-CGN64"
NAT64 = "service-type nat64 stateful LAB-NAT64"
BASE = [
    (CGN, ()),
    (NAT64, (CGN,)),
    ("ipv6-prefix 2001:db8:64::/96", (CGN, NAT64)),
    ("ipv4 address-pool 192.0.2.32/28", (CGN, NAT64)),
    ("address-family ipv4", (CGN, NAT64)),
    ("interface ServiceApp2", (CGN, NAT64, "address-family ipv4")),
    ("address-family ipv6", (CGN, NAT64)),
    ("interface ServiceApp1", (CGN, NAT64, "address-family ipv6")),
]


EXPECTED = {
    "profile": "iosxr",
    "cgn-service": [
        {
            "name": "LAB-CGN64",
            "nat64-stateful": [
                {
                    "name": "LAB-NAT64",
                    "ipv6-prefix": "2001:db8:64::/96",
                    "ipv4-address-pool": ["192.0.2.32/28"],
                    "serviceapp-ipv4": [2],
                    "serviceapp-ipv6": [1],
                }
            ],
        }
    ],
}


def test_stateful_nat64_projection_preserves_prefix_pool_and_distinct_serviceapps():
    data = project(BASE).data()
    assert data == EXPECTED
    assert render("iosxr", data) == (
        "service cgn LAB-CGN64\n"
        " service-type nat64 stateful LAB-NAT64\n"
        "  ipv6-prefix 2001:db8:64::/96\n"
        "  ipv4 address-pool 192.0.2.32/28\n"
        "  address-family ipv4\n"
        "   interface ServiceApp2\n"
        "  address-family ipv6\n"
        "   interface ServiceApp1\n"
        " !\n"
        "!\n"
    )


def test_uppercase_prefix_is_normalized_to_canonical_ipv6_text():
    rows = [
        (CGN, ()),
        (NAT64, (CGN,)),
        ("ipv6-prefix 2001:DB8:ABCD::/48", (CGN, NAT64)),
    ]
    assert project(rows).data()["cgn-service"][0]["nat64-stateful"][0]["ipv6-prefix"] == (
        "2001:db8:abcd::/48"
    )


def test_preferred_active_service_location_is_preserved_and_rendered():
    rows = [
        (CGN, ()),
        ("service-location preferred-active 0/1/CPU0", (CGN,)),
        (NAT64, (CGN,)),
        ("ipv4 address-pool 192.0.2.32/28", (CGN, NAT64)),
    ]
    data = project(rows).data()
    assert data["cgn-service"][0]["service-location-preferred-active"] == "0/1/CPU0"
    assert " service-location preferred-active 0/1/CPU0\n" in render("iosxr", data)


def test_multiple_services_instances_and_pools_keep_order_and_references():
    rows = [
        ("service cgn CGN-A", ()),
        ("service-type nat64 stateful XLAT-A", ("service cgn CGN-A",)),
        (
            "ipv6-prefix 2001:db8:100::/40",
            ("service cgn CGN-A", "service-type nat64 stateful XLAT-A"),
        ),
        (
            "ipv4 address-pool 198.51.100.0/28",
            ("service cgn CGN-A", "service-type nat64 stateful XLAT-A"),
        ),
        (
            "ipv4 address-pool 203.0.113.64/27",
            ("service cgn CGN-A", "service-type nat64 stateful XLAT-A"),
        ),
        ("address-family ipv4", ("service cgn CGN-A", "service-type nat64 stateful XLAT-A")),
        (
            "interface ServiceApp200",
            ("service cgn CGN-A", "service-type nat64 stateful XLAT-A", "address-family ipv4"),
        ),
        ("address-family ipv6", ("service cgn CGN-A", "service-type nat64 stateful XLAT-A")),
        (
            "interface ServiceApp201",
            ("service cgn CGN-A", "service-type nat64 stateful XLAT-A", "address-family ipv6"),
        ),
        ("service cgn CGN-B", ()),
        ("service-type nat64 stateful XLAT-B", ("service cgn CGN-B",)),
        (
            "ipv6-prefix 2001:db8:200::/48",
            ("service cgn CGN-B", "service-type nat64 stateful XLAT-B"),
        ),
        (
            "ipv4 address-pool 192.0.2.96/28",
            ("service cgn CGN-B", "service-type nat64 stateful XLAT-B"),
        ),
    ]
    data = project(rows).data()
    assert [row["name"] for row in data["cgn-service"]] == ["CGN-A", "CGN-B"]
    first = data["cgn-service"][0]["nat64-stateful"][0]
    assert first["ipv4-address-pool"] == ["198.51.100.0/28", "203.0.113.64/27"]
    assert first["serviceapp-ipv4"] == [200]
    assert first["serviceapp-ipv6"] == [201]
    assert "service cgn CGN-B" in render("iosxr", data)


@pytest.mark.parametrize(
    "rows",
    [
        [("service cgn 'bad name'", ())],
        [
            (CGN, ()),
            (NAT64, (CGN,)),
            ("ipv6-prefix 2001:db8:64::/96", (CGN, NAT64)),
            ("ipv6-prefix 2001:db8:65::/96", (CGN, NAT64)),
        ],
        [(CGN, ()), (NAT64, (CGN,)), ("ipv6-prefix 2001:db8:64::/129", (CGN, NAT64))],
        [(CGN, ()), (NAT64, (CGN,)), ("ipv4 address-pool 300.0.2.0/28", (CGN, NAT64))],
        [(CGN, ()), ("service-location preferred-active 0/1/RP0", (CGN,))],
        [
            (CGN, ()),
            (NAT64, (CGN,)),
            ("ipv4 address-pool 192.0.2.32/28", (CGN, NAT64)),
            ("ipv4 address-pool 192.0.2.32/28", (CGN, NAT64)),
        ],
        [(CGN, ()), (NAT64, (CGN,)), ("ipv4 address-pool 192.0.2.32/28 extra", (CGN, NAT64))],
        [
            (CGN, ()),
            (NAT64, (CGN,)),
            ("address-family ipv4", (CGN, NAT64)),
            ("interface ServiceApp0", (CGN, NAT64, "address-family ipv4")),
        ],
        [
            (CGN, ()),
            (NAT64, (CGN,)),
            ("address-family ipv6", (CGN, NAT64)),
            ("interface ServiceApp2001", (CGN, NAT64, "address-family ipv6")),
        ],
        [(CGN, ()), (NAT64, (CGN,)), ("inside-vrf RED", (CGN, NAT64))],
        [(CGN, ()), ("service-type nat64 stateful 'broken", (CGN,))],
        [(CGN, ()), (NAT64, (CGN,)), ("interface ServiceApp12", (CGN, NAT64))],
    ],
)
def test_malformed_or_unsupported_nat64_configuration_fails_closed(rows):
    with pytest.raises(ConfigError):
        project(rows).data()


def test_eight_pool_limit_is_enforced_and_ninth_pool_rejected():
    rows = [(CGN, ()), (NAT64, (CGN,))]
    for index in range(8):
        rows.append((f"ipv4 address-pool 192.0.2.{index * 16}/28", (CGN, NAT64)))
    assert (
        len(project(rows).data()["cgn-service"][0]["nat64-stateful"][0]["ipv4-address-pool"]) == 8
    )
    rows.append(("ipv4 address-pool 198.51.100.0/28", (CGN, NAT64)))
    with pytest.raises(ConfigError):
        project(rows).data()


@pytest.mark.parametrize(
    "mutate",
    [
        lambda row: row.update({"ipv4-address-pool": ["192.0.2.32/28"] * 9}),
        lambda row: row.update({"serviceapp-ipv4": [True]}),
        lambda row: row.update({"serviceapp-ipv6": [2001]}),
        lambda row: row.update({"ipv6-prefix": "2001:db8:1::1/48"}),
        lambda row: row.update({"extra": "unsupported"}),
    ],
)
def test_typed_model_validation_rejects_invalid_values(mutate):
    data = {
        "profile": "iosxr",
        "cgn-service": [
            {"name": "CGN", "nat64-stateful": [{"name": "NAT64", "ipv6-prefix": "2001:db8::/32"}]}
        ],
    }
    mutate(data["cgn-service"][0]["nat64-stateful"][0])
    with pytest.raises(ConfigError):
        validate(data)


def test_other_cli_features_are_not_claimed_as_nat64():
    projection = Projection("iosxr")
    assert projection.consume(stmt("router bgp 65000")) is False
    assert projection.data() is None


def test_cgn_header_without_a_stateful_nat64_instance_is_not_projected():
    projection = project([("service cgn OTHER", ())])
    assert projection.data() is None


def test_prepare_skips_nat44_only_cgn_blocks():
    rows = [
        ("service cgn NAT44-SERVICE", ()),
        ("service-type nat44 NAT44", ("service cgn NAT44-SERVICE",)),
    ]
    projection = Projection("iosxr")
    statements = [stmt(command, parents) for command, parents in rows]
    projection.prepare(statements)
    assert all(projection.consume(statement) is False for statement in statements)
    assert projection.data() is None


@pytest.mark.parametrize("nat44_first", [True, False])
def test_prepare_rejects_mixed_nat44_and_stateful_nat64_in_either_order(nat44_first):
    children = [
        ("service-type nat44 NAT44", (CGN,)),
        (NAT64, (CGN,)),
    ]
    if not nat44_first:
        children.reverse()
    projection = Projection("iosxr")
    statements = [stmt(CGN), *(stmt(command, parents) for command, parents in children)]
    with pytest.raises(ConfigError):
        projection.prepare(statements)


def test_prepared_projection_claims_only_cgn_headers_with_stateful_nat64():
    nat44_header = "service cgn NAT44-ONLY"
    rows = [
        (nat44_header, ()),
        ("service-type nat44 NAT44", (nat44_header,)),
        (CGN, ()),
        (NAT64, (CGN,)),
        ("ipv4 address-pool 192.0.2.32/28", (CGN, NAT64)),
    ]
    projection = Projection("iosxr")
    statements = [stmt(command, parents) for command, parents in rows]
    projection.prepare(statements)
    for statement in statements:
        projection.consume(statement)
    assert [service["name"] for service in projection.data()["cgn-service"]] == ["LAB-CGN64"]


def test_overlapping_ipv4_pools_are_rejected_in_direct_model():
    data = {
        "profile": "iosxr",
        "cgn-service": [
            {
                "name": "CGN",
                "nat64-stateful": [
                    {
                        "name": "NAT64",
                        "ipv4-address-pool": ["192.0.2.32/28", "192.0.2.40/29"],
                    }
                ],
            }
        ],
    }
    with pytest.raises(ConfigError):
        validate(data)


@pytest.mark.parametrize(
    "location",
    ["0/1/CPU0/extra", "0/1/cpu0", "0/1/CPU", 1],
)
def test_direct_model_rejects_malformed_preferred_active_location(location):
    data = {
        "profile": "iosxr",
        "cgn-service": [
            {
                "name": "CGN",
                "service-location-preferred-active": location,
                "nat64-stateful": [{"name": "NAT64", "ipv6-prefix": "2001:db8::/32"}],
            }
        ],
    }
    with pytest.raises(ConfigError):
        validate(data)
