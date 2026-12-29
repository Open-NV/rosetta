from __future__ import annotations

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.flow_export import Projection, render, validate
from opennv_rosetta.native import inspect


def project(native: str):
    projection = Projection("vyos")
    statements = inspect("vyos", native).statements
    projection.prepare(statements)
    for statement in statements:
        if not projection.consume(statement):
            raise ConfigError("unconsumed VyOS flow statement")
    return projection.data()


def test_ipv4_ipv6_collectors_version_timers_and_sampling_roundtrip_public_api():
    native = """set system flow-accounting netflow interface eth1
set system flow-accounting netflow server 2001:db8::110 port 4739
set system flow-accounting netflow server 192.0.2.110 source-address 192.0.2.1
set system flow-accounting netflow server 2001:db8::111 source-interface eth2
set system flow-accounting netflow version 10
set system flow-accounting netflow active-timeout 30
set system flow-accounting netflow inactive-timeout 15
set system flow-accounting netflow sampling-rate 1000
"""
    data = parse("vyos", native)
    flow = data[ROOT]["flow-export"]
    assert flow["version"] == 10
    assert flow["active-timeout"] == 30
    assert flow["inactive-timeout"] == 15
    assert flow["sampling-rate"] == 1000
    assert flow["flow-collector"] == [
        {"flow-address": "2001:db8::110", "port": 4739},
        {"flow-address": "192.0.2.110", "source-address": "192.0.2.1"},
        {"flow-address": "2001:db8::111", "source-interface": "eth2"},
    ]
    rendered = translate("vyos", data)
    assert parse("vyos", rendered) == data
    assert (
        "set system flow-accounting netflow server 192.0.2.110 source-address 192.0.2.1" in rendered
    )
    assert (
        "set system flow-accounting netflow server 2001:db8::111 source-interface eth2" in rendered
    )


def test_omitted_version_and_port_remain_omitted_and_render_roundtrips():
    native = """set system flow-accounting netflow interface eth0
set system flow-accounting netflow server 192.0.2.10
"""
    data = parse("vyos", native)
    flow = data[ROOT]["flow-export"]
    assert "version" not in flow
    assert flow["flow-collector"] == [{"flow-address": "192.0.2.10"}]
    rendered = translate("vyos", data)
    assert "version 9" not in rendered
    assert "port 2055" not in rendered
    assert parse("vyos", rendered) == data


@pytest.mark.parametrize(
    "native",
    [
        "set system flow-accounting netflow server 192.0.2.10 port 1024",
        "set system flow-accounting netflow server 192.0.2.10 port 65536",
        "set system flow-accounting netflow version 11",
        "set system flow-accounting netflow active-timeout 2147483648",
        "set system flow-accounting netflow inactive-timeout -1",
        "set system flow-accounting netflow sampling-rate 4294967296",
        "set system flow-accounting netflow server 2001:db8::10 source-address 192.0.2.1",
        "set system flow-accounting netflow server 192.0.2.10 source-address 192.0.2.1\n"
        "set system flow-accounting netflow server 192.0.2.10 source-interface eth0",
    ],
)
def test_invalid_vyos_netflow_values_and_source_scopes_are_rejected(native):
    # Parsing a standalone leaf is intentionally incomplete and fails model validation.
    with pytest.raises(ConfigError):
        project(
            "set system flow-accounting netflow interface eth0\n"
            "set system flow-accounting netflow server 192.0.2.10 port 2055\n" + native
        )


@pytest.mark.parametrize(
    "field, value",
    [
        ("active-timeout", 0),
        ("active-timeout", 2147483647),
        ("inactive-timeout", 0),
        ("sampling-rate", 0),
        ("sampling-rate", 4294967295),
        ("max-flows", 0),
        ("max-flows", 4294967295),
    ],
)
def test_documented_numeric_boundaries_are_accepted_and_rendered(field, value):
    native = (
        "set system flow-accounting netflow interface eth0\n"
        "set system flow-accounting netflow server 192.0.2.10 port 2055\n"
        f"set system flow-accounting netflow {field} {value}\n"
    )
    flow = project(native)
    assert flow[field] == value
    assert project(render("vyos", flow)) == flow


