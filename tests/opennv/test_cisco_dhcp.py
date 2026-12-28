"""Tests for the profile-bound Cisco DHCPv4 server projection."""

import json
from pathlib import Path

import pytest

from opennv_rosetta.cisco_dhcp import Projection, render, validate
from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect


def project(profile, native):
    projection = Projection(profile)
    for statement in inspect(profile, native).statements:
        projection.consume(statement)
    result = projection.data()
    assert result is not None
    validate(result)
    return result


@pytest.mark.parametrize(
    "profile,native",
    [
        (
            "ios",
            "ip dhcp excluded-address 192.0.2.1 192.0.2.20\n"
            "ip dhcp pool LAB-USERS\n network 192.0.2.0 255.255.255.0\n"
            " default-router 192.0.2.1\n dns-server 198.51.100.53\n lease 0 8\n!\n",
        ),
        (
            "iosxe",
            "ip dhcp pool LAB-IOT\n network 198.51.100.0 255.255.255.0\n"
            " default-router 198.51.100.1\n dns-server 192.0.2.53 192.0.2.54\n!\n",
        ),
        (
            "iosxe_sdwan",
            "ip dhcp pool LAB-SERVICE\n vrf 25\n network 192.0.2.0 255.255.255.0\n"
            " default-router 192.0.2.1\n redundancy 2\n!\n",
        ),
        (
            "iosxr",
            "pool vrf default ipv4 LAB-POOL\n network 192.0.2.0/24 default-router 192.0.2.1\n !\n"
            "dhcp ipv4\n"
            " profile LAB-SERVER server\n  lease 1 0 0\n  dns-server 198.51.100.53\n  pool LAB-POOL\n !\n",
        ),
    ],
)
def test_profile_round_trip(profile, native):
    model = project(profile, native)
    assert render(profile, model) == native
    assert project(profile, render(profile, model)) == model


def test_unrelated_native_is_not_consumed():
    projection = Projection("ios")
    statement = inspect("ios", "hostname LAB-RTR\n").statements[0]
    assert projection.consume(statement) is False
    assert projection.data() is None


def test_ios_option_150_is_ordered_and_scoped_to_pool():
    native = (
        "ip dhcp pool LAB-VOICE\n network 198.51.100.0 255.255.255.0\n"
        " default-router 198.51.100.1\n option 150 ip 198.51.100.10 198.51.100.11\n"
    )
    model = project("ios", native)
    assert model["pool"][0]["option-150"] == ["198.51.100.10", "198.51.100.11"]
    assert render("ios", model) == native + "!\n"


def test_ios_network_prefix_normalizes_and_masks_remain_strict():
    native = "ip dhcp pool LAB\n network 192.0.2.0/24\n"
    model = project("ios", native)
    assert model["pool"][0]["network"] == "192.0.2.0/24"
    assert render("ios", model) == "ip dhcp pool LAB\n network 192.0.2.0 255.255.255.0\n!\n"
    with pytest.raises(ConfigError):
        project("ios", "ip dhcp pool LAB\n network 192.0.2.0 255.0.255.0\n")


def test_overlapping_pool_and_exclusion_scopes_are_rejected():
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": "iosxe",
                "pool": [
                    {"name": "A", "network": "192.0.2.0/24"},
                    {"name": "B", "network": "192.0.2.128/25"},
                ],
            }
        )
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": "ios",
                "pool": [{"name": "A", "network": "192.0.2.0/24"}],
                "excluded-address": [
                    {"start": "192.0.2.2", "end": "192.0.2.10"},
                    {"start": "192.0.2.9", "end": "192.0.2.20"},
                ],
            }
        )


