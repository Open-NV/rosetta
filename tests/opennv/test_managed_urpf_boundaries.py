"""Managed cEdge uRPF remains distinct from autonomous IOS XE support."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ConfigError, inspect, parse, translate

ROOT = Path(__file__).parents[2]
FIXTURE = ROOT / "fixtures/research/iosxe_sdwan.json"
FIXTURE_ID = "iosxe-sdwan-urpf-cli-addon-defect-reproducer"
NATIVE_COMMAND = "ip verify unicast source reachable-via any allow-default"


def native_fixture() -> str:
    rows = json.loads(FIXTURE.read_text(encoding="utf-8"))
    return next(row["native"] for row in rows if row["id"] == FIXTURE_ID)


def test_autonomous_iosxe_typed_urpf_is_not_managed_cedge_support():
    native = native_fixture()
    autonomous = parse("iosxe", native)
    assert parse("iosxe", translate("iosxe", autonomous)) == autonomous
    interface = autonomous["opennv-rosetta:device"]["interfaces"]["interface"][0]
    assert interface["name"] == "GigabitEthernet0/0/1"
    assert interface["config"]["urpf"]["ipv4"] == {
        "mode": "loose",
        "allow-default": True,
    }
    with pytest.raises(ConfigError, match="outside the typed profile"):
        parse("iosxe_sdwan", native)


def test_native_only_fixture_is_exact_inspectable_input_not_qualified_evidence():
    native = native_fixture()
    statements = inspect("iosxe_sdwan", native).statements
    assert [statement.command for statement in statements] == [
        "interface GigabitEthernet0/0/1",
        NATIVE_COMMAND,
    ]
    row = next(
        row for row in json.loads(FIXTURE.read_text(encoding="utf-8")) if row["id"] == FIXTURE_ID
    )
    assert row["feature"] == "reverse-path-validation"
    assert "native fragment has no qualified typed renderer" in row["assumption"]
    assert "198.51.100.0/24" not in native


def test_synthetic_manager_success_without_command_readback_does_not_confirm_urpf():
    template = native_fixture()
    # This is a negative fixture only: the secondary bug report describes a
    # successful Manager push followed by a missing command in both readbacks.
    manager_status = "Configuration push successful"
    readback = "interface GigabitEthernet0/0/1\n description synthetic readback\n"
    assert manager_status.endswith("successful")
    assert NATIVE_COMMAND not in readback
    readback_model = parse("iosxe_sdwan", readback)
    canonical_readback = translate("iosxe_sdwan", readback_model)
    assert "description synthetic readback" in canonical_readback
    assert NATIVE_COMMAND not in canonical_readback
    with pytest.raises(ConfigError, match="outside the typed profile"):
        parse("iosxe_sdwan", template)


def test_autonomous_urpf_candidate_cannot_be_retargeted_to_managed_cedge():
    native = "interface GigabitEthernet0/0/1\n ip verify unicast source reachable-via rx\n"
    autonomous = parse("iosxe", native)
    with pytest.raises(ConfigError):
        translate("iosxe_sdwan", autonomous)
    with pytest.raises(ConfigError, match="outside the typed profile"):
        parse("iosxe_sdwan", native)
