import shlex
from types import SimpleNamespace

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.vyos_edge_services import Projection, render, validate


def stmt(line):
    return SimpleNamespace(fields=tuple(shlex.split(line)), index=1)


WEBPROXY = [
    "set service webproxy default-port 3128",
    "set service webproxy listen-address 192.0.2.1",
    "set service webproxy domain-block example.invalid",
    "set service webproxy reply-block-mime application/x-msdownload",
]

RA = [
    "set vpn ipsec remote-access pool RA-POOL-V4 prefix 198.51.100.0/24",
    "set vpn ipsec remote-access pool RA-POOL-V6 prefix 2001:db8:100::/64",
    "set vpn ipsec remote-access connection RA authentication local-id 192.0.2.1",
    "set vpn ipsec remote-access connection RA authentication server-mode x509",
    "set vpn ipsec remote-access connection RA authentication x509 ca-certificate lab-ca",
    "set vpn ipsec remote-access connection RA authentication x509 certificate lab-server",
    "set vpn ipsec remote-access connection RA esp-group RA-ESP",
    "set vpn ipsec remote-access connection RA ike-group RA-IKE",
    "set vpn ipsec remote-access connection RA local-address 192.0.2.1",
    "set vpn ipsec remote-access connection RA pool RA-POOL-V4",
    "set vpn ipsec remote-access connection RA pool RA-POOL-V6",
]


def project(commands):
    p = Projection("vyos")
    for command in commands:
        assert p.consume(stmt(command))
    return p


def test_webproxy_domain_block_and_reply_filter_round_trip():
    data = project(WEBPROXY).data()
    validate(data)
    assert data["webproxy"] == {
        "listen-address": [{"address": "192.0.2.1"}],
        "domain-block": ["example.invalid"],
        "reply-block-mime": ["application/x-msdownload"],
        "default-port": 3128,
    }
    output = render("vyos", data)
    assert render("vyos", project(output.strip().splitlines()).data()) == output


def test_webproxy_nontransparent_listener_and_scoped_port():
    commands = [
        "set service webproxy listen-address 192.0.2.1 disable-transparent",
        "set service webproxy listen-address 192.0.2.1 port 8080",
    ]
    data = project(commands).data()
    assert data["webproxy"]["listen-address"] == [
        {"address": "192.0.2.1", "disable-transparent": True, "port": 8080}
    ]


def test_x509_ikev2_ipv4_ipv6_remote_access_pools_round_trip():
    data = project(RA).data()
    validate(data)
    assert data["ipsec-remote-access"]["connection"] == [
        {
            "name": "RA",
            "pool": ["RA-POOL-V4", "RA-POOL-V6"],
            "local-id": "192.0.2.1",
            "server-mode": "x509",
            "ca-certificate": ["lab-ca"],
            "certificate": "lab-server",
            "esp-group": "RA-ESP",
            "ike-group": "RA-IKE",
            "local-address": "192.0.2.1",
        }
    ]
    output = render("vyos", data)
    assert render("vyos", project(output.strip().splitlines()).data()) == output


def test_documented_source_webproxy_sample_is_valid_syntax():
    data = project(
        [
            "set service webproxy listen-address 192.0.2.1",
            "set service webproxy default-port 3128",
            "set service webproxy domain-block example.invalid",
        ]
    ).data()
    validate(data)


@pytest.mark.parametrize(
    "command",
    [
        "set service webproxy authentication ldap password secret",
        "set service webproxy authentication ldap bind-dn CN=proxy",
        "set vpn ipsec remote-access connection RA authentication pre-shared-secret secret",
        "set vpn ipsec remote-access connection RA authentication x509 passphrase secret",
        "set vpn ipsec remote-access connection RA authentication ppk id keyref",
        "set vpn ipsec remote-access connection RA extended-scripts on-up /tmp/run",
    ],
)
def test_secrets_and_activation_scripts_are_rejected(command):
    with pytest.raises(ConfigError):
        Projection("vyos").consume(stmt(command))


def test_l2tp_legacy_transport_is_not_consumed():
    assert not Projection("vyos").consume(
        stmt("set vpn l2tp remote-access client-ip-pool LAB-USERS range 192.0.2.20-192.0.2.60")
    )


@pytest.mark.parametrize(
    "command",
    [
        "set service webproxy default-port 0",
        "set service webproxy listen-address 192.0.2.1 port 65536",
        "set service webproxy domain-block https://example.invalid",
        "set service webproxy reply-block-mime broken",
        "set vpn ipsec remote-access pool V4 prefix 198.51.100.1/24",
    ],
)
def test_malformed_service_values_fail_closed(command):
    with pytest.raises(ConfigError):
        Projection("vyos").consume(stmt(command))


def test_remote_access_requires_pool_references_to_resolve_and_match_families():
    p = project(RA)
    p.connections["RA"]["pool"].append("MISSING")
    with pytest.raises(ConfigError):
        validate(p.data())
    data = project(RA).data()
    data["ipsec-remote-access"]["connection"][0]["pool"] = ["RA-POOL-V4", "RA-POOL-V4"]
    with pytest.raises(ConfigError):
        validate(data)


def test_remote_access_requires_certificate_auth_and_nonsecret_complete_fields():
    data = project(RA).data()
    del data["ipsec-remote-access"]["connection"][0]["certificate"]
    with pytest.raises(ConfigError):
        validate(data)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda d: d["webproxy"].update(extra="lost"),
        lambda d: d["ipsec-remote-access"]["connection"][0].update(password="bad"),
        lambda d: d["ipsec-remote-access"]["pool"][0].update(family="ipv6"),
    ],
)
def test_model_mutations_fail_closed(mutate):
    data = project(WEBPROXY + RA).data()
    mutate(data)
    with pytest.raises(ConfigError):
        validate(data)
