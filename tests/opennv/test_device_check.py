"""Readback comparisons run strict checks on both inputs and emit no values."""

import json
import sys
from dataclasses import asdict
from pathlib import Path

import pytest

from opennv_rosetta import PLATFORMS, ConfigError, check_device, parse, translate
from opennv_rosetta.cli import main

BASE = Path(__file__).parents[2] / "fixtures"
SONIC = {c["id"]: c["native"] for c in json.loads((BASE / "research/sonic.json").read_text())}


@pytest.mark.parametrize("profile", PLATFORMS)
def test_composite_devices_are_locally_resolved_and_canonical(profile):
    ext = {"vyos": "set", "sonic": "json"}.get(profile, "cfg")
    source = (BASE / f"devices/{profile}.{ext}").read_text()
    if profile == "iosxr":
        # XR frame MTU requires a hardware review even on identical input.
        # Keep this positive composite check focused on the other settings.
        full = check_device(profile, source, readback=translate(profile, parse(profile, source)))
        assert full.comparison == "equivalent-model" and not full.passed_offline_checks
        assert full.candidate.statements == full.readback.statements == 50
        assert full.candidate.round_trip and full.readback.round_trip
        assert not full.candidate.unresolved and not full.readback.unresolved
        assert (
            full.candidate.issues
            == full.readback.issues
            == ("iosxr-mtu-platform-and-encapsulation-review-required",)
        )
        assert source.count(" mtu 1500\n") == 1
        source = source.replace(" mtu 1500\n", "")
    offline = check_device(profile, source)
    assert offline.passed_offline_checks and offline.candidate.statements
    assert offline.comparison == "not-requested" and offline.readback is None
    assert check_device(profile, source, readback=source).comparison == "identical"
    native = translate(profile, parse(profile, source))
    result = check_device(profile, source, readback=native)
    assert result.passed_offline_checks and result.comparison in ("identical", "equivalent-model")
    assert not result.candidate.unresolved
    assert not result.changed_fields and not offline.changed_fields
    assert not result.readback.issues


def test_two_different_valid_snapshots_do_not_pass():
    result = check_device("iosxe", "hostname alpha", readback="hostname bravo")
    assert result.candidate.passed and result.readback.passed
    assert not result.passed_offline_checks and result.comparison == "different"
    assert result.changed_fields == ("system/config/hostname",)
    assert "alpha" not in str(result) and "bravo" not in str(result)


def test_changed_fields_omit_values_and_row_identifiers_and_group_repeated_edits():
    a = (
        "interface Ethernet71\n description PRIVATE-A\n!\n"
        "interface Ethernet72\n description PRIVATE-B\n!\n"
    )
    b = a.replace("PRIVATE", "HIDDEN")
    changed = check_device("eos", a, readback=b)
    assert changed.changed_fields == ("interfaces/interface/config/description",)
    c = b.replace("Ethernet72", "Ethernet73")
    renamed = check_device("eos", a, readback=c)
    assert renamed.changed_fields == (
        "interfaces/interface",
        "interfaces/interface/config/description",
    )
    assert check_device("eos", c, readback=a).changed_fields == renamed.changed_fields
    for word in ("PRIVATE", "HIDDEN", "Ethernet71", "Ethernet72", "Ethernet73"):
        assert word not in json.dumps(asdict(renamed))


def test_invalid_inputs_are_not_equal_even_if_their_native_text_is_identical():
    native = "hostname alpha\nhostname bravo\n"
    result = check_device("ios", native, readback=native)
    assert not result.candidate.round_trip and not result.readback.round_trip
    assert not result.passed_offline_checks and result.comparison == "unavailable"


@pytest.mark.parametrize(
    "profile,native",
    [
        ("ios", "!\n"),
        ("iosxr", ""),
        ("sonic", "{}"),
        ("vyos", "\n"),
        ("eos", "username MARKER secret MARKER"),
        ("sonic", '{"PORT":{"Ethernet0":{}},"PORT":{}}'),
        ("nxos", "interface Ethernet1/9\n bogus MARKER\n"),
    ],
)
def test_invalid_empty_or_incomplete_readbacks_cannot_pass(profile, native):
    result = check_device(profile, native, readback=native)
    assert result.comparison == "unavailable" and not result.passed_offline_checks
    assert not result.changed_fields
    assert "MARKER" not in json.dumps(asdict(result))


