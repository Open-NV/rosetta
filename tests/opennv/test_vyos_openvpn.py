"""Module tests for the bounded VyOS OpenVPN projection."""

import json
from pathlib import Path

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.vyos_openvpn import Projection, interface_commands, render, validate


def project(text):
    snapshot = inspect("vyos", text)
    projection = Projection("vyos")
    for statement in snapshot.statements:
        projection.consume(statement)
    return projection.data()


def test_site_to_site_tls_references_and_render_hooks():
    data = project(
        "\n".join(
            [
                "set interfaces openvpn vtun1 mode site-to-site",
                "set interfaces openvpn vtun1 protocol udp",
                "set interfaces openvpn vtun1 remote-host vpn.example.test",
                "set interfaces openvpn vtun1 local-address 192.0.2.10",
                "set interfaces openvpn vtun1 remote-address 192.0.2.11",
                "set interfaces openvpn vtun1 encryption data-ciphers-fallback aes256",
                "set interfaces openvpn vtun1 tls certificate EDGE-CERT",
                "set interfaces openvpn vtun1 tls peer-fingerprint " + ":".join(["AB"] * 32),
                "set interfaces openvpn vtun1 tls role active",
            ]
        )
    )
    validate(data)
    cmds = interface_commands("vyos", data)["vtun1"]
    assert "set interfaces openvpn vtun1 tls certificate EDGE-CERT" in cmds
    assert "set interfaces openvpn vtun1 tls peer-fingerprint " + ":".join(["AB"] * 32) in cmds
    assert render("vyos", data).endswith("\n")


def test_server_pool_and_multiple_ca_references():
    data = project(
        "\n".join(
            [
                "set interfaces openvpn vtun7 mode server",
                "set interfaces openvpn vtun7 server subnet 10.40.0.0/24",
                "set interfaces openvpn vtun7 server push-route 10.50.0.0/16",
                "set interfaces openvpn vtun7 server topology subnet",
                "set interfaces openvpn vtun7 server max-connections 64",
                "set interfaces openvpn vtun7 server reject-unconfigured-clients",
                "set interfaces openvpn vtun7 tls certificate SERVER-CERT",
                "set interfaces openvpn vtun7 tls ca-certificate ROOT-CA",
                "set interfaces openvpn vtun7 tls ca-certificate CLIENT-CA",
            ]
        )
    )
    validate(data)
    assert data["interface"][0]["tls"]["ca-certificate"] == ["ROOT-CA", "CLIENT-CA"]


@pytest.mark.parametrize(
    "text",
    [
        "set interfaces openvpn vtun1 shared-secret-key LEGACY-PSK",
        "set interfaces openvpn vtun1 authentication password example",
        "set interfaces openvpn vtun1 openvpn-option 'auth-user-pass credentials.txt'",
        "set interfaces openvpn vtun1 tls credential literal-secret",
        "set interfaces openvpn vtun1 local-host 192.0.2.1;run",
        "set interfaces openvpn vtun1 mode client extra",
        "set interfaces openvpn vtun1 mode client\nset interfaces openvpn vtun1 mode server",
    ],
)
def test_rejects_legacy_credentials_and_unsupported_or_duplicate_commands(text):
    with pytest.raises(ConfigError):
        project(text)


@pytest.mark.parametrize("name", ["vtun", "vtun-1", "vtun1;run show", "vtun1/2", "vtun0001"])
def test_rejects_bad_or_injectable_interface_names(name):
    with pytest.raises(ConfigError):
        project(f"set interfaces openvpn {name} mode client")


@pytest.mark.parametrize(
    "row",
    [
        {"name": "vtun0", "mode": "client", "protocol": "tcp"},
        {"name": "vtun0", "mode": "client", "local-port": 0},
        {"name": "vtun0", "mode": "client", "remote-port": 65536},
        {"name": "vtun0", "mode": "client", "mtu": 67},
        {"name": "vtun0", "mode": "client", "local-address": "192.0.2.1/24"},
        {"name": "vtun0", "mode": "client", "remote-host": ["good.example", "good.example"]},
        {"name": "vtun0", "mode": "client", "data-ciphers": ["aes256", "aes256"]},
        {"name": "vtun0", "mode": "site-to-site", "data-ciphers": ["aes256"]},
        {"name": "vtun0", "mode": "client", "server-subnet": ["10.0.0.0/24"]},
        {"name": "vtun0", "mode": "client", "tls": {"certificate": "bad reference"}},
        {"name": "vtun0", "mode": "client", "tls": {"auth-key": "A" * 64}},
        {"name": "vtun0", "mode": "client", "tls": {"peer-fingerprint": ["00:11"]}},
        {"name": "vtun0", "mode": "client", "disable": False},
    ],
)
def test_typed_validation_rejects_invalid_values(row):
    with pytest.raises(ConfigError):
        validate({"profile": "vyos", "interface": [row]})


