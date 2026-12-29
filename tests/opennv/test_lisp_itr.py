from __future__ import annotations

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT as DEVICE_ROOT
from opennv_rosetta import ConfigError, check_device, parse, translate
from opennv_rosetta import validate as validate_device
from opennv_rosetta.lisp_itr import Projection, render, validate
from opennv_rosetta.native import inspect

ROOT = Path(__file__).parents[2]


def project(profile: str, native: str) -> dict | None:
    projection = Projection(profile)
    for statement in inspect(profile, native).statements:
        if not projection.consume(statement):
            raise AssertionError(f"Unconsumed LISP statement: {statement}")
    return projection.data()


def research_case(platform: str, case_id: str) -> dict:
    rows = json.loads((ROOT / "fixtures/research" / f"{platform}.json").read_text())
    return next(row for row in rows if row["id"] == case_id)


@pytest.mark.parametrize(
    "profile,case_id,expected",
    [
        (
            "ios",
            "ios-lisp-map-resolver",
            {
                "profile": "ios",
                "lisp-address-family": [{"afi": "ipv4", "map-resolver": ["192.0.2.57"]}],
            },
        ),
        (
            "iosxe",
            "iosxe-lisp-ipv4-itr",
            {
                "profile": "iosxe",
                "lisp-address-family": [
                    {"afi": "ipv4", "itr": True, "map-resolver": ["192.0.2.53"]}
                ],
            },
        ),
    ],
)
def test_current_native_only_cases_preserve_itr_intent(profile, case_id, expected):
    case = research_case(profile, case_id)
    assert project(profile, case["native"]) == expected
    assert project(profile, render(profile, expected)) == expected


@pytest.mark.parametrize(
    "profile,case_id",
    [("ios", "ios-lisp-map-resolver"), ("iosxe", "iosxe-lisp-ipv4-itr")],
)
def test_public_parse_translate_validate_and_device_check(profile, case_id):
    case = research_case(profile, case_id)
    model = parse(profile, case["native"])
    feature = model[DEVICE_ROOT]["lisp-itr"]
    assert feature["profile"] == profile
    rendered = translate(profile, model)
    assert parse(profile, rendered)[DEVICE_ROOT]["lisp-itr"] == feature
    validate_device(model)
    report = check_device(profile, case["native"], readback=rendered)
    assert report.comparison == "identical"
    assert "lisp-itr-map-resolver-and-underlay-review-required" in report.candidate.issues


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_public_parser_keeps_ipv4_and_ipv6_eid_families_separate(profile):
    native = (
        "router lisp\n"
        " ipv4 itr\n"
        " ipv4 itr map-resolver 192.0.2.53\n"
        " ipv6 itr\n"
        " ipv6 itr map-resolver 2001:db8::53\n"
    )
    model = parse(profile, native)
    families = model[DEVICE_ROOT]["lisp-itr"]["lisp-address-family"]
    assert [row["afi"] for row in families] == ["ipv4", "ipv6"]
    assert parse(profile, translate(profile, model)) == model
    assert (
        "lisp-itr-map-resolver-and-underlay-review-required"
        in check_device(profile, native).candidate.issues
    )


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_public_parser_rejects_bare_router_lisp_and_profile_rebinding(profile):
    with pytest.raises(ConfigError):
        parse(profile, "router lisp\n")
    model = parse(profile, "router lisp\n ipv4 itr\n")
    other = "iosxe" if profile == "ios" else "ios"
    with pytest.raises(ConfigError):
        translate(other, model)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "native,expected",
    [
        (
            "router lisp\n ipv4 itr\n ipv4 itr map-resolver 192.0.2.53\n",
            [{"afi": "ipv4", "itr": True, "map-resolver": ["192.0.2.53"]}],
        ),
        (
            "router lisp\n ipv6 itr\n ipv6 itr map-resolver 2001:db8::53\n",
            [{"afi": "ipv6", "itr": True, "map-resolver": ["2001:db8::53"]}],
        ),
        (
            "router lisp\n ipv4 itr map-resolver 2001:db8::53\n",
            [{"afi": "ipv4", "map-resolver": ["2001:db8::53"]}],
        ),
        (
            "router lisp\n ipv4 itr\n"
            " ipv4 itr map-resolver 192.0.2.53\n"
            " ipv4 itr map-resolver 2001:db8::53\n"
            " ipv6 itr\n ipv6 itr map-resolver 2001:db8::54\n",
            [
                {"afi": "ipv4", "itr": True, "map-resolver": ["192.0.2.53", "2001:db8::53"]},
                {"afi": "ipv6", "itr": True, "map-resolver": ["2001:db8::54"]},
            ],
        ),
    ],
)
def test_address_family_and_resolver_ip_families_round_trip(profile, native, expected):
    data = project(profile, native)
    assert data is not None
    assert data["lisp-address-family"] == expected
    assert project(profile, render(profile, data)) == data


