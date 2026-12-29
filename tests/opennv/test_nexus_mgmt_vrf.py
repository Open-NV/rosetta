"""NX-OS scoped resolver and existing syslog VRF row regressions."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, management, nexus_mgmt_vrf, parse, translate

ROOT = Path(__file__).parents[2]


def project(text):
    config = {}
    for line in text.splitlines():
        if not management.cli("nxos", config, line):
            raise ConfigError("Unrecognized NX-OS management command")
    management.validate(config)
    return config


def test_research_management_vrf_cases_project_through_distinct_system_fields():
    cases = {
        item["id"]: item for item in json.loads((ROOT / "fixtures/research/nxos.json").read_text())
    }
    dns = cases["nxos-dns-name-server-management-vrf"]
    syslog = cases["nxos-syslog-server-management-vrf"]
    dns_config = project(dns["native"])
    syslog_config = project(syslog["native"])

    assert dns_config == {
        "nxos-name-server": [{"vrf": "management", "address": ["192.0.2.53"]}],
        "domain-name": "lab.example",
    }
    assert syslog_config["log-server"] == [
        {
            "address": "192.0.2.70",
            "severity": 6,
            "facility": "local1",
            "vrf": "management",
        }
    ]
    assert nexus_mgmt_vrf.render(dns_config) == ["ip name-server 192.0.2.53 use-vrf management"]
    assert management.lines("nxos", syslog_config) == [
        "logging server 192.0.2.70 6 facility local1 use-vrf management"
    ]


def test_public_parse_and_translate_preserve_scoped_dns_and_syslog_rows():
    native = (
        "ip name-server 192.0.2.53 2001:db8::53 use-vrf management\n"
        "ip domain-name lab.example\n"
        "logging server 192.0.2.70 6 facility local1 use-vrf management\n"
        "logging server 192.0.2.10"
    )
    candidate = parse("nxos", native)
    system = candidate["opennv-rosetta:device"]["system"]["config"]
    assert system["nxos-name-server"] == [
        {"vrf": "management", "address": ["192.0.2.53", "2001:db8::53"]}
    ]
    assert system["log-server"] == [
        {
            "address": "192.0.2.70",
            "severity": 6,
            "facility": "local1",
            "vrf": "management",
        },
        {"address": "192.0.2.10"},
    ]
    rendered = translate("nxos", candidate)
    assert parse("nxos", rendered) == candidate


@pytest.mark.parametrize(
    "native",
    [
        "ip name-server 192.0.2.1\nip name-server 192.0.2.2 use-vrf management",
        "ip name-server 192.0.2.1 use-vrf management\n"
        "ip name-server 192.0.2.2 use-vrf default\n"
        "ip name-server 192.0.2.3 use-vrf management",
    ],
)
def test_public_parser_rejects_resolver_order_or_scope_loss(native):
    with pytest.raises(ConfigError):
        parse("nxos", native)


def test_scoped_name_servers_allow_multiple_addresses_and_merge_by_vrf():
    config = project(
        "ip name-server 192.0.2.53 2001:db8::53 use-vrf management\n"
        "ip name-server 198.51.100.53 use-vrf management\n"
        "ip name-server 203.0.113.53 use-vrf default"
    )
    assert config["nxos-name-server"] == [
        {
            "vrf": "management",
            "address": ["192.0.2.53", "2001:db8::53", "198.51.100.53"],
        },
        {"vrf": "default", "address": ["203.0.113.53"]},
    ]
    assert nexus_mgmt_vrf.render(config) == [
        "ip name-server 192.0.2.53 2001:db8::53 198.51.100.53 use-vrf management",
        "ip name-server 203.0.113.53 use-vrf default",
    ]


def test_scoped_name_server_grouping_rejects_noncontiguous_vrf_reorder():
    config = {}
    with pytest.raises(ConfigError):
        for line in (
            "ip name-server 192.0.2.53 use-vrf management",
            "ip name-server 198.51.100.53 use-vrf default",
            "ip name-server 203.0.113.53 use-vrf management",
        ):
            management.cli("nxos", config, line)


def test_resolver_limit_and_duplicate_checks_cover_all_scopes():
    config = project(
        "ip name-server 192.0.2.1 192.0.2.2 192.0.2.3 use-vrf management\n"
        "ip name-server 192.0.2.4 192.0.2.5 192.0.2.6 use-vrf default"
    )
    assert sum(len(row["address"]) for row in config["nxos-name-server"]) == 6
    with pytest.raises(ConfigError):
        project(
            "ip name-server 192.0.2.1 192.0.2.2 192.0.2.3 use-vrf management\n"
            "ip name-server 192.0.2.4 192.0.2.5 192.0.2.6 192.0.2.7 use-vrf default"
        )
    with pytest.raises(ConfigError):
        project(
            "ip name-server 192.0.2.1 use-vrf management\nip name-server 192.0.2.1 use-vrf default"
        )
    with pytest.raises(ConfigError):
        project("ip name-server 192.0.2.1\nip name-server 192.0.2.1 use-vrf management")
    with pytest.raises(ConfigError):
        project("ip name-server 192.0.2.1\nip name-server 192.0.2.2 use-vrf management")


def test_unrelated_profiles_keep_their_existing_resolver_cardinality():
    config = {"name-server": [f"192.0.2.{index}" for index in range(1, 9)]}
    management.validate(config)
    assert management.lines("ios", config) == [
        f"ip name-server 192.0.2.{index}" for index in range(1, 9)
    ]


@pytest.mark.parametrize(
    "text",
    [
        "ip name-server 192.0.2.53 192.0.2.53 use-vrf management",
        "ip name-server 192.0.2.53 use-vrf management\n"
        "ip name-server 192.0.2.53 use-vrf management",
        "ip name-server 999.1.1.1 use-vrf management",
        "ip name-server 192.0.2.53 use-vrf all",
        "ip name-server 192.0.2.53 use-vrf management extra",
        "ip name-server 192.0.2.1 192.0.2.2 192.0.2.3 192.0.2.4 "
        "192.0.2.5 192.0.2.6 192.0.2.7 use-vrf management",
    ],
)
def test_bad_or_conflicting_scoped_resolvers_are_rejected(text):
    config = {}
    with pytest.raises(ConfigError):
        for line in text.splitlines():
            if not management.cli("nxos", config, line):
                raise ConfigError("Unrecognized NX-OS management command")
        management.validate(config)


def test_bad_typed_scoped_resolver_rows_fail_closed():
    for config in (
        {"nxos-name-server": [{"vrf": "management", "address": []}]},
        {
            "nxos-name-server": [
                {"vrf": "management", "address": ["192.0.2.53"]},
                {"vrf": "management", "address": ["192.0.2.54"]},
            ]
        },
        {"nxos-name-server": [{"vrf": "management", "address": ["192.0.2.53"], "x": 1}]},
    ):
        with pytest.raises(ConfigError):
            nexus_mgmt_vrf.validate(config)


@pytest.mark.parametrize(
    "native",
    [
        "logging server 192.0.2.70 8 facility local1 use-vrf management",
        "logging server 192.0.2.70 6 facility local8 use-vrf management",
        "logging server 192.0.2.70 6 facility local1 facility local2 use-vrf management",
        "logging server 192.0.2.70 6 use-vrf management use-vrf default",
        "logging server 192.0.2.70 6 facility local8",
        "logging server 999.0.0.1 6 facility local1 use-vrf management",
    ],
)
def test_bad_syslog_scope_facility_and_severity_fail_closed(native):
    with pytest.raises(ConfigError):
        project(native)


def test_existing_syslog_use_vrf_form_remains_unchanged():
    config = project("logging server 192.0.2.70 6 use-vrf management")
    assert config["log-server"] == [{"address": "192.0.2.70", "severity": 6, "vrf": "management"}]
    assert management.lines("nxos", config) == ["logging server 192.0.2.70 6 use-vrf management"]


def test_syslog_server_with_only_address_uses_nxos_elided_defaults():
    config = project("logging server 192.0.2.10")
    assert config["log-server"] == [{"address": "192.0.2.10"}]
    assert management.lines("nxos", config) == ["logging server 192.0.2.10"]


def test_syslog_facility_without_explicit_vrf_uses_the_existing_row():
    config = project("logging server 192.0.2.70 6 facility local1")
    assert config["log-server"] == [{"address": "192.0.2.70", "severity": 6, "facility": "local1"}]
    assert management.lines("nxos", config) == ["logging server 192.0.2.70 6 facility local1"]


def test_duplicate_syslog_server_rows_are_rejected():
    with pytest.raises(ConfigError):
        project(
            "logging server 192.0.2.70 6 use-vrf management\n"
            "logging server 192.0.2.70 5 facility local1 use-vrf management"
        )


def test_nxos_only_fields_do_not_render_as_another_platform():
    config = {
        "log-server": [
            {
                "address": "192.0.2.70",
                "severity": 6,
                "facility": "local1",
                "vrf": "management",
            }
        ]
    }
    with pytest.raises(ConfigError):
        management.lines("ios", config)


def test_nxos_scoped_resolver_and_combined_syslog_attributes_are_nxos_only():
    with pytest.raises(ConfigError):
        management.lines(
            "eos",
            {"nxos-name-server": [{"vrf": "management", "address": ["192.0.2.53"]}]},
        )
    with pytest.raises(ConfigError):
        management.lines(
            "nxos",
            {
                "log-server": [
                    {
                        "address": "192.0.2.70",
                        "severity": 6,
                        "facility": "local1",
                        "vrf": "management",
                        "transport": "udp",
                        "port": 514,
                    }
                ]
            },
        )
    with pytest.raises(ConfigError):
        management.lines(
            "nxos",
            {"log-server": [{"address": "192.0.2.70", "facility": "local1"}]},
        )


def test_nexus_server_limit_and_unrepresentable_combinations():
    rows = [f"logging server 192.0.2.{i} 5" for i in range(1, 10)]
    assert translate("nxos", parse("nxos", "\n".join(rows[:8]) + "\n")).splitlines() == rows[:8]
    with pytest.raises(ConfigError):
        parse("nxos", "\n".join(rows) + "\n")
    for extra in (
        {"sonic-severity": "error"},
        {"all-facilities-level": "warning"},
        {"port": 514, "transport": "udp"},
    ):
        with pytest.raises(ConfigError):
            management.lines(
                "nxos", {"log-server": [{"address": "192.0.2.11", "severity": 5, **extra}]}
            )
    candidate = parse("nxos", rows[0] + "\n")
    for profile in ("ios", "iosxe", "iosxe_sdwan", "iosxr", "eos", "sonic", "vyos"):
        with pytest.raises(ConfigError):
            translate(profile, candidate)


def test_intrinsic_and_externally_defined_nexus_vrf_references():
    from opennv_rosetta.references import check_references

    model = parse(
        "nxos", "ip name-server 192.0.2.54 use-vrf RED\nlogging server 192.0.2.44 5 use-vrf BLUE\n"
    )
    assert {issue.code for issue in check_references(model)} == {
        "nxos-dns-fallback-vrf",
        "nxos-log-server-vrf",
    }
    assert not check_references(model, implicit_vrfs=("RED", "BLUE"))
    assert not check_references(
        parse(
            "nxos",
            "ip name-server 192.0.2.53 use-vrf management\nlogging server 192.0.2.45 6 use-vrf default\n",
        )
    )