def test_duplicate_interface_scope_and_profile_are_rejected():
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": "vyos",
                "interface": [
                    {"name": "vtun2", "mode": "client"},
                    {"name": "vtun2", "mode": "server"},
                ],
            }
        )
    with pytest.raises(ConfigError):
        Projection("iosxe")


def test_every_fixture_case_validates_and_round_trips_exactly():
    from opennv_rosetta import check_device, parse, translate
    from opennv_rosetta.vyos_paths import require_valid

    rows = json.loads(
        (Path(__file__).resolve().parents[2] / "fixtures/research/vyos.json").read_text()
    )
    cases = [row for row in rows if row["id"].startswith("vyos-openvpn-")]
    assert len(cases) >= 8
    for case in cases:
        assert set(case) == {"id", "feature", "source", "assumption", "native"}
        native = case["native"]
        parsed = parse("vyos", native)
        output = translate("vyos", parsed)
        assert require_valid(native).valid and require_valid(output).valid
        assert parse("vyos", output) == parsed
        report = check_device("vyos", native, readback=output)
        assert report.candidate.round_trip and not report.passed_offline_checks
        with pytest.raises(ConfigError):
            translate("ios", parsed)
        projected = project(case["native"])
        validate(projected)
        rendered = render("vyos", projected)
        assert project(rendered) == projected, case["id"]
        assert set(interface_commands("vyos", projected)) == {
            row["name"] for row in projected["interface"]
        }


def test_every_modeled_field_renders_to_its_native_leaf_and_round_trips():
    data = {
        "profile": "vyos",
        "interface": [
            {
                "name": "vtun12",
                "mode": "client",
                "device-type": "tun",
                "description": "Lab tunnel",
                "protocol": "tcp-active",
                "local-host": "192.0.2.1",
                "local-port": 1194,
                "remote-host": ["edge.example.test"],
                "remote-port": 1195,
                "mtu": 1400,
                "persistent-tunnel": True,
                "cipher": "aes256",
                "data-ciphers": ["aes256gcm", "chacha20poly1305"],
                "data-ciphers-fallback": "aes128gcm",
                "hash": "sha256",
                "keep-alive": {"interval": 10, "failure-count": 3},
                "tls": {
                    "certificate": "EDGE-CERT",
                    "ca-certificate": ["ROOT-CA", "ISSUING-CA"],
                    "dh-params": "EDGE-DH",
                    "auth-key": "TLS-AUTH",
                    "crypt-key": "TLS-CRYPT",
                    "peer-fingerprint": [":".join(["EF"] * 32)],
                    "role": "active",
                    "tls-version-min": "1.2",
                },
                "disable": True,
            }
        ],
    }
    validate(data)
    commands = interface_commands("vyos", data)["vtun12"]
    expected = {
        "set interfaces openvpn vtun12 mode client",
        "set interfaces openvpn vtun12 device-type tun",
        "set interfaces openvpn vtun12 description 'Lab tunnel'",
        "set interfaces openvpn vtun12 protocol tcp-active",
        "set interfaces openvpn vtun12 local-host 192.0.2.1",
        "set interfaces openvpn vtun12 local-port 1194",
        "set interfaces openvpn vtun12 remote-host edge.example.test",
        "set interfaces openvpn vtun12 remote-port 1195",
        "set interfaces openvpn vtun12 mtu 1400",
        "set interfaces openvpn vtun12 persistent-tunnel",
        "set interfaces openvpn vtun12 encryption cipher aes256",
        "set interfaces openvpn vtun12 encryption data-ciphers aes256gcm",
        "set interfaces openvpn vtun12 encryption data-ciphers chacha20poly1305",
        "set interfaces openvpn vtun12 encryption data-ciphers-fallback aes128gcm",
        "set interfaces openvpn vtun12 hash sha256",
        "set interfaces openvpn vtun12 keep-alive interval 10",
        "set interfaces openvpn vtun12 keep-alive failure-count 3",
        "set interfaces openvpn vtun12 tls certificate EDGE-CERT",
        "set interfaces openvpn vtun12 tls ca-certificate ROOT-CA",
        "set interfaces openvpn vtun12 tls ca-certificate ISSUING-CA",
        "set interfaces openvpn vtun12 tls dh-params EDGE-DH",
        "set interfaces openvpn vtun12 tls auth-key TLS-AUTH",
        "set interfaces openvpn vtun12 tls crypt-key TLS-CRYPT",
        "set interfaces openvpn vtun12 tls peer-fingerprint " + ":".join(["EF"] * 32),
        "set interfaces openvpn vtun12 tls role active",
        "set interfaces openvpn vtun12 tls tls-version-min 1.2",
        "set interfaces openvpn vtun12 disable",
    }
    assert set(commands) == expected
    assert project("\n".join(commands)) == data


