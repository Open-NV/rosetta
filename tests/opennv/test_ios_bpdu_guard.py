"""BPDU Guard on physical IOS and autonomous XE switchports."""

import json
from pathlib import Path

import pytest

from opennv_rosetta import ROOT, ConfigError, check_device, parse, translate
from opennv_rosetta.model import merge

BASE = Path(__file__).resolve().parents[2] / "fixtures/research"
HEADER = "interface GigabitEthernet1/0/10\n switchport mode access\n"
ENABLED = " spanning-tree bpduguard enable\n"
DISABLED = " spanning-tree bpduguard disable\n"


def port(candidate):
    return candidate[ROOT]["interfaces"]["interface"][0]["config"]


def test_original_ios_edge_guard_fragment():
    rows = json.loads((BASE / "ios.json").read_text())
    (case,) = (item for item in rows if item["id"] == "ios-stp-edge-guard")
    record = parse("ios", case["native"])
    assert port(record)["edge-port"] is True
    assert port(record)["ios-bpdu-guard"] == {"profile": "ios", "enabled": True}
    assert parse("ios", translate("ios", record)) == record


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize("mode", ["access", "trunk"])
@pytest.mark.parametrize("state", ["enable", "disable"])
def test_guard_is_independent_of_portfast(profile, mode, state):
    rows = json.loads((BASE / f"{profile}.json").read_text())
    (case,) = (item for item in rows if item["id"] == f"{profile}-guard-{mode}-{state}-explicit")
    record = parse(profile, case["native"])
    assert port(record)["ios-bpdu-guard"] == {"profile": profile, "enabled": state == "enable"}
    assert "edge-port" not in port(record)
    output = translate(profile, record)
    assert "portfast" not in output and output.count("spanning-tree bpduguard ") == 1
    assert parse(profile, output) == record
    omitted = output.replace(f" spanning-tree bpduguard {state}\n", "")
    assert "ios-bpdu-guard" not in port(parse(profile, omitted))
    report = check_device(profile, case["native"], readback=omitted)
    assert report.comparison == "different"
    assert (
        "ios-bpdu-guard-port-role-defaults-and-recovery-review-required" in report.candidate.issues
    )


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
@pytest.mark.parametrize(
    "invalid",
    [
        HEADER + ENABLED + ENABLED,
        HEADER + DISABLED + ENABLED,
        HEADER + " spanning-tree bpduguard default\n",
        HEADER + " no spanning-tree bpduguard\n",
        HEADER + " no switchport\n" + ENABLED,
        "interface GigabitEthernet1/0/10\n" + ENABLED,
        HEADER.replace("GigabitEthernet1/0/10", "Loopback1") + ENABLED,
        HEADER.replace("GigabitEthernet1/0/10", "Port-channel5") + ENABLED,
        HEADER + " channel-group 5 mode active\n" + ENABLED,
    ],
)
def test_guard_scope_and_duplicates(profile, invalid):
    with pytest.raises(ConfigError):
        parse(profile, invalid)


@pytest.mark.parametrize("profile", ["ios", "iosxe"])
def test_guard_has_no_implicit_merge_or_platform_translation(profile):
    on = parse(profile, HEADER + ENABLED)
    off = parse(profile, HEADER + DISABLED)
    with pytest.raises(ConfigError):
        merge(on, off)
    for other in {"ios", "iosxe", "iosxe_sdwan", "eos", "nxos", "iosxr", "vyos", "sonic"} - {
        profile
    }:
        with pytest.raises(ConfigError):
            translate(other, on)
