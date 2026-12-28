import pytest

from opennv_rosetta import managed_services
from opennv_rosetta.model import ConfigError
from opennv_rosetta.native import inspect

BASE = {
    "profile": "iosxe_sdwan",
    "service-chain": [
        {
            "name": "SC1",
            "vrf": "101",
            "enabled": False,
            "tracking": True,
            "chain-service": [
                {
                    "type": "firewall",
                    "sequence": 100,
                    "pair-count": 1,
                    "chain-endpoint": [
                        {
                            "role": "active",
                            "direction": "tx",
                            "family": "ipv4",
                            "address": "10.0.0.1",
                            "interface-type": "GigabitEthernet",
                            "interface-name": "1",
                        }
                    ],
                },
                {
                    "type": "netsvc1",
                    "sequence": 200,
                    "pair-count": 1,
                    "chain-endpoint": [
                        {
                            "role": "active",
                            "direction": "tx",
                            "family": "ipv6",
                            "address": "2001:db8::2",
                            "interface-type": "TenGigabitEthernet",
                            "interface-name": "0/0/0",
                            "endpoint-tracker": "service-tracker",
                        }
                    ],
                },
            ],
        }
    ],
}


def _project(text):
    projection = managed_services.Projection("iosxe_sdwan")
    for statement in inspect("iosxe_sdwan", text).statements:
        projection.consume(statement)
    return projection.data()


def test_chain_definition_round_trips_in_sequence_order():
    rendered = managed_services.render_definitions("iosxe_sdwan", BASE)
    assert "sequence 100" in rendered and "sequence 200" in rendered
    assert "active tx ipv4 10.0.0.1 GigabitEthernet 1" in rendered
    assert _project(rendered) == BASE


def test_appqoe_native_setting_round_trips():
    data = {"profile": "iosxe_sdwan", "appqoe": {"tcp-optimization": True}}
    assert _project(managed_services.render_definitions("iosxe_sdwan", data)) == data
    disabled = {"profile": "iosxe_sdwan", "appqoe": {"tcp-optimization": False}}
    assert _project(managed_services.render_definitions("iosxe_sdwan", disabled)) == disabled


@pytest.mark.parametrize("name", ["FILTER-A", "SC0", "SC17", "sc1", "SC01", "SC1 extra"])
def test_only_documented_chain_names_are_accepted(name):
    data = {"profile": "iosxe_sdwan", "service-chain": [{**BASE["service-chain"][0], "name": name}]}
    with pytest.raises(ConfigError):
        managed_services.validate(data)


@pytest.mark.parametrize(
    "kind,name",
    [
        ("POS", "0/0"),
        ("Serial", "0/0/0"),
        ("GigabitEthernet", "1 shutdown"),
        ("GigabitEthernet", "1/../2"),
        ("GigabitEthernet", "1;reload"),
    ],
)
def test_handoff_rejects_non_ethernet_or_unsafe_interface(kind, name):
    data = {
        "profile": "iosxe_sdwan",
        "service-chain": [
            {
                "name": "SC1",
                "vrf": "101",
                "chain-service": [
                    {
                        "type": "firewall",
                        "sequence": 1,
                        "pair-count": 1,
                        "chain-endpoint": [
                            {
                                "role": "active",
                                "direction": "tx",
                                "family": "ipv4",
                                "address": "192.0.2.1",
                                "interface-type": kind,
                                "interface-name": name,
                            }
                        ],
                    }
                ],
            }
        ],
    }
    with pytest.raises(ConfigError):
        managed_services.validate(data)


def test_appqoe_conflicts_with_service_chaining():
    with pytest.raises(ConfigError, match="does not support AppQoE"):
        managed_services.validate({**BASE, "appqoe": {"tcp-optimization": True}})


def test_invalid_order_duplicate_keys_and_bad_address_fail_closed():
    for candidate in (
        {**BASE, "service-chain": BASE["service-chain"] * 2},
        {
            "profile": "iosxe_sdwan",
            "service-chain": [
                {
                    **BASE["service-chain"][0],
                    "chain-service": [
                        *BASE["service-chain"][0]["chain-service"],
                        BASE["service-chain"][0]["chain-service"][0],
                    ],
                }
            ],
        },
        {
            "profile": "iosxe_sdwan",
            "service-chain": [
                {
                    **BASE["service-chain"][0],
                    "chain-service": [
                        {**BASE["service-chain"][0]["chain-service"][0], "sequence": 0},
                    ],
                }
            ],
        },
    ):
        with pytest.raises(ConfigError):
            managed_services.validate(candidate)


def test_ssl_proxy_safe_settings_render_round_trips_without_certificate_values():
    data = {
        "profile": "iosxe_sdwan",
        "ssl-proxy": {
            "enabled": True,
            "minimum-tls-version": "tlsv1.2",
            "failure-mode": "close",
            "certificate-revocation-check": "ocsp",
            "untrusted-certificate": "drop",
        },
    }
    rendered = managed_services.render_definitions("iosxe_sdwan", data)
    assert _project(rendered) == data
    for unsafe in ("ca-cert-bundle file.pem", "ca-tp-label local-ca", "rsa-key-modulus 4096"):
        projection = managed_services.Projection("iosxe_sdwan")
        stmts = inspect("iosxe_sdwan", "sslproxy\n " + unsafe).statements
        projection.consume(stmts[0])
        with pytest.raises(ConfigError):
            projection.consume(stmts[1])


def test_tls_range_and_profile_are_closed():
    with pytest.raises(ConfigError):
        managed_services.Projection("iosxe")
    for value in ("tlsv1.3", "SSLv3", "tlsv1.2;reload"):
        with pytest.raises(ConfigError):
            managed_services.validate(
                {
                    "profile": "iosxe_sdwan",
                    "ssl-proxy": {"enabled": True, "minimum-tls-version": value},
                }
            )


def test_bare_sdwan_header_not_consumed():
    projection = managed_services.Projection("iosxe_sdwan")
    assert not projection.consume(inspect("iosxe_sdwan", "sdwan").statements[0])


def test_review_reports_manager_and_external_dependencies():
    assert (
        "managed-service-chain-manager-policy-vpn-and-reachability-review-required"
        in managed_services.review(BASE)
    )
    assert "managed-service-endpoint-tracker-routing-review-required" in managed_services.review(
        BASE
    )
    assert "managed-appqoe-peer-and-traffic-policy-review-required" in managed_services.review(
        {"profile": "iosxe_sdwan", "appqoe": {"tcp-optimization": True}}
    )
