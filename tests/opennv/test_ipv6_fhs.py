"""Documented IPv6 RA Guard and EOS IPv6 address-locking projection."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, parse, translate
from opennv_rosetta.ipv6_fhs import Projection, interface_commands, render, validate
from opennv_rosetta.native import inspect
from opennv_rosetta.references import check_references

FIXTURE_CASES = [
    ("ios", "ios-ipv6-fhs"),
    ("iosxe", "iosxe-ipv6-first-hop-security"),
    ("nxos", "nxos-ra-guard"),
    ("eos", "eos-ipv6-address-locking-port"),
]
TRACKING_CASE = ("iosxe", "iosxe-endpoint-tracking-policy-stub")


def _fixture(profile: str, case_id: str) -> str:
    path = Path(__file__).parents[2] / "fixtures/research" / f"{profile}.json"
    return next(row["native"] for row in json.loads(path.read_text()) if row["id"] == case_id)


@pytest.mark.parametrize(("profile", "case_id"), FIXTURE_CASES)
def test_existing_fhs_cases_parse_and_translate_without_loss(profile: str, case_id: str) -> None:
    native = _fixture(profile, case_id)
    candidate = parse(profile, native)
    assert "ipv6-first-hop-security" in candidate[ROOT]
    rendered = translate(profile, candidate)
    assert parse(profile, rendered) == candidate


@pytest.mark.parametrize(("profile", "case_id"), FIXTURE_CASES[:3])
def test_cisco_policy_and_binding_are_scoped(profile: str, case_id: str) -> None:
    statements = inspect(profile, _fixture(profile, case_id)).statements
    projection = Projection(profile)
    for statement in statements:
        projection.consume(statement)
    tree = projection.data()
    validate(tree)
    assert tree["ra-policy"][0]["device-role"] == "host"
    assert interface_commands(profile, tree)[tree["ra-binding"][0]["interface"]] == [
        f"ipv6 nd raguard attach-policy {tree['ra-binding'][0]['policy']}"
    ]
    assert render(profile, tree).endswith("device-role host\n")


def test_nxos_monitor_role_is_preserved() -> None:
    native = "ipv6 nd raguard policy LAB-MONITOR\n device-role monitor\n"
    candidate = parse("nxos", native)
    assert candidate[ROOT]["ipv6-first-hop-security"]["ra-policy"] == [
        {"name": "LAB-MONITOR", "device-role": "monitor"}
    ]
    assert parse("nxos", translate("nxos", candidate)) == candidate


def test_unused_ra_guard_policy_is_a_valid_definition() -> None:
    validate({"profile": "ios", "ra-policy": [{"name": "EDGE", "device-role": "host"}]})


def test_eos_ipv6_address_locking_retains_explicit_family() -> None:
    profile, case_id = FIXTURE_CASES[-1]
    candidate = parse(profile, _fixture(profile, case_id))
    tree = candidate[ROOT]["ipv6-first-hop-security"]
    assert tree["address-locking"] == [{"interface": "Ethernet27/1", "ipv6": True}]
    assert interface_commands(profile, tree)["Ethernet27/1"] == [
        "address locking",
        " address-family ipv6",
    ]


def test_unattached_iosxe_device_tracking_policy_is_preserved_as_a_stub() -> None:
    profile, case_id = TRACKING_CASE
    native = _fixture(profile, case_id)
    candidate = parse(profile, native)
    tree = candidate[ROOT]["ipv6-first-hop-security"]
    assert tree["device-tracking-policy"] == [{"name": "LAB-TRACK"}]
    assert parse(profile, translate(profile, candidate)) == candidate


def test_closed_world_references_check_policy_attachment_interface() -> None:
    native = _fixture("ios", "ios-ipv6-fhs")
    candidate = parse("ios", native)
    assert check_references(candidate) == ()
    device = candidate[ROOT]
    device["interfaces"]["interface"] = []
    assert {issue.code for issue in check_references(candidate)} == {"ipv6-ra-interface"}


@pytest.mark.parametrize(
    ("profile", "native"),
    [
        ("ios", "ipv6 nd raguard policy EDGE\n device-role host\n device-role router"),
        ("iosxe", "ipv6 nd raguard policy EDGE\n device-role monitor"),
        (
            "nxos",
            "ipv6 nd raguard policy EDGE\n device-role host\ninterface Ethernet1/1\n ipv6 nd raguard attach-policy MISSING",
        ),
        ("eos", "interface Ethernet1/1\n address locking\n  address-family ipv4"),
        ("eos", "interface Ethernet1/1\n address locking"),
        (
            "eos",
            "interface Ethernet1/1\n address locking\n  address-family ipv6\n  address-family ipv4",
        ),
        ("iosxe", "device-tracking policy LAB\n device-role host"),
    ],
)
def test_unsupported_role_duplicate_or_unresolved_policy_rejected(
    profile: str, native: str
) -> None:
    with pytest.raises(ConfigError):
        parse(profile, native)


@pytest.mark.parametrize(
    "tree",
    [
        {
            "profile": "ios",
            "ra-binding": [{"interface": "Loopback42", "policy": "EDGE"}],
        },
        {
            "profile": "eos",
            "address-locking": [{"interface": "Ethernet1/1", "ipv6": False}],
        },
        {
            "profile": "vyos",
            "address-locking": [{"interface": "Ethernet1/1", "ipv6": True}],
        },
        {
            "profile": "nxos",
            "ra-policy": [{"name": "EDGE", "device-role": "host", "unknown": "discard"}],
            "ra-binding": [{"interface": "Ethernet1/1", "policy": "EDGE"}],
        },
        {
            "profile": "iosxe",
            "device-tracking-policy": [{"name": "LAB", "limit": 5}],
        },
    ],
)
def test_typed_tree_rejects_incomplete_or_unrepresentable_shapes(tree: dict) -> None:
    with pytest.raises(ConfigError):
        validate(tree)


def test_vyos_router_advertisement_lifetime_is_not_guard() -> None:
    with pytest.raises(ConfigError):
        Projection("vyos")


@pytest.mark.parametrize("platform", ["nxos", "eos"])
def test_large_switch_indexes_all_bindings_once(platform, monkeypatch):
    from opennv_rosetta import ipv6_fhs

    lines = ["ipv6 nd raguard policy ACCESS", " device-role host"] if platform == "nxos" else []
    ports = {f"Ethernet{slot}/{port}" for slot in range(1, 9) for port in range(1, 49)}
    for name in sorted(ports):
        lines.extend([f"interface {name}", " description CONNECTED"])
        if platform == "nxos":
            lines.append(" ipv6 nd raguard attach-policy ACCESS")
        else:
            lines.extend([" address locking", "  address-family ipv6"])
    model = parse(platform, "\n".join(lines) + "\n")
    calls = []

    def counted(profile, settings):
        result = interface_commands(profile, settings)
        calls.append(set(result))
        return result

    monkeypatch.setattr(ipv6_fhs, "interface_commands", counted)
    output = translate(platform, model)
    assert calls == [ports]
    assert output.count("interface Ethernet") == len(ports)
    assert parse(platform, output) == model


@pytest.mark.parametrize("role", ["switch", "monitor"])
def test_nexus_role_does_not_carry_into_unsupported_profile(role):
    native = f"ipv6 nd raguard policy LAB\n device-role {role}\n"
    result = parse("nxos", native)
    assert parse("nxos", translate("nxos", result)) == result
    for platform in ("ios", "iosxe"):
        with pytest.raises(ConfigError):
            parse(platform, native)
        result[ROOT]["ipv6-first-hop-security"]["profile"] = platform
        with pytest.raises(ConfigError):
            translate(platform, result)


def test_readback_cannot_certify_ra_filtering():
    from opennv_rosetta import check_device

    native = _fixture("nxos", "nxos-ra-guard")
    report = check_device("nxos", native, readback=native)
    assert not report.passed_offline_checks
    assert "ipv6-first-hop-enforcement-review-required" in report.candidate.issues
