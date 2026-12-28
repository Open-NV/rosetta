import pytest

from opennv_rosetta.device_check import check_device
from opennv_rosetta.model import ROOT, ConfigError
from opennv_rosetta.parsers import parse
from opennv_rosetta.references import check_references
from opennv_rosetta.render import normalized, translate

REVIEW = "sdwan-nat-manager-preview-and-forwarding-review-required"
NAT66 = """interface GigabitEthernet1
 ipv6 address 2001:db8:6602::1/64
 nat66 outside
nat66 prefix inside 2001:db8:6601::/64 outside 2001:db8:6602::/64 vrf 34
nat66 route vrf 34 2001:db8:6603::/64 global
"""
NAT64 = """nat64 v4 pool 10 198.51.100.40 198.51.100.55
nat64 v6v4 list nat64-list pool 10 vrf 34 overload
interface GigabitEthernet5.340
 encapsulation dot1Q 340
 vrf forwarding 34
 ip address 192.0.2.34 255.255.255.0
 nat64 enable
"""


def test_managed_nat66_profile_roundtrip_and_review():
    candidate = parse("iosxe_sdwan", NAT66)
    assert normalized(parse("iosxe_sdwan", translate("iosxe_sdwan", candidate))) == normalized(
        candidate
    )
    assert REVIEW in check_device("iosxe_sdwan", NAT66).candidate.issues
    assert [x.code for x in check_references(candidate)] == [
        "managed-nat66-route-vrf",
        "managed-nat66-vrf",
    ]
    with pytest.raises(ConfigError):
        translate("iosxe", candidate)


def test_managed_nat64_global_pool_and_interface_enable_roundtrip():
    candidate = parse("iosxe_sdwan", NAT64)
    nat = candidate[ROOT]["iosxe-sdwan-nat"]
    assert nat["nat64-pool"] == [
        {"number": "10", "first": "198.51.100.40", "last": "198.51.100.55"}
    ]
    assert nat["nat64-mapping"][0]["pool"] == "10"
    assert candidate[ROOT]["interfaces"]["interface"][0]["config"]["iosxe-sdwan-nat-interface"][
        "enabled"
    ]
    assert normalized(parse("iosxe_sdwan", translate("iosxe_sdwan", candidate))) == normalized(
        candidate
    )
    with pytest.raises(ConfigError):
        translate("iosxe", candidate)
    assert REVIEW in check_device("iosxe_sdwan", NAT64).candidate.issues


def test_managed_commands_are_not_accepted_in_autonomous_iosxe():
    for native in (
        "nat64 enable\n",
        "nat64 v4 pool 1-34 198.51.100.40 198.51.100.55\n",
    ):
        with pytest.raises(ConfigError):
            parse("iosxe", native)


def test_nat64_enable_only_in_interface_and_invalid_pool_reference_rejected():
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", "nat64 enable\n")
    with pytest.raises(ConfigError):
        parse(
            "iosxe_sdwan",
            "nat64 v4 pool 10 198.51.100.40 198.51.100.55\nnat64 v6v4 list nat64-list pool 11 vrf 34 overload\n",
        )
    range_pool = NAT64.replace("pool 10", "pool 1-34")
    range_candidate = parse("iosxe_sdwan", range_pool)
    assert range_candidate[ROOT]["iosxe-sdwan-nat"]["nat64-pool"][0]["number"] == "1-34"
    assert normalized(
        parse("iosxe_sdwan", translate("iosxe_sdwan", range_candidate))
    ) == normalized(range_candidate)


@pytest.mark.parametrize(
    "pool",
    ("33", "pool33", "pool10-11", "1-512", "1-65531"),
)
def test_nat64_pool_identifiers_reject_out_of_bounds_or_unsupported_forms(pool):
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", f"nat64 v4 pool {pool} 198.51.100.40 198.51.100.55\n")


def test_nat64_pool_qualified_name_must_match_its_service_vpn():
    native = NAT64.replace("vrf 34 overload", "vrf 35 overload").replace("pool 10", "pool 1-34")
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", native)


def test_nat64_pool_limit_is_31_even_when_pool_numbers_are_valid():
    native = "".join(
        f"nat64 v4 pool {number} 198.51.100.40 198.51.100.55\n" for number in range(1, 33)
    )
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", native)


def test_nat66_prefix_family_and_length_are_checked():
    for native in (
        "nat66 prefix inside 2001:db8::/64 outside 2001:db8:1::/56 vrf 34\n",
        "nat66 prefix inside 192.0.2.0/24 outside 2001:db8::/24 vrf 34\n",
    ):
        with pytest.raises(ConfigError):
            parse("iosxe_sdwan", native)


