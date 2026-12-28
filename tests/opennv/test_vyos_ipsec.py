"""Offline validation for bounded, non-secret VyOS IPsec support."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate, validate
from opennv_rosetta.vyos_paths import require_valid

BASE = Path(__file__).parents[2]
FIXTURES = BASE / "fixtures/research/vyos.json"


def _research(name):
    return next(x for x in json.loads(FIXTURES.read_text()) if x["id"] == name)


def test_both_existing_ipsec_research_examples_round_trip():
    for name in ("vyos-ipsec-route-based-peer", "vyos-ipsec-policy-tunnel-description"):
        source = _research(name)["native"]
        model = parse("vyos", source)
        assert "vyos-ipsec" in model[ROOT]
        assert parse("vyos", translate("vyos", model)) == model


def test_route_vti_peer_and_policy_selector_shapes_are_typed():
    route = parse("vyos", _research("vyos-ipsec-route-based-peer")["native"])[ROOT]["vyos-ipsec"]
    assert route["disable-route-autoinstall"] is True
    assert route["vti-interface"] == [{"name": "vti10", "address": ["198.51.100.1/30"]}]
    assert route["site-to-site-peer"][0]["certificate"] == "lab-cert"
    policy = parse("vyos", _research("vyos-ipsec-policy-tunnel-description")["native"])[ROOT][
        "vyos-ipsec"
    ]
    assert policy["site-to-site-peer"][0]["tunnel"] == [
        {"name": 10, "local-prefix": "198.51.100.0/24", "remote-prefix": "203.0.113.0/24"}
    ]


def test_group_only_candidate_round_trips_without_peer_or_credentials():
    source = _research("vyos-ipsec-group-only-ikev2")["native"]
    require_valid(source)
    model = parse("vyos", source)
    assert not model[ROOT]["vyos-ipsec"]["site-to-site-peer"]
    assert {x["name"] for x in model[ROOT]["vyos-ipsec"]["ike-group"]} == {"LAB-IKE"}
    assert {x["name"] for x in model[ROOT]["vyos-ipsec"]["esp-group"]} == {"LAB-ESP"}
    assert parse("vyos", translate("vyos", model)) == model


def test_live_candidate_uses_the_same_groups_as_the_documented_case():
    groups = _research("vyos-ipsec-group-only-ikev2")["native"]
    candidate = (BASE / "lab/vyos/ipsec/candidate.set").read_text()
    assert parse("vyos", groups)[ROOT]["vyos-ipsec"] == parse("vyos", candidate)[ROOT]["vyos-ipsec"]


@pytest.mark.parametrize(
    "native",
    [
        "set vpn ipsec authentication psk LAB secret 'example'",
        "set vpn ipsec site-to-site peer LAB authentication rsa local-key KEYREF",
        "set vpn ipsec site-to-site peer LAB authentication x509 certificate 'lab-cert'\nset vpn ipsec site-to-site peer LAB authentication mode 'pre-shared-secret'",
        "set vpn ipsec ike-group LAB proposal 10 encryption '3des'",
        "set vpn ipsec esp-group LAB proposal 10 hash 'sha1'",
        "set vpn ipsec ike-group LAB lifetime 10",
        "set vpn ipsec site-to-site peer LAB local-address '198.51.100.1/24'",
        "set vpn ipsec site-to-site peer LAB tunnel 0 local prefix '198.51.100.0/24'",
        "set interfaces vti vti0 address '198.51.100.1/33'",
        "set vpn ipsec options disable-route-autoinstall\nset vpn ipsec options disable-route-autoinstall",
    ],
)
def test_invalid_or_secret_bearing_native_settings_reject(native):
    with pytest.raises(ConfigError):
        parse("vyos", native)


def test_duplicate_fields_and_incomplete_or_mixed_peer_modes_reject():
    for native in (
        "set vpn ipsec ike-group LAB key-exchange ikev2\nset vpn ipsec ike-group LAB key-exchange ikev1",
        "set vpn ipsec ike-group LAB proposal 10 encryption aes256\nset vpn ipsec ike-group LAB proposal 10 encryption aes128",
        "set vpn ipsec site-to-site peer LAB tunnel 10 local prefix 198.51.100.0/24",
        "set vpn ipsec site-to-site peer LAB vti bind vti0\nset vpn ipsec site-to-site peer LAB tunnel 10 local prefix 198.51.100.0/24\nset vpn ipsec site-to-site peer LAB tunnel 10 remote prefix 203.0.113.0/24",
    ):
        with pytest.raises(ConfigError):
            parse("vyos", native)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda d: d.update(extra="lost"),
        lambda d: d["ike-group"][0].update(key_exchange="ikev2"),
        lambda d: d["ike-group"][0]["proposal"][0].update(encryption="bad"),
        lambda d: d["site-to-site-peer"][0].update(secret="must never be accepted"),
        lambda d: d["site-to-site-peer"][0].update(**{"remote-address": "bad"}),
        lambda d: d["vti-interface"][0].update(address=["192.0.2.1/99"]),
    ],
)
def test_edited_model_rejects_unknown_invalid_and_secret_fields(mutate):
    source = _research("vyos-ipsec-group-only-ikev2")["native"]
    model = parse("vyos", source)[ROOT]["vyos-ipsec"]
    model["site-to-site-peer"] = [{"name": "LAB-PEER", "remote-address": "192.0.2.2"}]
    model["vti-interface"] = [{"name": "vti0", "address": ["192.0.2.1/30"]}]
    mutate(model)
    with pytest.raises(ConfigError):
        validate(model)


def test_device_checks_report_missing_references_and_tunnel_risks():
    source = _research("vyos-ipsec-policy-tunnel-description")["native"]
    result = check_device("vyos", source, readback=translate("vyos", parse("vyos", source)))
    assert result.comparison in {"identical", "equivalent-model"}
    assert {
        "vyos-ipsec-ike-group-reference-unresolved",
        "vyos-ipsec-esp-group-reference-unresolved",
        "vyos-ipsec-public-certificate-reference-unverified",
        "vyos-ipsec-peer-compatibility-and-reachability-review-required",
    } <= set(result.candidate.issues)


def test_vti_dependency_and_route_autoinstall_review_flag():
    source = _research("vyos-ipsec-route-based-peer")["native"].replace(
        "set vpn ipsec options disable-route-autoinstall\n", ""
    )
    model = parse("vyos", source)
    assert (
        "vyos-ipsec-vti-route-autoinstall-review-required"
        in check_device("vyos", source, readback=translate("vyos", model)).candidate.issues
    )


def test_non_vyos_platform_rejects_ipsec_native_configuration():
    with pytest.raises(ConfigError):
        parse("ios", "set vpn ipsec ike-group LAB key-exchange ikev2")