def test_all_server_fields_render_to_their_native_leafs():
    data = {
        "profile": "vyos",
        "interface": [
            {
                "name": "vtun20",
                "mode": "server",
                "server-subnet": ["10.20.0.0/24", "2001:db8:20::/64"],
                "server-push-route": ["10.30.0.0/16"],
                "server-topology": "subnet",
                "server-max-connections": 64,
                "reject-unconfigured-clients": True,
            }
        ],
    }
    validate(data)
    commands = interface_commands("vyos", data)["vtun20"]
    assert set(commands) == {
        "set interfaces openvpn vtun20 mode server",
        "set interfaces openvpn vtun20 server subnet 10.20.0.0/24",
        "set interfaces openvpn vtun20 server subnet 2001:db8:20::/64",
        "set interfaces openvpn vtun20 server push-route 10.30.0.0/16",
        "set interfaces openvpn vtun20 server topology subnet",
        "set interfaces openvpn vtun20 server max-connections 64",
        "set interfaces openvpn vtun20 server reject-unconfigured-clients",
    }
    assert project("\n".join(commands)) == data


@pytest.mark.parametrize(
    "field,value",
    [
        ("description", " leading"),
        ("description", "line\nbreak"),
        ("description", "bad;run"),
        ("local-address", "fe80::1%eth0"),
        ("local-host", "fe80::1%eth0"),
        ("cipher", "none"),
        ("cipher", "3des"),
        ("data-ciphers", ["none"]),
        ("data-ciphers", ["3des"]),
    ],
)
def test_rejects_unsafe_text_scoped_ip_and_weak_or_unencrypted_cipher(field, value):
    row = {"name": "vtun12", "mode": "client", field: value}
    with pytest.raises(ConfigError):
        validate({"profile": "vyos", "interface": [row]})


@pytest.mark.parametrize(
    "mode,settings",
    [
        ("client", {"remote-address": ["192.0.2.1"]}),
        ("client", {"local-address": "192.0.2.1"}),
        ("client", {"remote-host": ["192.0.2.500"]}),
        ("site-to-site", {"local-address": "192.0.2.1", "remote-address": ["192.0.2.1"]}),
        ("site-to-site", {"local-address": "2001:db8::1", "remote-address": ["192.0.2.1"]}),
        ("site-to-site", {"local-address": "192.0.2.1", "local-host": "192.0.2.1"}),
        ("server", {"remote-port": 1194}),
        ("server", {"remote-host": ["vpn.example.net"]}),
        ("server", {"protocol": "tcp-active"}),
        ("server", {"keep-alive": {"interval": 5, "failure-count": 1}}),
        ("server", {"keep-alive": {"interval": 500, "failure-count": 100}}),
        ("server", {"server-subnet": ["192.0.2.0/30"]}),
        ("server", {"server-subnet": ["192.0.2.0/25", "192.0.2.128/25"]}),
    ],
)
def test_endpoint_and_server_combinations(mode, settings):
    with pytest.raises(ConfigError):
        validate({"profile": "vyos", "interface": [{"name": "vtun0", "mode": mode, **settings}]})
