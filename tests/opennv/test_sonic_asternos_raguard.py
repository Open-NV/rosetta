"""Offline checks for AsterNOS Routing & Gateway (AsterNOS-VPP) RA Guard."""

from __future__ import annotations

import json
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta.model import ConfigError
from opennv_rosetta.sonic_asternos_raguard import ROOT, parse, render

FIXTURE = Path(__file__).parents[2] / "fixtures/distribution/sonic-asternos-raguard.json"
CASES = json.loads(FIXTURE.read_text())


@pytest.mark.parametrize("case", CASES, ids=lambda case: case["id"])
def test_documented_asternos_raguard_cases_round_trip(case):
    assert case["id"].startswith("sonic-asternos-raguard-")
    assert case["feature"] == "IPv6 first-hop security"
    assert case["profile"] == "asternos-routing-gateway-v6.1"
    assert case["source"].startswith("https://docs.asternos.com/routing/")
    parsed = parse(case["native"])
    assert parsed == case["expected"]
    assert render(parsed).rstrip("\n") == case["native"]
    assert parse(render(parsed)) == parsed
    assert case["release_context"] and case["scope"] and case["assumption"] and case["verification"]


def test_fixture_has_at_least_fourteen_unique_examples():
    assert len(CASES) >= 14
    assert len({case["native"] for case in CASES}) == len(CASES)


@pytest.mark.parametrize(
    "native",
    [
        "",
        "vlan 0\n raguard policy router-pref-max medium",
        "vlan 4095\n raguard policy router-pref-max medium",
        "vlan 100\nraguard policy router-pref-max medium",
        "vlan 100\n raguard policy prefix",
        "vlan 100\n raguard policy prefix 2001:db8::/129",
        "vlan 100\n raguard policy src-ip 192.0.2.1",
        "vlan 100\n raguard policy src-ip fe80::1,",
        "vlan 100\n raguard policy src-mac 00:00:01:02:03:0g",
        "vlan 100\n raguard policy hop-limit-high 256",
        "vlan 100\n raguard policy hop-limit-low -1",
        "vlan 100\n raguard policy managed-flag true",
        "vlan 100\n raguard policy router-pref-max urgent",
        "interface ethernet 0\n raguard role user",
        "interface ethernet 10000\n raguard role router",
        "interface ethernet 1\n raguard role trusted",
        "interface ethernet 1\n raguard role user\n raguard role router",
        "vlan 100",
        "vlan 100\n raguard policy prefix 2001:db8::/64\nvlan 100\n raguard policy src-ip fe80::1",
        "interface ethernet 1\n raguard role user\ninterface ethernet 1\n raguard role router",
        "interface Ethernet1\n raguard role user",
        "vlan 100\n raguard role user",
        "interface ethernet 1\n raguard policy router-pref-max medium",
        "vlan 100\n raguard policy src-ip fe80::1\n raguard policy src-ip fe80::2",
        "no raguard role user",
        "vlan 100\n no raguard policy param src-ip",
        "vlan 100\n no raguard policy",
        "show raguard policy",
        "show raguard role",
        "vlan 100\n raguard policy router-pref-max medium\n exit",
        "vlan 100\n raguard policy router-pref-max medium\n private-token",
    ],
)
def test_parser_rejects_bad_or_out_of_subset_forms(native):
    with pytest.raises(ConfigError):
        parse(native)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda value: value.update(extra="x"),
        lambda value: value[ROOT].update(profile="asternos-enterprise-v6"),
        lambda value: value[ROOT]["vlan"].append({"id": 115, "policy": {"router-pref-max": "low"}}),
        lambda value: value[ROOT]["vlan"][0].update(id=4095),
        lambda value: value[ROOT]["vlan"][0]["policy"].update(**{"src-ip": ["192.0.2.1"]}),
        lambda value: value[ROOT]["vlan"][0]["policy"].update(**{"src-mac": ["not-a-mac"]}),
        lambda value: value[ROOT]["vlan"][0]["policy"].update(**{"prefix": ["2001:db8::/129"]}),
        lambda value: value[ROOT]["vlan"][0]["policy"].update(**{"hop-limit-high": 256}),
        lambda value: value[ROOT]["vlan"][0]["policy"].update(**{"managed-flag": "true"}),
        lambda value: value[ROOT]["interface"][0].update(role="trusted"),
        lambda value: value[ROOT]["interface"][0].update(name="Ethernet0"),
        lambda value: value[ROOT]["interface"].append({"name": "Ethernet2", "role": "router"}),
        lambda value: value[ROOT]["vlan"][0]["policy"].clear(),
        lambda value: value[ROOT].clear(),
    ],
)
def test_render_rejects_mutated_or_unrepresentable_candidate(mutate):
    candidate = deepcopy(CASES[-1]["expected"])
    mutate(candidate)
    with pytest.raises(ConfigError):
        render(candidate)


def test_role_semantics_and_hybrid_policy_scope_are_explicit():
    role_cases = {case["id"].rsplit("-", 1)[-1]: case for case in CASES if "-role-" in case["id"]}
    assert set(role_cases) == {"user", "router", "hybrid"}
    assert role_cases["user"]["expected"][ROOT]["interface"][0]["role"] == "user"
    assert role_cases["router"]["expected"][ROOT]["interface"][0]["role"] == "router"
    assert role_cases["hybrid"]["expected"][ROOT]["interface"][0]["role"] == "hybrid"
    assert "membership is outside this model" in CASES[-1]["assumption"]
