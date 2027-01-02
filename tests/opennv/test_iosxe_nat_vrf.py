"""IOS XE dynamic NAT44 pool and interface mappings scoped to named VRFs."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.references import check_references

BASE = Path(__file__).parents[2]
CASES = {
    row["id"]: row["native"]
    for row in json.loads((BASE / "fixtures/research/iosxe.json").read_text())
    if row["id"].startswith("iosxe-nat44-vrf-")
}


def test_shared_acl_pool_pat_roundtrips_with_distinct_vrf_scope():
    native = CASES["iosxe-nat44-vrf-pool-pat"]
    model = parse("iosxe", native)
    device = model[ROOT]
    mappings = device["nat44"]["dynamic-mapping"]
    assert [row["vrf"] for row in mappings] == ["BLUE", "GREEN"]
    assert [row["access-list"] for row in mappings] == ["SHARED-SOURCES"] * 2
    assert [row["pool"] for row in mappings] == ["BLUE-PUBLIC", "GREEN-PUBLIC"]
    assert all(row["overload"] for row in mappings)
    ports = {row["name"]: row["config"] for row in device["interfaces"]["interface"]}
    for number, vrf in ((1, "BLUE"), (2, "GREEN")):
        port = ports[f"GigabitEthernet0/0/{number}"]
        assert port["address"] == ["10.10.0.1/24"]
        assert port["vrf"] == vrf and port["nat44-role"]["side"] == "inside"
    assert not check_references(model)

    rendered = translate("iosxe", model)
    assert parse("iosxe", rendered) == model
    assert check_device("iosxe", native, readback=rendered).passed_offline_checks

    swapped = native.replace("pool BLUE-PUBLIC vrf BLUE", "pool GREEN-PUBLIC vrf BLUE").replace(
        "pool GREEN-PUBLIC vrf GREEN", "pool BLUE-PUBLIC vrf GREEN"
    )
    assert check_device("iosxe", native, readback=swapped).comparison == "different"
    misbound = native.replace("vrf forwarding BLUE", "vrf forwarding GREEN").replace(
        "CUSTOMER-GREEN\n vrf forwarding GREEN", "CUSTOMER-GREEN\n vrf forwarding BLUE"
    )
    assert check_device("iosxe", native, readback=misbound).comparison == "different"


def test_strict_references_require_acl_pool_and_named_vrf():
    native = CASES["iosxe-nat44-vrf-pool-pat"]
    for changed, code in (
        (native.replace("SHARED-SOURCES", "MISSING-ACL", 1), "nat-access-list"),
        (native.replace("pool BLUE-PUBLIC", "pool MISSING-POOL", 1), "nat-address-pool"),
        (native.replace("vrf BLUE overload", "vrf MISSING-VRF overload", 1), "nat-vrf"),
    ):
        issues = {issue.code for issue in check_references(parse("iosxe", changed))}
        assert code in issues


def test_pool_form_accepts_optional_overload_and_rejects_other_forms():
    native = CASES["iosxe-nat44-vrf-pool-pat"]
    no_overload = native.replace(" vrf BLUE overload", " vrf BLUE")
    model = parse("iosxe", no_overload)
    assert "overload" not in model[ROOT]["nat44"]["dynamic-mapping"][0]

    assert parse("iosxe", translate("iosxe", model)) == model
    with pytest.raises(ConfigError):
        parse("iosxe", native.replace("vrf GREEN", "vrf BLUE"))


def test_vrf_interface_pat_preserves_both_bindings_and_the_egress_port():
    native = CASES["iosxe-nat44-vrf-interface-pat"]
    split = native.replace(
        "interface GigabitEthernet0/0/0 vrf", "interface GigabitEthernet 0/0/0 vrf"
    )
    model = parse("iosxe", split)
    rows = model[ROOT]["nat44"]["dynamic-mapping"]
    assert [(r["interface"], r["vrf"], r["overload"]) for r in rows] == [
        ("GigabitEthernet0/0/0", "BLUE", True),
        ("GigabitEthernet0/0/0", "GREEN", True),
    ]
    assert not check_references(model)
    assert parse("iosxe", translate("iosxe", model)) == parse("iosxe", native) == model
    missing = native.replace("GigabitEthernet0/0/0 vrf GREEN", "GigabitEthernet0/0/9 vrf GREEN")
    assert {issue.code for issue in check_references(parse("iosxe", missing))} == {
        "nat-egress-interface"
    }
    assert check_device("iosxe", native, readback=missing).comparison == "different"


@pytest.mark.parametrize(
    "suffix",
    [
        "interface GigabitEthernet0/1 vrf BLUE",
        "interface GigabitEthernet0/1 2 vrf BLUE overload",
        "pool P vrf",
        "pool P vrf overload",
        "pool P overload vrf BLUE",
        "pool P vrf BLUE match-in-vrf",
        "pool P vrf BLUE vrf GREEN overload",
        "pool P 10 vrf BLUE",
    ],
)
def test_reject_incomplete_or_unsupported_qualifiers(suffix):
    with pytest.raises(ConfigError):
        parse("iosxe", f"ip nat inside source list LAN {suffix}\n")


@pytest.mark.parametrize("profile", ["ios", "iosxe_sdwan", "nxos"])
def test_scoped_mapping_is_limited_to_the_reviewed_profile(profile):
    with pytest.raises(ConfigError):
        parse(
            profile, "ip nat inside source list LAN interface GigabitEthernet1 vrf BLUE overload\n"
        )
    with pytest.raises(ConfigError):
        parse(profile, "ip nat inside source list LAN pool EDGE vrf BLUE\n")


def test_edited_vrf_cannot_collide_with_another_mapping():
    model = parse("iosxe", CASES["iosxe-nat44-vrf-pool-pat"])
    model[ROOT]["nat44"]["dynamic-mapping"][1]["vrf"] = "BLUE"
    with pytest.raises(ConfigError):
        translate("iosxe", model)