@pytest.mark.parametrize(
    "profile,native",
    [
        ("ios", "ip dhcp pool LAB\n default-router 192.0.2.1\n"),
        ("ios", "ip dhcp pool LAB\n network 192.0.2.1 255.255.255.0\n"),
        (
            "ios",
            "ip dhcp pool LAB\n network 192.0.2.0 255.255.255.0\n network 192.0.2.0 255.255.255.0\n",
        ),
        ("iosxe_sdwan", "ip dhcp pool LAB\n network 192.0.2.0 255.255.255.0\n vrf 512\n"),
        ("iosxe_sdwan", "ip dhcp pool LAB\n network 192.0.2.0 255.255.255.0\n lease 0 8\n"),
        ("iosxr", "dhcp ipv4\n profile LAB server\n  pool MISSING\n !\n"),
        ("iosxr", "dhcp ipv4\n pool vrf default ipv4 LAB\n network 192.0.2.0/24\n !\n"),
    ],
)
def test_invalid_or_incomplete_config_rejected(profile, native):
    with pytest.raises(ConfigError):
        validate(project(profile, native))


def test_duplicate_exclusion_and_foreign_profile_rejected():
    with pytest.raises(ConfigError):
        project("ios", "ip dhcp excluded-address 192.0.2.1\nip dhcp excluded-address 192.0.2.1\n")
    model = {"profile": "ios", "pool": [{"name": "LAB", "network": "192.0.2.0/24"}]}
    with pytest.raises(ConfigError):
        render("iosxe", model)


@pytest.mark.parametrize("platform", ["ios", "iosxe", "iosxe_sdwan", "iosxr"])
def test_example_corpus_and_vectors_are_well_formed(platform):
    root = Path(__file__).parents[2] / "fixtures"
    cases = json.loads((root / "research" / (platform + ".json")).read_text())
    vectors = json.loads((root / "typed" / (platform + ".json")).read_text())
    rows = [r for r in cases if r["feature"] == "dhcp-server"]
    expected = [r for r in vectors if r["id"].startswith("dhcpserver-")]
    assert len(rows) >= 2 and expected
    for row in rows:
        model = project(platform, row["native"])
        assert model and row["source"].startswith("https://www.cisco.com/")
        assert project(platform, render(platform, model)) == model
    for row in expected:
        assert (
            project(platform, row["native"])
            == row["expected"]["opennv-rosetta:device"]["cisco-dhcp"]
        )


@pytest.mark.parametrize(
    "profile,native",
    [
        ("ios", "ip dhcp pool LAB\n host 192.0.2.10 255.255.255.0\n"),
        ("iosxr", "dhcp ipv4\n profile LAB server\n  requested-ip-address-check disable\n !\n"),
    ],
)
def test_unmodeled_commands_in_owned_scope_are_rejected(profile, native):
    with pytest.raises(ConfigError):
        project(profile, native)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_named_vrf_pool_round_trips(profile):
    native = (
        "ip dhcp pool LAB-RED\n vrf RED\n"
        " network 192.0.2.0 255.255.255.0\n default-router 192.0.2.1\n"
    )
    model = project(profile, native)
    assert model["pool"][0]["vrf"] == "RED"
    assert render(profile, model) == native + "!\n"


def test_iosxe_vrf_qualified_exclusion_is_bound_to_named_pool():
    native = (
        "ip dhcp excluded-address vrf BLUE 198.51.100.1 198.51.100.20\n"
        "ip dhcp pool LAB-BLUE\n vrf BLUE\n"
        " network 198.51.100.0 255.255.255.0\n default-router 198.51.100.1\n"
    )
    model = project("iosxe", native)
    assert model["vrf-excluded-address"] == [
        {"start": "198.51.100.1", "end": "198.51.100.20", "vrf": "BLUE"}
    ]
    assert render("iosxe", model) == native + "!\n"


@pytest.mark.parametrize(
    "profile,native",
    [
        ("ios", "ip dhcp excluded-address vrf BLUE 192.0.2.1 192.0.2.5\n"),
        ("iosxe_sdwan", "ip dhcp excluded-address vrf 25 192.0.2.1 192.0.2.5\n"),
    ],
)
def test_vrf_exclusion_cannot_cross_profiles(profile, native):
    projection = Projection(profile)
    with pytest.raises(ConfigError):
        for statement in inspect(profile, native).statements:
            projection.consume(statement)


