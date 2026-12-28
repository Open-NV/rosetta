"""VyOS bonding mode and member settings round-trip as an interface aggregate."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from opennv_rosetta import PLATFORMS, ROOT, ConfigError, parse, translate, validate
from opennv_rosetta.device_check import check_device
from opennv_rosetta.vyos_paths import require_valid

FIXTURES = json.loads(Path("fixtures/research/vyos.json").read_text())


def by_id(case_id):
    return next(row["native"] for row in FIXTURES if row["id"] == case_id)


def bond(candidate):
    return candidate[ROOT]["interfaces"]["interface"][0]["config"]["vyos-bonding"]


def test_existing_lacp_and_active_backup_examples_round_trip():
    for case_id in ("vyos-bond-lacp", "vyos-more-bond-active-backup"):
        candidate = parse("vyos", by_id(case_id))
        rendered = translate("vyos", candidate)
        assert require_valid(rendered).valid
        assert parse("vyos", rendered) == candidate
        cfg = candidate[ROOT]["interfaces"]["interface"][0]["config"]
        assert cfg["address"]
        assert len(cfg["vyos-bonding"]["bond-member"]) == 2


@pytest.mark.parametrize(
    ("mode", "settings"),
    [
        (
            "802.3ad",
            "hash-policy layer3+4\nlacp-rate fast\nmin-links 1\nsystem-mac 02:00:00:00:00:01",
        ),
        ("active-backup", "primary eth3"),
    ],
)
def test_documented_bond_options(mode, settings):
    text = "".join(
        f"set interfaces bonding bond4 {line}\n"
        for line in (
            f"mode {mode}",
            "member interface eth2",
            "member interface eth3",
            *settings.splitlines(),
            "address 2001:db8:44::1/64",
            "description 'LAB BOND'",
        )
    )
    candidate = parse("vyos", text)
    rendered = translate("vyos", candidate)
    assert require_valid(rendered).valid
    assert parse("vyos", rendered) == candidate


@pytest.mark.parametrize(
    "line",
    [
        "mode broadcast",
        "mode 802.3ad\nmode active-backup",
        "mode active-backup\nlacp-rate fast",
        "mode active-backup\nmin-links 1",
        "mode 802.3ad\nprimary eth2",
        "mode 802.3ad\nmin-links 17",
        "mode active-backup\nprimary eth9",
        "mode active-backup\nmember interface eth2\nmember interface eth2",
        "mode 802.3ad\nmember interface eno2",
        "mode active-backup\nmember interface eth2\nmember interface eth3\nhash-policy layer2",
    ],
)
def test_invalid_modes_and_option_combinations_reject(line):
    text = "".join(f"set interfaces bonding bond0 {part}\n" for part in line.splitlines())
    with pytest.raises(ConfigError):
        parse("vyos", text)


def test_member_cannot_have_independent_layer_three_configuration():
    candidate = parse("vyos", by_id("vyos-bond-lacp"))
    interfaces = candidate[ROOT]["interfaces"]["interface"]
    interfaces.append({"name": "eth2", "config": {"name": "eth2", "address": ["192.0.2.6/30"]}})
    with pytest.raises(ConfigError):
        validate(candidate)


@pytest.mark.parametrize("minimum", [0, 1, 16])
def test_min_links_uses_documented_numeric_range(minimum):
    text = (
        "set interfaces bonding bond7 mode 802.3ad\n"
        "set interfaces bonding bond7 member interface eth7\n"
        f"set interfaces bonding bond7 min-links {minimum}\n"
    )
    candidate = parse("vyos", text)
    assert bond(candidate)["min-links"] == minimum
    assert parse("vyos", translate("vyos", candidate)) == candidate


@pytest.mark.parametrize("platform", [p for p in PLATFORMS if p != "vyos"])
def test_vyos_bond_does_not_translate_to_other_profiles(platform):
    candidate = parse("vyos", by_id("vyos-bond-lacp"))
    with pytest.raises(ConfigError):
        translate(platform, candidate)


def test_device_check_marks_peer_and_hardware_review():
    result = check_device("vyos", by_id("vyos-bond-lacp"))
    assert "vyos-bond-peer-and-hardware-review-required" in result.candidate.issues


def test_model_rejects_duplicate_member_ownership():
    candidate = parse("vyos", by_id("vyos-bond-lacp"))
    other = deepcopy(candidate[ROOT]["interfaces"]["interface"][0])
    other["name"] = "bond9"
    other["config"]["name"] = "bond9"
    candidate[ROOT]["interfaces"]["interface"].append(other)
    with pytest.raises(ConfigError):
        validate(candidate)