@pytest.mark.parametrize(
    "name,code",
    [
        ("sonic-frr-passive-false", "false-passive-rendered-enabled"),
        ("sonic-frr-vrf-isolation", "child-repeated-across-vrfs"),
        ("sonic-nat44-pool-pat", "sonic-unfiltered-nat-binding"),
        ("sonic-nat44-twice-id", "sonic-nat-activation-unconfirmed"),
    ],
)
def test_known_sonic_hazards_override_equality(name, code):
    source = SONIC[name]
    result = check_device("sonic", source, readback=source)
    assert result.comparison == "identical"
    assert not result.passed_offline_checks
    assert code in result.candidate.issues and code in result.readback.issues


@pytest.mark.parametrize("name", ["syslog", "lldp"])
def test_normalized_sonic_captures_are_not_identical(name):
    source = BASE / f"captures/sonic/campaigns/sonic-extra-20/sonic-system-{name}.json"
    info = json.loads(source.read_text())
    report = check_device(
        "sonic",
        json.dumps(info["expected_config"]),
        readback=json.dumps(info["sanitized_readback_config"]),
    )
    assert report.passed_offline_checks and report.comparison == "equivalent-model"
    assert info["status"] != "passed"


def test_missing_references_block_whole_device_even_when_both_inputs_match():
    native = "ip nat inside source list MISSING pool UNRESOLVED overload"
    result = check_device("ios", native, readback=native)
    assert result.comparison == "identical"
    assert not result.passed_offline_checks
    assert {r.code for r in result.candidate.unresolved} == {"nat-access-list", "nat-address-pool"}
    assert "MISSING" not in str(result) and "UNRESOLVED" not in str(result)


def test_xr_export_policy_removal_is_visible_without_exposing_values():
    native = (BASE / "devices/iosxr.cfg").read_text()
    recorded = native.replace("route-policy LAB-EXPORT\n", "route-policy OTHER\n")
    result = check_device("iosxr", native, readback=recorded)
    assert result.candidate.round_trip and result.readback.round_trip
    assert (
        result.candidate.issues
        == result.readback.issues
        == ("iosxr-mtu-platform-and-encapsulation-review-required",)
    )
    assert not result.candidate.unresolved
    assert result.comparison == "different" and not result.passed_offline_checks
    assert [r.code for r in result.readback.unresolved] == ["bgp-route-policy"]
    assert "OTHER" not in str(result)


@pytest.mark.parametrize("name", ["ios", "iosxe", "iosxe_sdwan"])
def test_privilege_fragments_cannot_pass_as_complete_accounts(name):
    result = check_device(name, "username SAMPLE privilege 5")
    assert result.candidate.issues == ("incomplete-account-metadata",)
    assert not result.passed_offline_checks


def test_explicit_implicit_vrfs_are_narrowly_scoped():
    native = "ip route vrf RED 203.0.113.0 255.255.255.0 Null0"
    assert not check_device("iosxe", native, implicit_vrfs=("BLUE",)).passed_offline_checks
    assert check_device("iosxe", native, implicit_vrfs=("RED",)).passed_offline_checks
    with pytest.raises(ConfigError):
        check_device("iosxe", native, implicit_vrfs="RED")


def test_cli_does_not_copy_files_paths_or_values(monkeypatch, capsys, tmp_path):
    path = tmp_path / "MARKER"
    path.write_text("hostname MARKER")
    args = ["rosetta", "check-device", "ios", str(path), "--readback", str(path)]
    monkeypatch.setattr(sys, "argv", args)
    main()
    stdout = capsys.readouterr().out
    assert json.loads(stdout)["passed_offline_checks"] and "MARKER" not in stdout
    path.write_text("username LAB secret MARKER")
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 1
    stdout = capsys.readouterr().out
    assert not json.loads(stdout)["passed_offline_checks"] and "MARKER" not in stdout
    path.unlink()
    with pytest.raises(SystemExit) as error:
        main()
    assert error.value.code == 2 and "MARKER" not in capsys.readouterr().err