def test_daps_pool_exclusions_and_profile_infinite_lease_round_trip():
    native = (
        "pool vrf LAB-RED ipv4 LAB-POOL\n"
        " network 203.0.113.0/24 default-router 203.0.113.1\n"
        " exclude 203.0.113.1 203.0.113.20\n !\n"
        "dhcp ipv4\n profile LAB-SERVER server\n"
        "  lease infinite\n  pool LAB-POOL\n !\n"
    )
    model = project("iosxr", native)
    assert model["daps-pool"][0]["daps-exclusion"] == [
        {"start": "203.0.113.1", "end": "203.0.113.20"}
    ]
    assert model["server-profile"][0]["lease"] == "infinite"
    assert render("iosxr", model) == native


@pytest.mark.parametrize(
    "native",
    [
        "pool vrf default ipv4 LAB\n network 192.0.2.0/24\n exclude 192.0.2.8 192.0.2.7\n !\n"
        "dhcp ipv4\n profile LAB server\n  pool LAB\n !\n",
        "pool vrf default ipv4 LAB\n network 192.0.2.0/24\n"
        " exclude 192.0.2.1 192.0.2.10\n exclude 192.0.2.10 192.0.2.20\n !\n"
        "dhcp ipv4\n profile LAB server\n  pool LAB\n !\n",
    ],
)
def test_bad_daps_exclusions_rejected(native):
    with pytest.raises(ConfigError):
        project("iosxr", native)


def test_xr_lease_tuple_checks_canonical_fields_and_minute_second_bounds():
    base = {
        "profile": "iosxr",
        "enabled": True,
        "daps-pool": [{"name": "P", "vrf": "default", "network": "192.0.2.0/24"}],
        "server-profile": [{"name": "S", "pool": ["P"], "lease": "0 60 0"}],
    }
    with pytest.raises(ConfigError):
        validate(base)
    base["server-profile"][0]["lease"] = "00 1 0"
    with pytest.raises(ConfigError):
        validate(base)
    base["server-profile"][0]["lease"] = "infinite"
    validate(base)


def test_option_150_is_allowed_in_qualified_cedge_service_pool():
    native = (
        "ip dhcp pool LAB-SVC\n vrf 25\n network 192.0.2.0 255.255.255.0\n"
        " default-router 192.0.2.1\n option 150 ip 192.0.2.10 192.0.2.11\n"
    )
    model = project("iosxe_sdwan", native)
    assert model["pool"][0]["option-150"] == ["192.0.2.10", "192.0.2.11"]
    assert render("iosxe_sdwan", model) == native + "!\n"


def test_foreign_ios_dhcp_syntax_is_not_consumed_by_xr_projection():
    statement = inspect(
        "iosxr", "ip dhcp excluded-address vrf BLUE 192.0.2.1 192.0.2.5\n"
    ).statements[0]
    projection = Projection("iosxr")
    assert projection.consume(statement) is False
    assert projection.data() is None


def test_vrf_exclusion_requires_same_profile_vrf_pool():
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": "iosxe",
                "pool": [{"name": "GLOBAL", "network": "192.0.2.0/24"}],
                "excluded-address": [
                    {"start": "198.51.100.1", "end": "198.51.100.10", "vrf": "BLUE"}
                ],
            }
        )


def test_same_prefix_is_allowed_in_independent_named_vrfs():
    validate(
        {
            "profile": "iosxe",
            "pool": [
                {"name": "BLUE", "vrf": "BLUE", "network": "192.0.2.0/24"},
                {"name": "RED", "vrf": "RED", "network": "192.0.2.0/24"},
            ],
        }
    )


