from __future__ import annotations

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, bmp, management, parse
from opennv_rosetta.flow_export import (
    Projection,
    interface_lines,
    interface_names,
    render,
    validate,
)
from opennv_rosetta.native import inspect


def project(profile, text):
    statements = inspect(profile, text).statements
    result = Projection(profile)
    result.prepare(statements)
    for statement in statements:
        if result.consume(statement):
            continue
        if profile == "iosxe_sdwan" and statement.command == "policy":
            # The shared SD-WAN projection owns this parent; this unit test
            # checks only the flow-visibility children handled here.
            continue
        if statement.command.startswith(("interface ", "ip routing", "ip address ")):
            continue
        raise ConfigError(f"unconsumed flow-export statement: {statement.command}")
    return result.data()


IOS = """ip flow-export destination 192.0.2.50 2055
ip flow-export version 9
interface GigabitEthernet0/0
 ip flow ingress
"""

IOSXE = """flow record LAB-RECORD
 match ipv4 source address
 match ipv4 destination address
 collect counter packets
 collect counter bytes
flow exporter LAB-EXPORT
 destination 192.0.2.50
 transport udp 2055
 export-protocol netflow-v9
flow monitor LAB-MONITOR
 record LAB-RECORD
 exporter LAB-EXPORT
interface GigabitEthernet0/0
 ip flow monitor LAB-MONITOR input
"""

SDWAN = """policy
 flow-visibility
 flow-visibility-ipv6
"""

NXOS = """feature netflow
flow exporter LAB-EXPORT
 destination 192.0.2.30
 source loopback0
 transport udp 2055
 version 9
  template data timeout 600
flow record LAB-IPV4
 match ipv4 source address
 match ipv4 destination address
 match transport source-port
 match transport destination-port
 collect counter bytes long
 collect counter packets long
flow monitor LAB-MONITOR
 record LAB-IPV4
 exporter LAB-EXPORT
interface ethernet 1/32
 ip flow monitor LAB-MONITOR input
"""

XR = """flow exporter-map LAB-EXPORTER
 destination 192.0.2.50
 source Loopback0
 transport udp 2055
 version v9
sampler-map LAB-SAMPLER
 random 1 out-of 32000
flow monitor-map LAB-MONITOR
 record ipv4
 exporter-map LAB-EXPORTER
interface HundredGigE 0/0/0/18
 flow datalinkframesection monitor LAB-MONITOR sampler LAB-SAMPLER ingress
"""

EOS = """interface Loopback0
   ip address 192.0.2.1/32
!
ip routing
flow tracking sampled
   sample 1024
   tracker LAB-SAMPLED
      exporter LAB-EXPORT
         collector 192.0.2.200 port 4739
         local interface Loopback0
         template interval 60000
!
interface Ethernet1
   flow tracker sampled LAB-SAMPLED
"""

VYOS = """set system flow-accounting netflow interface eth1
set system flow-accounting netflow server 192.0.2.110 port 2055
set system flow-accounting netflow version 9
"""


@pytest.mark.parametrize(
    ("profile", "native", "bound"),
    [
        ("ios", IOS, {"GigabitEthernet0/0"}),
        ("iosxe", IOSXE, {"GigabitEthernet0/0"}),
        ("iosxe_sdwan", SDWAN, set()),
        ("nxos", NXOS, {"Ethernet1/32"}),
        ("iosxr", XR, {"HundredGigE0/0/0/18"}),
        ("eos", EOS, {"Ethernet1"}),
        ("vyos", VYOS, {"eth1"}),
    ],
)
def test_profile_examples_parse_and_render(profile, native, bound):
    data = project(profile, native)
    assert data["profile"] == profile
    assert interface_names(data) == bound
    rendered = render(profile, data)
    validate(data)
    if profile == "iosxe_sdwan":
        assert rendered == "policy\n flow-visibility\n flow-visibility-ipv6\n"
    elif profile == "ios" and "legacy-export" in data:
        assert "ip flow-export version 9\n" in rendered
    else:
        assert rendered.endswith("\n")
    for name in bound:
        if profile != "vyos":
            assert interface_lines(profile, name, data)


