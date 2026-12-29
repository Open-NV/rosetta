"""IOS XR DHCP snooping bridge-domain trust and reference checks."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta.native import inspect
from opennv_rosetta.xr_snoop import Projection, render, validate

ROOT = Path(__file__).parents[2]
SOURCE = """dhcp ipv4
 profile CLIENT snoop
 profile SERVER snoop
  trusted
l2vpn
 bridge group CAMPUS
  bridge-domain USERS
   dhcp ipv4 snoop profile CLIENT
   interface GigabitEthernet0/0/0/1
    dhcp ipv4 snoop profile CLIENT
   interface GigabitEthernet0/0/0/2
    dhcp ipv4 snoop profile SERVER
"""


def project(text):
    projection = Projection("iosxr")
    unconsumed = []
    for statement in inspect("iosxr", text).statements:
        if not projection.consume(statement):
            unconsumed.append(statement)
    return projection.data(), unconsumed


def test_research_case_is_typed_and_round_trips():
    cases = json.loads((ROOT / "fixtures/research/iosxr.json").read_text())
    native = next(
        case["native"] for case in cases if case["id"] == "iosxr-dhcp-snooping-bridge-domain"
    )
    data, unconsumed = project(native)
    assert not unconsumed
    assert data["profile"] == "iosxr"
    assert [row["name"] for row in data["snoop-profile"]] == ["LAB-UNTRUSTED", "LAB-TRUSTED"]
    assert data["bridge-group"][0]["bridge-domain"][0]["attachment-circuit"][1] == {
        "interface": "HundredGigE0/0/0/1",
        "snoop-profile": "LAB-TRUSTED",
    }
    assert render("iosxr", data) == native.rstrip() + "\n"


def test_multiple_groups_domains_and_trusted_port_overrides():
    data, left = project(SOURCE)
    assert left == []
    domain = data["bridge-group"][0]["bridge-domain"][0]
    assert domain["snoop-profile"] == "CLIENT"
    assert [port["snoop-profile"] for port in domain["attachment-circuit"]] == ["CLIENT", "SERVER"]
    assert project(render("iosxr", data))[0] == data


def test_explicit_port_profile_may_repeat_the_bridge_domain_default():
    data, _ = project(SOURCE)
    data["bridge-group"][0]["bridge-domain"][0]["attachment-circuit"][1]["snoop-profile"] = "CLIENT"
    # Still needs a trusted port; put SERVER on the second bridge port.
    data["bridge-group"][0]["bridge-domain"][0]["attachment-circuit"][0]["snoop-profile"] = "SERVER"
    validate(data)


def test_profile_named_trusted_without_the_vendor_trusted_command_rejects():
    malformed = SOURCE.replace(" profile SERVER snoop\n  trusted\n", " profile SERVER snoop\n")
    with pytest.raises(ConfigError, match="trusted server-facing"):
        project(malformed)


@pytest.mark.parametrize(
    "mutate",
    [
        lambda d: d["bridge-group"][0]["bridge-domain"][0].update({"snoop-profile": "MISSING"}),
        lambda d: d["bridge-group"][0]["bridge-domain"][0].update({"snoop-profile": "SERVER"}),
        lambda d: d["bridge-group"][0]["bridge-domain"][0]["attachment-circuit"][1].update(
            {"snoop-profile": "MISSING"}
        ),
        lambda d: d["bridge-group"][0]["bridge-domain"][0]["attachment-circuit"].pop(),
    ],
)
def test_invalid_or_unresolved_trust_references_fail(mutate):
    data, _ = project(SOURCE)
    mutate(data)
    with pytest.raises(ConfigError):
        validate(data)


def test_trusted_profile_must_be_used_by_at_least_one_port():
    data, _ = project(SOURCE)
    data["bridge-group"][0]["bridge-domain"][0]["attachment-circuit"][1]["snoop-profile"] = "CLIENT"
    with pytest.raises(ConfigError, match="trusted server-facing"):
        validate(data)


@pytest.mark.parametrize(
    "interface", ["Bundle-Ether10", "GigabitEthernet0/0/0/1.10", "BVI10", "PW-Ether10"]
)
def test_non_physical_ethernet_ports_reject(interface):
    data, _ = project(SOURCE)
    data["bridge-group"][0]["bridge-domain"][0]["attachment-circuit"][0]["interface"] = interface
    with pytest.raises(ConfigError):
        validate(data)


def test_unrelated_bridge_commands_remain_unconsumed():
    text = SOURCE + "   split-horizon group\n"
    projection = Projection("iosxr")
    residual = [s.command for s in inspect("iosxr", text).statements if not projection.consume(s)]
    assert residual == ["split-horizon group"]


def test_duplicate_trust_setting_rejects():
    with pytest.raises(ConfigError):
        project(SOURCE.replace("  trusted\n", "  trusted\n  trusted\n"))