def test_typed_model_rejects_malformed_export_shapes():
    base = {
        "profile": "vyos",
        "version": 10,
        "flow-interface": [{"flow-name": "eth0"}],
        "flow-collector": [{"flow-address": "2001:db8::10", "port": 4739}],
    }
    validate(base)
    for changed in (
        {**base, "sampling-rate": True},
        {**base, "active-timeout": "30"},
        {**base, "flow-collector": [{"flow-address": "2001:db8::10", "port": 1000}]},
        {
            **base,
            "flow-collector": [{"flow-address": "192.0.2.10", "source-address": "2001:db8::1"}],
        },
        {**base, "flow-interface": []},
        {**base, "flow-collector": [base["flow-collector"][0], base["flow-collector"][0]]},
        {
            **base,
            "flow-collector": [
                {"flow-address": "2001:db8::10"},
                {"flow-address": "2001:0db8:0:0:0:0:0:10"},
            ],
        },
        {**base, "flow-collector": [{"flow-address": "2001:db8::10", "source-address": "ff02::1"}]},
        {**base, "flow-collector": [{"flow-address": "2001:db8::10", "source-address": "::"}]},
        {
            **base,
            "flow-collector": [{"flow-address": "192.0.2.10", "source-address": "255.255.255.255"}],
        },
        {
            **base,
            "flow-collector": [
                {"flow-address": "192.0.2.10", "source-address": "192.0.2.1"},
                {"flow-address": "192.0.2.10", "source-interface": "eth0"},
            ],
        },
        {
            **base,
            "flow-collector": [
                {
                    "flow-address": "2001:db8::10",
                    "source-address": "2001:db8::1",
                    "source-interface": "eth0",
                }
            ],
        },
        {**base, "flow-interface": [{"flow-name": "eth0"}, {"flow-name": "eth0"}]},
        {**base, "engine-id": 42},
        {**base, "engine-id": "256:0"},
        {**base, "vrf": "eth0"},
        {**base, "vrf": "brfoo"},
        {**base, "vrf": "this-name-is-longer-than-15"},
        {**base, "max-flows": -1},
        {**base, "enable-egress": False},
    ):
        with pytest.raises(ConfigError):
            validate(changed)


@pytest.mark.parametrize(
    ("version", "engine_id"),
    [(5, "100"), (5, "1:2"), (9, "4294967295"), (10, "4294967295")],
)
def test_engine_id_values_are_version_scoped_and_order_independent(version, engine_id):
    native = (
        "set system flow-accounting netflow interface eth0\n"
        "set system flow-accounting netflow server 192.0.2.10 port 2055\n"
        f"set system flow-accounting netflow engine-id {engine_id}\n"
        f"set system flow-accounting netflow version {version}\n"
    )
    flow = project(native)
    candidate = parse("vyos", native)
    assert candidate[ROOT]["flow-export"] == flow
    assert parse("vyos", translate("vyos", candidate)) == candidate
    assert flow["engine-id"] == engine_id
    assert flow["version"] == version
    assert project(render("vyos", flow)) == flow


def test_vyos_vrf_name_checks_follow_the_pinned_interface_validator():
    flow = project(
        "set system flow-accounting netflow interface eth0\n"
        "set system flow-accounting netflow server 192.0.2.10\n"
        "set system flow-accounting vrf local-vrf\n"
    )
    assert flow["vrf"] == "local-vrf"