@pytest.mark.parametrize(
    "profile,lease",
    [
        ("iosxe", "0 24 0"),
        ("iosxe", "0 1 60"),
        ("ios", "0 00"),
    ],
)
def test_ios_xe_lease_component_bounds_and_canonical_form(profile, lease):
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": profile,
                "pool": [{"name": "LAB", "network": "192.0.2.0/24", "lease": lease}],
            }
        )


@pytest.mark.parametrize("lease", ["0 60 0", "0 0 60", "00 1 0"])
def test_xr_lease_component_bounds_and_canonical_form(lease):
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": "iosxr",
                "enabled": True,
                "daps-pool": [{"name": "P", "vrf": "default", "network": "192.0.2.0/24"}],
                "server-profile": [{"name": "S", "pool": ["P"], "lease": lease}],
            }
        )


def test_identical_vrf_exclusion_ranges_are_independent_by_vrf():
    model = {
        "profile": "iosxe",
        "pool": [
            {"name": "BLUE", "vrf": "BLUE", "network": "192.0.2.0/24"},
            {"name": "RED", "vrf": "RED", "network": "192.0.2.0/24"},
        ],
        "vrf-excluded-address": [
            {"vrf": "BLUE", "start": "192.0.2.1", "end": "192.0.2.20"},
            {"vrf": "RED", "start": "192.0.2.1", "end": "192.0.2.20"},
        ],
    }
    validate(model)
    assert render("iosxe", model).count("excluded-address vrf") == 2


def test_overlapping_vrf_exclusion_ranges_in_same_vrf_are_rejected():
    model = {
        "profile": "iosxe",
        "pool": [{"name": "BLUE", "vrf": "BLUE", "network": "192.0.2.0/24"}],
        "vrf-excluded-address": [
            {"vrf": "BLUE", "start": "192.0.2.1", "end": "192.0.2.20"},
            {"vrf": "BLUE", "start": "192.0.2.10", "end": "192.0.2.30"},
        ],
    }
    with pytest.raises(ConfigError):
        validate(model)


def test_global_exclusion_is_valid_without_declared_pool():
    model = {
        "profile": "ios",
        "excluded-address": [{"start": "192.0.2.1", "end": "192.0.2.10"}],
    }
    validate(model)
    assert render("ios", model) == "ip dhcp excluded-address 192.0.2.1 192.0.2.10\n"


def test_day_bounds_are_project_limited_and_large_cli_integers_fail_closed():
    five_thousand_digits = "9" * 5000
    with pytest.raises(ConfigError):
        project(
            "iosxe",
            f"ip dhcp pool LAB\n network 192.0.2.0 255.255.255.0\n lease {five_thousand_digits} 0 0\n",
        )
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": "iosxr",
                "enabled": True,
                "daps-pool": [{"name": "P", "vrf": "default", "network": "192.0.2.0/24"}],
                "server-profile": [
                    {"name": "S", "pool": ["P"], "lease": f"{five_thousand_digits} 0 0"}
                ],
            }
        )
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": "iosxe",
                "pool": [{"name": "LAB", "network": "192.0.2.0/24", "lease": "3651 0 0"}],
            }
        )


@pytest.mark.parametrize("profile", ["ios", "iosxe", "iosxe_sdwan"])
@pytest.mark.parametrize(
    "duration", ["1", "1 12", "0 0 1", "3650 23 59", "infinite", "0 0", "0001", "1 0 60"]
)
def test_native_lease_arity_and_managed_qualification(profile, duration):
    from opennv_rosetta import parse, translate

    pool = "ip dhcp pool LAB\n"
    if profile == "iosxe_sdwan":
        pool += " vrf 25\n"
    pool += f" network 192.0.2.0 255.255.255.0\n lease {duration}\n"
    if duration in {"0 0", "0001", "1 0 60"} or (
        duration == "infinite" and profile == "iosxe_sdwan"
    ):
        with pytest.raises(ConfigError):
            parse(profile, pool)
    else:
        model = parse(profile, pool)
        assert parse(profile, translate(profile, model)) == model
