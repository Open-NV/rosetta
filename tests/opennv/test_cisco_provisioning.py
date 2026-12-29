"""Offline IOS, IOS XE PnP/CNS, and NX-OS POAP projection verification."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, check_device, parse, translate
from opennv_rosetta.cisco_provisioning import Projection, render, validate
from opennv_rosetta.native import inspect
from opennv_rosetta.references import check_references

ROOT = Path(__file__).parents[2]


def case(platform, case_id):
    rows = json.loads((ROOT / f"fixtures/research/{platform}.json").read_text())
    return next(row for row in rows if row["id"] == case_id)


def assert_typed_round_trip(platform, native):
    model = parse(platform, native)
    data = model["opennv-rosetta:device"]["cisco-provisioning"]
    rendered = render(platform, data)
    reparsed = parse(platform, rendered)
    assert reparsed["opennv-rosetta:device"]["cisco-provisioning"] == data
    assert parse(platform, translate(platform, model)) == model


@pytest.mark.parametrize(
    ("platform", "case_id"),
    [
        ("ios", "ios-persistent-autoinstall-network-config"),
        ("iosxe", "iosxe-pnp-https-profile"),
        ("iosxe", "iosxe-pnp-https-backup-ipv6"),
        ("iosxe", "iosxe-persistent-cns-initial-no-persist"),
        ("nxos", "nxos-poap-perpetual"),
    ],
)
def test_research_examples_parse_translate_and_reparse(platform, case_id):
    sample = case(platform, case_id)
    assert_typed_round_trip(platform, sample["native"])


@pytest.mark.parametrize(
    ("platform", "native"),
    [
        ("ios", "service config\nboot network tftp://192.0.2.200/site/network-confg\n"),
        (
            "iosxe",
            "cns config initial onboarding.example no-persist\n"
            "pnp profile LAB\n"
            " transport https ipv6 2001:db8:100::2 port 443 localcert CLIENT remotecert SERVER\n"
            " backup transport https host backup.example port 8443 source GigabitEthernet1\n",
        ),
        ("nxos", "no boot poap enable\n"),
    ],
)
def test_supported_boundary_variations_round_trip(platform, native):
    assert_typed_round_trip(platform, native)


def test_pnp_source_interface_native_spacing_normalizes_to_canonical_typed_name():
    native = "pnp profile LAB\n transport https ipv4 192.0.2.200 source GigabitEthernet 0/0/0\n"
    model = parse("iosxe", native)
    data = model["opennv-rosetta:device"]["cisco-provisioning"]
    assert data["pnp-profile"][0]["https"][0]["source-interface"] == "GigabitEthernet0/0/0"
    assert "source GigabitEthernet0/0/0" in render("iosxe", data)
    assert (
        parse("iosxe", render("iosxe", data))["opennv-rosetta:device"]["cisco-provisioning"] == data
    )


def test_documented_lowercase_interface_type_spelling_is_accepted():
    native = "pnp profile LAB\n transport https ipv4 192.0.2.200 source gigabitEthernet 0/0/0\n"
    model = parse("iosxe", native)
    data = model["opennv-rosetta:device"]["cisco-provisioning"]
    assert data["pnp-profile"][0]["https"][0]["source-interface"] == "gigabitEthernet0/0/0"
    assert (
        parse("iosxe", render("iosxe", data))["opennv-rosetta:device"]["cisco-provisioning"] == data
    )


@pytest.mark.parametrize(
    "native",
    [
        "boot network tftp://192.0.2.200/user:secret@server/config\n",
        "boot network tftp://192.0.2.200/config?profile=blue\n",
        "boot network tftp://192.0.2.200/../config\n",
        "boot network tftp://192.0.2.200/%2e%2e/config\n",
        "pnp profile LAB\n transport https host user:secret@pnp.example\n",
        "pnp profile LAB\n transport https host pnp.example/path\n",
        "pnp profile LAB\n transport https host pnp.example?site=blue\n",
        "pnp profile LAB\n transport https host pnp.example metadata yes\n",
    ],
)
def test_credentialed_query_path_and_injected_endpoint_forms_reject(native):
    with pytest.raises(ConfigError):
        parse("iosxe" if native.startswith("pnp ") else "ios", native)


@pytest.mark.parametrize(
    "native",
    [
        "pnp profile LAB\n transport https ipv4 192.0.2.200 source BogusEthernet1\n",
        "pnp profile LAB\n transport https ipv4 192.0.2.200 source GigabitEthernet99999\n",
        "pnp profile LAB\n transport https ipv4 192.0.2.200 source GigabitEthernet0/0/0/0/0\n",
        "pnp profile LAB\n transport https ipv4 192.0.2.200 source TenGigE1\n",
        "pnp profile LAB\n transport https ipv4 192.0.2.200 source Ethernet1suffix\n",
    ],
)
def test_unknown_or_malformed_pnp_source_interface_spellings_reject(native):
    with pytest.raises(ConfigError):
        parse("iosxe", native)


def test_cns_metadata_options_outside_subset_are_preserved_as_unconsumed():
    native = "cns config initial 192.0.2.200 page onboarding status https://example.invalid/x\n"
    projection = Projection("iosxe")
    statements = inspect("iosxe", native).statements
    assert len(statements) == 1
    assert projection.consume(statements[0]) is False
    assert projection.data() is None


@pytest.mark.parametrize(
    "native",
    [
        "service config\nservice config\nboot network tftp://192.0.2.200/file\n",
        "service config\nboot network tftp://192.0.2.200/one\nboot network tftp://192.0.2.200/two\n",
        "pnp profile LAB\n transport https ipv4 192.0.2.200 port 443\n"
        " backup transport https ipv6 2001:db8::200\n"
        "pnp profile LAB\n transport https host other.example\n",
        "pnp profile LAB\n transport https ipv4 192.0.2.200 port 0\n",
        "pnp profile LAB\n transport https ipv4 192.0.2.200 port 65536\n",
    ],
)
def test_duplicate_or_out_of_range_settings_reject(native):
    with pytest.raises(ConfigError):
        parse("ios" if native.startswith("service") else "iosxe", native)


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "unknown", "perpetual-poap": True},
        {"profile": "nxos", "perpetual-poap": 1},
        {
            "profile": "ios",
            "autoinstall": {
                "service-config": True,
                "tftp-server": "192.0.2.2",
                "filename": "../startup",
            },
        },
        {
            "profile": "iosxe",
            "pnp-profile": [
                {
                    "name": "P",
                    "https": [
                        {"role": "primary", "family": "host", "server": "pnp.example", "port": True}
                    ],
                }
            ],
        },
        {
            "profile": "iosxe",
            "pnp-profile": [
                {
                    "name": "P",
                    "https": [
                        {
                            "role": "primary",
                            "family": "ipv4",
                            "server": "192.0.2.2",
                            "source-interface": "GigabitEthernet 1",
                        }
                    ],
                }
            ],
        },
        {
            "profile": "iosxe",
            "pnp-profile": [
                {
                    "name": "P",
                    "https": [
                        {
                            "role": "primary",
                            "family": "ipv4",
                            "server": "192.0.2.2",
                            "unexpected": "field",
                        }
                    ],
                }
            ],
        },
        {"profile": "iosxe", "cns-initial": {"family": "host", "server": "user@pnp.example"}},
        {
            "profile": "iosxe",
            "cns-initial": {"family": "ipv4", "server": "192.0.2.2", "port": 65536},
        },
    ],
)
def test_malformed_injected_typed_models_reject(data):
    with pytest.raises(ConfigError):
        validate(data)


def test_wrong_render_profile_rejects():
    model = parse("nxos", "boot poap enable\n")
    with pytest.raises(ConfigError):
        render("iosxe", model["opennv-rosetta:device"]["cisco-provisioning"])


@pytest.mark.parametrize(
    "native",
    [
        "cns config initial " + ("a" * 254),
        "pnp profile " + ("A" * 64) + "\n transport https host pnp.example\n",
        "pnp profile LAB\n transport https host " + ("a" * 254) + "\n",
        "service config\nboot network tftp://" + ("1" * 254) + "/config\n",
    ],
)
def test_overlong_unbounded_tokens_reject(native):
    platform = "ios" if native.startswith("service") else "iosxe"
    with pytest.raises(ConfigError):
        parse(platform, native)


def test_backup_only_profile_round_trips_and_reports_missing_primary_reference():
    sample = case("iosxe", "iosxe-pnp-https-backup-ipv6")
    model = parse("iosxe", sample["native"])
    data = model["opennv-rosetta:device"]["cisco-provisioning"]
    assert (
        parse("iosxe", render("iosxe", data))["opennv-rosetta:device"]["cisco-provisioning"] == data
    )
    issues = {(issue.code, issue.item) for issue in check_references(model)}
    assert ("pnp-primary-transport", 1) in issues
    result = check_device("iosxe", sample["native"])
    assert not result.candidate.passed
    assert ("pnp-primary-transport", 1) in {
        (issue.code, issue.item) for issue in result.candidate.unresolved
    }


def test_missing_source_interface_and_external_trustpoints_are_reference_issues():
    native = (
        "pnp profile LAB\n"
        " transport https ipv4 192.0.2.200 port 443 source GigabitEthernet1 "
        "localcert CLIENT remotecert SERVER\n"
    )
    issues = {issue.code for issue in check_references(parse("iosxe", native))}
    assert "pnp-source-interface" in issues
    assert "pnp-external-local-trustpoint" in issues
    assert "pnp-external-remote-trustpoint" in issues


def test_defined_source_interface_removes_only_interface_reference_issue():
    native = (
        "interface GigabitEthernet1\n no shutdown\n"
        "pnp profile LAB\n"
        " transport https ipv4 192.0.2.200 port 443 source GigabitEthernet1 "
        "localcert CLIENT remotecert SERVER\n"
    )
    issues = {issue.code for issue in check_references(parse("iosxe", native))}
    assert "pnp-source-interface" not in issues
    assert "pnp-external-local-trustpoint" in issues
    assert "pnp-external-remote-trustpoint" in issues