def test_exact_scoped_examples_are_typed_and_service_vrf_references_are_checked():
    import json
    from pathlib import Path

    cases = json.loads(
        (Path(__file__).parents[2] / "fixtures/research/iosxe_sdwan.json").read_text()
    )
    selected = {
        row["id"]: row
        for row in cases
        if row["id"] in {"iosxe-sdwan-nat64-service-pool", "iosxe-sdwan-nat66-prefix-vrf"}
    }
    assert set(selected) == {"iosxe-sdwan-nat64-service-pool", "iosxe-sdwan-nat66-prefix-vrf"}
    for row in selected.values():
        candidate = parse("iosxe_sdwan", row["native"])
        assert normalized(parse("iosxe_sdwan", translate("iosxe_sdwan", candidate))) == normalized(
            candidate
        )
        assert REVIEW in check_device("iosxe_sdwan", row["native"]).candidate.issues
    assert not check_references(
        parse("iosxe_sdwan", selected["iosxe-sdwan-nat66-prefix-vrf"]["native"]),
        implicit_vrfs=("34",),
    )


def test_service_vpn_reserved_or_non_numeric_vrfs_are_rejected():
    for vrf in ("512", "default", "65531"):
        with pytest.raises(ConfigError):
            parse("iosxe_sdwan", NAT66.replace("vrf 34", f"vrf {vrf}"))


def test_direct_model_corruption_is_rejected():
    candidate = parse("iosxe_sdwan", NAT64)
    candidate[ROOT]["iosxe-sdwan-nat"]["nat64-mapping"][0]["pool"] = "999"
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", candidate)
    candidate = parse("iosxe_sdwan", NAT66)
    candidate[ROOT]["interfaces"]["interface"][0]["config"]["iosxe-sdwan-nat-interface"][
        "profile"
    ] = "iosxe"
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", candidate)


def test_nat64_list_requires_managed_ipv6_acl():
    partial = parse("iosxe_sdwan", NAT64)
    assert [ref.code for ref in check_references(partial, implicit_vrfs=("34",))] == [
        "managed-nat64-ipv6-list"
    ]
    for family, acl in (
        ("ipv4", "ip access-list extended nat64-list\n 10 permit ip any any\n"),
        ("ipv6", "ipv6 access-list nat64-list\n sequence 10 permit ipv6 any any\n"),
    ):
        model = parse("iosxe_sdwan", acl + "!\n" + NAT64)
        missing = check_references(model, implicit_vrfs=("34",))
        assert bool(missing) == (family == "ipv4")


@pytest.mark.parametrize(
    "native",
    [
        NAT66.replace("::/64 outside 2001:db8:6602", "::/64 outside 2001:db8:6601"),
        NAT66.replace("GigabitEthernet1", "Loopback1"),
        NAT66.replace(" nat66 outside", " vrf forwarding 34\n nat66 outside"),
        NAT64.replace("GigabitEthernet5.340", "Loopback1").replace(
            " encapsulation dot1Q 340\n", ""
        ),
        NAT64.replace("198.51.100.55", "198.51.100.30"),
        NAT66 + "nat66 route vrf 34 2001:db8:6603::/64 global\n",
        NAT64 + "nat64 v4 pool 10 198.51.100.60 198.51.100.70\n",
    ],
)
def test_invalid_nat_roles_mappings_or_duplicate_keys(native):
    with pytest.raises(ConfigError):
        parse("iosxe_sdwan", native)


@pytest.mark.parametrize(
    "field,value",
    [
        ("nat64-pool", {}),
        ("nat64-pool", [{"number": "10", "first": "::1", "last": "::2"}]),
        ("nat64-pool", [{"number": "10", "first": "192.0.2.9", "last": "192.0.2.1"}]),
        ("nat64-mapping", [{"list": "nat64-list", "vrf": "34", "pool": "10"}]),
        ("nat66-prefix", [{"vrf": "34", "inside": "2001:db8::/64", "outside": "2001:db8:1::/56"}]),
        ("nat66-route", [{"vrf": "34", "prefix": "192.0.2.0/24"}]),
        ("extra", "unsupported"),
    ],
)
def test_canonical_nat_validation_rejects_corrupt_shapes_and_values(field, value):
    model = parse("iosxe_sdwan", NAT64)
    model[ROOT]["iosxe-sdwan-nat"][field] = value
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", model)