def test_remaining_vyos_flow_accounting_controls_and_ipv6_source_roundtrip():
    native = """set system flow-accounting netflow interface eth0
set system flow-accounting netflow server 2001:db8::10 port 4739
set system flow-accounting netflow server 2001:db8::10 source-address 2001:db8::1
set system flow-accounting netflow max-flows 2000000
set system flow-accounting enable-egress
set system flow-accounting vrf mgmt
"""
    flow = project(native)
    assert flow["max-flows"] == 2000000
    assert flow["enable-egress"] is True
    assert flow["vrf"] == "mgmt"
    assert flow["flow-collector"] == [
        {"flow-address": "2001:db8::10", "port": 4739, "source-address": "2001:db8::1"}
    ]
    assert project(render("vyos", flow)) == flow


def test_vyos_interface_names_use_linux_interface_syntax():
    flow = project(
        "set system flow-accounting netflow interface br10.20\n"
        "set system flow-accounting netflow server 192.0.2.10 source-interface br10.20\n"
    )
    assert flow["flow-interface"] == [{"flow-name": "br10.20"}]
    assert flow["flow-collector"] == [{"flow-address": "192.0.2.10", "source-interface": "br10.20"}]


@pytest.mark.parametrize(
    "native",
    [
        "set system flow-accounting netflow interface eth0\n"
        "set system flow-accounting netflow server 192.0.2.10 port 2055\n"
        "set system flow-accounting netflow max-flows 4294967296",
        "set system flow-accounting netflow interface eth0\n"
        "set system flow-accounting netflow server 192.0.2.10 port 2055\n"
        "set system flow-accounting netflow engine-id 4294967296",
        "set system flow-accounting netflow interface eth0\n"
        "set system flow-accounting netflow server 192.0.2.10 port 2055\n"
        "set system flow-accounting netflow version 5\n"
        "set system flow-accounting netflow engine-id 256",
        "set system flow-accounting netflow interface eth0\n"
        "set system flow-accounting netflow server 2001:db8::10\n"
        "set system flow-accounting netflow server 2001:db8::10 source-address ff02::1",
        "set system flow-accounting netflow interface eth0\n"
        "set system flow-accounting netflow server 2001:db8::10\n"
        "set system flow-accounting netflow server 2001:db8::10 source-address 192.0.2.1",
    ],
)
def test_remaining_vyos_ranges_and_ipv6_sources_fail_closed(native):
    with pytest.raises(ConfigError):
        project(native)


def test_duplicate_vyos_scalar_set_paths_are_rejected():
    prefix = (
        "set system flow-accounting netflow interface eth0\n"
        "set system flow-accounting netflow server 192.0.2.10 port 2055\n"
    )
    for duplicate in (
        "set system flow-accounting enable-egress\nset system flow-accounting enable-egress\n",
        "set system flow-accounting vrf mgmt\nset system flow-accounting vrf blue\n",
    ):
        with pytest.raises(ConfigError):
            project(prefix + duplicate)


def test_source_only_collector_does_not_create_duplicate_declaration():
    from opennv_rosetta import check_device

    prefix = "set system flow-accounting netflow interface eth0\n"
    server = "set system flow-accounting netflow server 2001:db8::9"
    cfg = prefix + server + " source-interface eth1\nset system flow-accounting vrf mgmt\n"
    model = parse("vyos", cfg)
    rendered = translate("vyos", model)
    assert rendered.count(server) == 1
    assert parse("vyos", rendered) == model
    check = check_device("vyos", cfg).candidate
    assert {issue.code for issue in check.unresolved} == {
        "flow-export-vrf",
        "flow-interface",
        "flow-collector-source",
    }
    scoped = (
        "set interfaces ethernet eth0 description INPUT\nset interfaces ethernet eth1 description SOURCE\nset interfaces ethernet eth1 vrf mgmt\n"
        + cfg
    )
    assert not check_device("vyos", scoped, implicit_vrfs=("mgmt",)).candidate.unresolved
    for second in ("", " port 2055", " source-interface eth1"):
        with pytest.raises(ConfigError):
            parse("vyos", prefix + server + "\n" + server + second + "\n")
