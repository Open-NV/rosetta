"""Focused tests for DNS resolver and forwarding projections."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import parse, translate
from opennv_rosetta.dns import Projection, render, validate
from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect

ROOT = Path(__file__).parents[2]


def project(profile, text):
    p = Projection(profile)
    for statement in inspect(profile, text).statements:
        p.consume(statement)
    return p.data()


CASES = []
for platform in ("ios", "iosxe", "eos", "vyos"):
    for case in json.loads((ROOT / "fixtures" / "research" / f"{platform}.json").read_text()):
        if case["id"] in {
            "ios-dns-proxy-cache-forwarder",
            "iosxe-dns-forwarding",
            "eos-dns-proxy-disable",
            "vyos-dns-forwarding",
            "vyos-dns-forwarding-restricted",
        }:
            CASES.append((platform, case))


@pytest.mark.parametrize(
    "profile,case", CASES, ids=lambda x: x.get("id", "platform") if isinstance(x, dict) else x
)
def test_existing_dns_cases_are_typed_and_round_trip(profile, case):
    data = project(profile, case["native"])
    assert data and data["profile"] == profile
    assert parse(profile, case["native"])["opennv-rosetta:device"]["dns"] == data
    assert project(profile, render(profile, data)) == data
    assert translate(profile, parse(profile, case["native"]))


def test_ios_xe_host_mapping_coexists_with_management_resolvers():
    text = "ip domain lookup\nip name-server 192.0.2.53 2001:db8::53\nip host app.lab.example.invalid 192.0.2.80\n"
    candidate = parse("iosxe", text)
    device = candidate["opennv-rosetta:device"]
    assert device["dns"]["lookup"] is True
    assert device["dns"]["dns-host-map"] == [
        {"sequence": 1, "name": "app.lab.example.invalid", "address": "192.0.2.80"}
    ]
    assert device["system"]["config"]["name-server"] == ["192.0.2.53", "2001:db8::53"]
    assert "ip name-server" in translate("iosxe", candidate)


@pytest.mark.parametrize(
    "command,enabled",
    [("ip dns server", True), ("no ip dns server", False)],
)
def test_ios_xe_local_dns_server_and_resolver_are_separate_projections(command, enabled):
    candidate = parse("iosxe", f"ip name-server 192.0.2.53\n{command}\n")
    device = candidate["opennv-rosetta:device"]
    assert device["dns"]["server-enabled"] is enabled
    assert device["system"]["config"]["name-server"] == ["192.0.2.53"]
    rendered = translate("iosxe", candidate)
    assert rendered.count("ip name-server 192.0.2.53") == 1
    assert rendered.count(command) == 1
    assert project("iosxe", rendered) == device["dns"]


def test_ios_xe_conflicting_local_dns_server_states_are_rejected():
    with pytest.raises(ConfigError):
        parse("iosxe", "ip dns server\nno ip dns server\n")


def test_eos_resolver_and_proxy_are_separate_projections():
    text = "ip name-server vrf default 192.0.2.101 priority 1\nno ip domain proxy\n"
    candidate = parse("eos", text)
    device = candidate["opennv-rosetta:device"]
    assert device["dns"]["proxy-enabled"] is False
    assert device["system"]["config"]["scoped-resolver"] == [
        {"vrf": "default", "address": "192.0.2.101", "priority": 1}
    ]
    rendered = translate("eos", candidate)
    assert rendered.count("ip name-server") == 1
    assert rendered.count("no ip domain proxy") == 1


def test_ios_local_dns_server_and_resolver_are_separate_projections():
    candidate = parse("ios", "ip name-server 192.0.2.53\nip dns server\n")
    device = candidate["opennv-rosetta:device"]
    assert device["dns"]["server-enabled"] is True
    assert device["system"]["config"]["name-server"] == ["192.0.2.53"]
    assert translate("ios", candidate).count("ip name-server 192.0.2.53") == 1


def test_stored_eos_system_resolver_remains_in_management_projection():
    case = next(
        item
        for item in json.loads((ROOT / "fixtures/research/eos.json").read_text())
        if item["id"] == "eos-system-domain-resolver"
    )
    candidate = parse("eos", case["native"])
    device = candidate["opennv-rosetta:device"]
    assert "dns" not in device
    assert len(device["system"]["config"]["scoped-resolver"]) == 2
    rendered = translate("eos", candidate)
    assert rendered.count("ip name-server") == 2


def test_vyos_forwarding_requires_listener_and_allow_list():
    text = "set service dns forwarding listen-address 192.0.2.1\nset service dns forwarding allow-from 192.0.2.0/24\nset service dns forwarding name-server 192.0.2.53\nset service dns forwarding no-serve-rfc1918\n"
    data = project("vyos", text)
    assert data["forwarding"]["no-serve-rfc1918"] is True
    assert project("vyos", render("vyos", data)) == data


@pytest.mark.parametrize(
    "profile,text",
    [
        ("iosxe", "ip host --bad 192.0.2.1\n"),
        ("iosxe", "ip host lab.example.invalid 192.0.2.1 192.0.2.2\n"),
        ("iosxe", "ip name-server 999.0.0.1\n"),
        ("eos", "ip domain proxy maybe\n"),
        ("vyos", "set service dns forwarding allow-from 192.0.2.0/24\n"),
        (
            "vyos",
            "set service dns forwarding no-serve-rfc1918\nset service dns forwarding no-serve-rfc1918\n",
        ),
    ],
)
def test_malformed_or_ambiguous_native_is_rejected(profile, text):
    with pytest.raises(ConfigError):
        parse(profile, text)


def test_model_rejects_cross_profile_and_bad_rows():
    bad = {"profile": "ios", "name-server": ["192.0.2.53"]}
    with pytest.raises(ConfigError):
        validate(bad)
    with pytest.raises(ConfigError):
        render("eos", {"profile": "ios", "lookup": True})
    with pytest.raises(ConfigError):
        validate(
            {
                "profile": "iosxe",
                "dns-host-map": [
                    {"sequence": 1, "name": "app.example.invalid", "address": "2001:0db8::53"}
                ],
            }
        )


@pytest.mark.parametrize(
    "profile,config",
    [
        ("ios", "ip dns server"),
        ("eos", "ip domain proxy"),
        (
            "vyos",
            "set service dns forwarding listen-address '192.0.2.1'\nset service dns forwarding allow-from '192.0.2.0/24'\nset service dns forwarding name-server '198.51.100.53'",
        ),
    ],
)
def test_dns_forwarding_requires_explicit_listener_review(profile, config):
    from opennv_rosetta import check_device

    report = check_device(profile, config, readback=config)
    assert report.comparison == "identical"
    assert "dns-listener-and-client-scope-review-required" in report.candidate.issues
    assert not report.passed_offline_checks


@pytest.mark.parametrize("client", ["192.0.2.0", "192.0.2.0/0.0.0.255", "fe80::%eth1/64"])
def test_vyos_dns_client_network_requires_explicit_unscoped_prefix(client):
    with pytest.raises(ConfigError):
        parse(
            "vyos",
            f"set service dns forwarding listen-address 192.0.2.1\nset service dns forwarding allow-from {client}\nset service dns forwarding name-server 198.51.100.53\n",
        )
