import json
from pathlib import Path

import pytest

from opennv_rosetta.eos_ztp_host import (
    EosUsbZtpConfig,
    parse_usb_ztp,
    render_usb_ztp,
    validate_usb_ztp,
)
from opennv_rosetta.model import ConfigError

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "fixtures" / "host" / "eos"


@pytest.mark.parametrize(
    "name,expected",
    [
        (
            "usb-ztp.json",
            EosUsbZtpConfig(
                bootstrap_url="https://ztp.example.invalid/lab/config.py",
                server_ca_certificate="ca.crt",
                version="1.0",
            ),
        ),
        (
            "usb-ztp-enrollment.json",
            EosUsbZtpConfig(
                bootstrap_url="https://ztp.example.invalid/bootstrap.py",
                server_ca_certificate="ca.pem",
                enrollment_token="enrollment-token.txt",
                version="1.0",
            ),
        ),
        ("usb-ztp-dhcp.json", EosUsbZtpConfig()),
    ],
)
def test_documented_usb_ztp_profiles_round_trip(name, expected):
    record = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    assert record["file"] == "/ztp/ztpConfig.yaml"
    assert record["format"] == "eos-usb-ztp-yaml"
    parsed = parse_usb_ztp(record["contents"])
    assert parsed == expected
    assert parse_usb_ztp(render_usb_ztp(parsed)) == expected


@pytest.mark.parametrize(
    "text",
    [
        'bootstrapUrl: "https://ztp.example.invalid/bootstrap.py?token=x"\n',
        'bootstrapUrl: "https://user:pass@ztp.example.invalid/bootstrap.py"\n',
        'bootstrapUrl: "http://ztp.example.invalid/bootstrap.py"\n',
        'bootstrapUrl: "https://bad-.invalid/bootstrap.py"\n',
        'bootstrapUrl: "https://ztp.example.invalid/../run.py"\n',
        'serverCaCertificate: "../ca.pem"\n',
        'enrollmentToken: "/tmp/token.txt"\n',
        'enrollmentToken: "token.txt?x"\n',
        'version: "2.0"\n',
        "version: 1.0\n",
        'version: "1.0" # comment\n',
        'version: "1.0"\nversion: "1.0"\n',
        'unknown: "value"\n',
        ' version: "1.0"\n',
        'version : "1.0"\n',
        'version:\t"1.0"\n',
        'version: "1.0"\n  nested: "x"\n',
        'version: "1.0"\n---\n',
        'version: !!str "1.0"\n',
        'version: &v "1.0"\n',
        'version: "1.0"\nother: *v\n',
        'version: "1.0\\nrun"\n',
        'version: "1.0"\x00\n',
    ],
)
def test_unsupported_or_hostile_yaml_is_rejected(text):
    with pytest.raises(ConfigError):
        parse_usb_ztp(text)


@pytest.mark.parametrize(
    "config",
    [
        object(),
        EosUsbZtpConfig(bootstrap_url="https://invalid..example/x.py"),
        EosUsbZtpConfig(bootstrap_url="https://ztp.example.invalid/a/../x.py"),
        EosUsbZtpConfig(bootstrap_url="https://ztp.example.invalid/x.py?token=secret"),
        EosUsbZtpConfig(server_ca_certificate="../ca.pem"),
        EosUsbZtpConfig(server_ca_certificate="ca.pem", enrollment_token=42),
        EosUsbZtpConfig(version="1.1"),
        EosUsbZtpConfig(version=1),
    ],
)
def test_manual_dataclass_construction_is_validated(config):
    with pytest.raises(ConfigError):
        validate_usb_ztp(config)
    with pytest.raises(ConfigError):
        render_usb_ztp(config)


def test_omitted_fields_stay_omitted_and_empty_profile_is_valid():
    profile = parse_usb_ztp('bootstrapUrl: "https://ztp.example.invalid/bootstrap.py"\n')
    assert render_usb_ztp(profile) == 'bootstrapUrl: "https://ztp.example.invalid/bootstrap.py"\n'
    assert parse_usb_ztp("{}\n") == EosUsbZtpConfig()
    assert render_usb_ztp(EosUsbZtpConfig()) == "{}\n"


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "\n",
        "\x0b",
        'version: "1.0"\x1c',
        'version: "1.0"\r',
        '"version": "1.0"\nversion: "1.0"\n',
        " " * 4097,
        'bootstrapUrl: "https://192.0.2.400/script.py"',
        'bootstrapUrl: "https://[2001:db8:::1]/script.py"',
        'bootstrapUrl: "https://a.example:65536/script.py"',
        'bootstrapUrl: "https://a.example:0/script.py"',
        'bootstrapUrl: "https://a.example/%2e%2e/script.py"',
        'bootstrapUrl: "https://a.example//script.py"',
        'bootstrapUrl: "https://a.example/script.py#token"',
    ],
)
def test_empty_ambiguous_and_unbounded_inputs_fail(bad):
    with pytest.raises(ConfigError):
        parse_usb_ztp(bad)


@pytest.mark.parametrize(
    "host", ["cvp", "bootstrap.example.org:8443", "192.0.2.80", "[2001:db8::80]:443"]
)
def test_literal_https_urls_and_quoted_keys_are_data_only(host):
    config = parse_usb_ztp(f'"bootstrapUrl": "https://{host}/bootstrap/config.py"\r\n')
    assert config.bootstrap_url == f"https://{host}/bootstrap/config.py"
    assert parse_usb_ztp(render_usb_ztp(config)) == config