def test_xr_flow_binding_lookup_accepts_both_interface_spellings():
    compact = "HundredGigE0/0/0/18"
    spaced = "HundredGigE 0/0/0/18"
    data = project("iosxr", XR)
    assert project("iosxr", XR.replace(spaced, compact)) == data
    assert interface_lines("iosxr", spaced, data) == interface_lines("iosxr", compact, data)
    assert interface_lines("iosxr", compact, data)
    assert not interface_lines("iosxr", "HundredGigE0/0/0/19", data)


def test_xr_prepare_separates_netflow_from_sflow():
    xr_flow = Projection("iosxr")
    flow_statements = inspect("iosxr", XR).statements
    xr_flow.prepare(flow_statements)
    assert xr_flow._xr_mode == "netflow"
    sflow = """flow exporter-map LAB-SFLOW-EXP
 version sflow v5
flow monitor-map LAB-SFLOW-MON
 record sflow
"""
    xr_sflow = Projection("iosxr")
    xr_sflow.prepare(inspect("iosxr", sflow).statements)
    assert xr_sflow._xr_mode == "sflow"
    for stmt in inspect("iosxr", sflow).statements:
        assert xr_sflow.consume(stmt) is False
    with pytest.raises(ConfigError):
        project("iosxr", XR + sflow)


@pytest.mark.parametrize(
    ("profile", "native"),
    [
        ("iosxe", IOSXE.replace("destination 192.0.2.50", "destination 192.0.2.50;reload")),
        ("nxos", NXOS.replace("flow monitor LAB-MONITOR", "flow monitor bad/name")),
        ("iosxr", XR.replace("random 1 out-of 32000", "random 0 out-of 32000")),
        ("eos", EOS.replace("collector 192.0.2.200 port 4739", "collector 239.0.0.1 port 4739")),
        ("vyos", VYOS.replace("port 2055", "port 65536")),
        ("iosxe_sdwan", SDWAN.replace("flow-visibility-ipv6", "flow-visibility ipv6")),
    ],
)
def test_invalid_syntax_or_values_rejected(profile, native):
    with pytest.raises(ConfigError):
        project(profile, native)


def test_validation_rejects_profile_crossing_duplicate_and_bad_model():
    data = project("iosxe", IOSXE)
    with pytest.raises(ConfigError):
        render("nxos", data)
    malformed = {**data, "flow-monitor": [*data["flow-monitor"], data["flow-monitor"][0]]}
    with pytest.raises(ConfigError):
        validate(malformed)
    with pytest.raises(ConfigError):
        interface_lines("iosxe", "GigabitEthernet0/0;shutdown", data)


def test_all_mapped_research_examples_are_consumed():
    root = Path(__file__).parents[2] / "fixtures/research"
    for profile in ("ios", "iosxe", "iosxe_sdwan", "nxos", "iosxr", "eos", "vyos"):
        rows = json.loads((root / f"{profile}.json").read_text(encoding="utf-8"))
        for row in rows:
            if row.get("feature") != "netflow-and-ipfix":
                continue
            statements = inspect(profile, row["native"]).statements
            projection = Projection(profile)
            projection.prepare(statements)
            system = {}
            monitoring = bmp.Projection()
            for statement in statements:
                if projection.consume(statement):
                    continue
                # Combined VyOS captures also carry system and BMP settings.
                # Require the owning parser to consume each non-flow statement.
                if profile == "vyos" and (
                    management.vyos(system, statement.fields) or monitoring.vyos(statement.fields)
                ):
                    continue
                if profile == "iosxe_sdwan" and statement.command == "policy":
                    continue
                if statement.command.startswith(("interface ", "ip routing", "ip address ")):
                    continue
                raise AssertionError(
                    f"{row['id']} left flow syntax unconsumed: {statement.command}"
                )
            flow = projection.data()
            if profile == "vyos":
                device = parse(profile, row["native"])["opennv-rosetta:device"]
                assert device["flow-export"] == flow
                assert device.get("system", {}).get("config", {}) == system
                assert device.get("routing", {}).get("bmp") == monitoring.data(profile)
