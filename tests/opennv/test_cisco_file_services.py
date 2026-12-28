"""Small typed subset for Cisco SCP and IOS XR TFTP client controls."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, file_services, parse, translate

FOLDER = Path(__file__).parents[2] / "fixtures/research"
FIXTURES = {
    profile: [
        row
        for row in json.loads((FOLDER / f"{profile}.json").read_text())
        if "-file-services-" in row["id"]
    ]
    for profile in ("ios", "iosxe", "iosxr")
}


@pytest.mark.parametrize(
    "profile,record",
    [
        (profile, record)
        for profile, rows in FIXTURES.items()
        for record in rows
        if profile != "nxos"
    ],
    ids=[
        record["id"] for profile, rows in FIXTURES.items() for record in rows if profile != "nxos"
    ],
)
def test_fixture_cases_round_trip_through_service_parser(profile, record):
    settings = {}
    matched = []
    for line in record["native"].splitlines():
        if line.strip() and line.strip() != "!":
            if file_services.cli(profile, settings, line.strip()):
                matched.append(line.strip())
    file_services.validate(settings)
    assert matched
    assert list(file_services.lines(profile, settings)) == [
        line
        for line in record["native"].splitlines()
        if line.startswith(("no ip scp", "ip scp", "tftp client"))
    ]


def test_nxos_scp_feature_stays_with_existing_feature_handler():
    assert file_services.cli("nxos", {}, "feature scp-server") is False
    assert file_services.cli("nxos", {}, "no feature scp-server") is False


@pytest.mark.parametrize(
    "profile,native",
    [
        ("ios", "ip scp server enable\n"),
        ("iosxe", "ip scp server enable\n"),
        ("iosxe_sdwan", "ip scp server enable\n"),
        (
            "iosxr",
            "interface Loopback0\n ipv4 address 192.0.2.3 255.255.255.255\n!\n"
            "tftp client source-interface Loopback 0\n",
        ),
        ("nxos", "feature scp-server\n"),
    ],
)
def test_public_profile_parser_and_renderer_keep_source_syntax(profile, native):
    model = parse(profile, native)
    rendered = translate(profile, model)
    assert parse(profile, rendered) == model
    if profile == "nxos":
        assert "scp-server" in model[ROOT]["system"]["config"]["nxos-feature"]
    else:
        assert model[ROOT]["file-services"]["profile"] == profile


@pytest.mark.parametrize(
    "line",
    [
        "tftp client source-interface Serial 0/0/0/0",
        "tftp client source-interface MgmtEth 0/RP0/CPU0/0",
        "tftp client source-interface HundredGigE 0/0/0",
        "tftp client source-interface Hundred GigE0/0/0/0",
        "tftp client source-interface Loopback1 2",
    ],
)
def test_xr_tftp_subset_rejects_unsupported_interfaces(line):
    settings = {}
    with pytest.raises(ConfigError):
        file_services.cli("iosxr", settings, line)
    assert settings == {}


def test_xr_tftp_no_form_remains_out_of_scope():
    settings = {}
    assert (
        file_services.cli("iosxr", settings, "no tftp client source-interface HundredGigE 0/0/0/3")
        is False
    )
    assert settings == {}


def test_xr_accepts_supported_numbered_virtual_and_ethernet_sources():
    equivalent = [
        "tftp client source-interface HundredGigE 0/0/0/3",
        "tftp client source-interface HundredGigE0/0/0/3",
    ]
    models = []
    for command in equivalent:
        settings = {}
        assert file_services.cli("iosxr", settings, command)
        file_services.validate(settings)
        models.append(settings)
        assert list(file_services.lines("iosxr", settings)) == [equivalent[0]]
    assert models[0] == models[1]

    for command, expected in (
        ("tftp client source-interface Loopback0", "Loopback0"),
        ("tftp client source-interface Bundle-Ether 40", "Bundle-Ether40"),
    ):
        settings = {}
        assert file_services.cli("iosxr", settings, command)
        file_services.validate(settings)
        assert settings["tftp-client-source-interface"] == expected


def test_scp_toggle_is_explicit_and_rejects_duplicate_or_wrong_profile():
    settings = {}
    assert file_services.cli("iosxe", settings, "no ip scp server enable")
    assert settings == {"profile": "iosxe", "scp-server-enabled": False}
    assert list(file_services.lines("iosxe", settings)) == ["no ip scp server enable"]
    with pytest.raises(ConfigError, match="Duplicate file-service setting"):
        file_services.cli("iosxe", settings, "ip scp server enable")
    with pytest.raises(ConfigError, match="source profile"):
        list(file_services.lines("ios", settings))


@pytest.mark.parametrize(
    "settings",
    [
        {"profile": "nxos", "scp-server-enabled": True},
        {"profile": "ios", "tftp-client-source-interface": "Loopback0"},
        {"profile": "iosxr", "tftp-client-source-interface": "Serial0/0/0/0"},
        {"profile": "iosxr", "tftp-client-source-interface": "Loopback00"},
        {"profile": "iosxe", "scp-server-enabled": 1},
    ],
)
def test_validate_rejects_profile_and_field_mismatches(settings):
    with pytest.raises(ConfigError):
        file_services.validate(settings)


def test_validate_does_not_mutate_caller_settings():
    settings = {
        "profile": "iosxr",
        "tftp-client-source-interface": "HundredGigE0/0/0/3",
    }
    before = dict(settings)
    file_services.validate(settings)
    assert settings == before