@pytest.mark.parametrize(
    "profile,native",
    [
        ("ios", "ipv4 itr\n"),
        ("iosxe", "ipv6 itr map-resolver 2001:db8::53\n"),
        ("ios", "router lisp\n ipv4 itr\n ipv4 itr\n"),
        (
            "iosxe",
            "router lisp\n ipv4 itr map-resolver 192.0.2.1\n ipv4 itr map-resolver 192.0.2.1\n",
        ),
        (
            "ios",
            "router lisp\n ipv4 itr map-resolver 192.0.2.1\n"
            " ipv4 itr map-resolver 192.0.2.2\n"
            " ipv4 itr map-resolver 192.0.2.3\n",
        ),
        ("iosxe", "router lisp\n ipv4 etr\n"),
        ("ios", "router lisp\n ipv4 itr map-resolver resolver.example\n"),
        ("iosxe", "router lisp\n ipv6 itr map-resolver fe80::1%GigabitEthernet0/0\n"),
        ("ios", "router lisp\n ipv4 itr map-resolver 192.0.2.1\n ipv4 map-resolver 192.0.2.2\n"),
    ],
)
def test_wrong_scope_duplicates_and_unmodeled_lisp_commands_fail_closed(profile, native):
    with pytest.raises(ConfigError):
        project(profile, native)


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "iosxr", "lisp-address-family": [{"afi": "ipv4", "itr": True}]},
        {"profile": "ios", "lisp-address-family": [{"afi": "ipv4", "itr": False}]},
        {"profile": "ios", "lisp-address-family": [{"afi": "ipv4"}]},
        {
            "profile": "iosxe",
            "lisp-address-family": [
                {"afi": "ipv4", "itr": True},
                {"afi": "ipv4", "itr": True},
            ],
        },
        {
            "profile": "iosxe",
            "lisp-address-family": [{"afi": "ipv4", "map-resolver": ["192.0.2.1", "bad"]}],
        },
        {
            "profile": "iosxe",
            "lisp-address-family": [{"afi": "ipv4", "map-resolver": ["2001:0db8::1"]}],
        },
    ],
)
def test_injected_or_invalid_typed_data_fails_validation(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_profile_rebinding_is_rejected():
    data = {
        "profile": "iosxe",
        "lisp-address-family": [{"afi": "ipv4", "itr": True}],
    }
    with pytest.raises(ConfigError):
        render("ios", data)


@pytest.mark.parametrize(
    "suffix,families", [("ipv4", ["ipv4"]), ("ipv6", ["ipv6"]), ("dual", ["ipv4", "ipv6"])]
)
def test_nexus_hardware_lisp_forms_keep_profile_and_role(suffix, families):
    rows = json.loads((ROOT / "fixtures/hardware/nxos.json").read_text())
    case = next(row for row in rows if row["id"] == "nxos-n7k-lisp-itr-" + suffix)
    native = case["native"]
    model = parse("nxos", native)
    data = model[DEVICE_ROOT]
    assert data["system"]["config"]["nxos-feature"] == ["lisp"]
    assert data["lisp-itr"] == {
        "profile": "nxos",
        "lisp-address-family": [
            {"afi": afi, "itr": True, "map-resolver": ["192.0.2.53"]} for afi in families
        ],
    }
    assert translate("nxos", model) == native
    assert parse("nxos", translate("nxos", model)) == model
    with pytest.raises(ConfigError):
        translate("iosxe", model)
    report = check_device("nxos", native).candidate
    assert report.round_trip and not report.passed and not report.unresolved
    assert set(report.issues) == {
        "n7k-lisp-line-card-epld-license-and-release-review-required",
        "lisp-itr-map-resolver-and-underlay-review-required",
    }
    fragment = check_device("nxos", native.removeprefix("feature lisp\n")).candidate
    assert {r.code for r in fragment.unresolved} == {"nxos-lisp-feature"}


def test_nexus_resolver_alone_never_adds_an_itr_or_feature_command():
    native = "ipv6 lisp itr map-resolver 192.0.2.53\n"
    assert translate("nxos", parse("nxos", native)) == native
    assert not check_device("nxos", "feature lisp\n").passed_offline_checks


@pytest.mark.parametrize(
    "native",
    [
        "router lisp\n ipv4 itr",
        "ipv4 lisp itr",
        "ip lisp itr\nip lisp itr",
        "ip lisp itr map-resolver 192.0.2.1\nip lisp itr map-resolver 192.0.2.1",
        "vrf context RED\n ip lisp itr",
        "ip lisp etr",
        "no ip lisp itr",
        "ipv6 lisp itr map-resolver 2001:db8::1",
        "ip lisp itr map-resolver 224.0.0.1",
        "ip lisp itr map-resolver 0.0.0.0",
        "ip lisp itr map-resolver 127.0.0.1",
        "ip lisp itr map-resolver 169.254.0.8",
        "ip lisp itr map-resolver 255.255.255.255",
        "ip lisp itr map-resolver 192.0.2.1 extra",
    ],
)
def test_nexus_lisp_does_not_guess_scope_or_address(native):
    with pytest.raises(ConfigError):
        parse("nxos", "feature lisp\n" + native + "\n")


@pytest.mark.parametrize("profile", ["ios", "iosxe", "iosxe_sdwan", "iosxr", "eos"])
def test_no_nexus_lisp_syntax_on_other_command_line_profiles(profile):
    with pytest.raises(ConfigError):
        parse(profile, "ip lisp itr\n")
