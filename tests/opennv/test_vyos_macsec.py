"""MACsec settings are typed independently from any live interface or key store."""

from copy import deepcopy

import pytest

from opennv_rosetta import (
    PLATFORMS,
    ROOT,
    ConfigError,
    check_device,
    merge,
    parse,
    translate,
    validate,
)
from opennv_rosetta.macsec_pair import check_macsec_pair
from opennv_rosetta.vyos_paths import require_valid

PREFIX = "set interfaces macsec macsec8 "


def native(*options):
    return "".join(PREFIX + option + "\n" for option in ("source-interface eth8", *options))


def settings(model):
    return model[ROOT]["interfaces"]["interface"][0]["config"]["vyos-macsec"]


@pytest.mark.parametrize("cipher", ["gcm-aes-128", "gcm-aes-256"])
@pytest.mark.parametrize("priority", [0, 1, 127, 255])
@pytest.mark.parametrize("window", [0, 1, 64, 4294967295])
def test_logical_macsec_public_attributes(cipher, priority, window):
    text = native(
        "security cipher " + cipher,
        "security encrypt",
        f"security mka priority {priority}",
        f"security replay-window {window}",
        "address 192.0.2.38/31",
        "address 2001:db8:123::8/64",
        "description 'TRANSIT A'",
        "mtu 1460",
        "vrf LAB",
    )
    model = parse("vyos", text)
    assert settings(model) == {
        "source-interface": "eth8",
        "cipher": cipher,
        "encrypt": True,
        "mka-priority": priority,
        "replay-window": window,
    }
    output = translate("vyos", model)
    assert require_valid(output).valid
    assert parse("vyos", output) == model


def test_defaults_are_not_inferred_and_peers_merge_without_reordering():
    first = native(
        "security static peer LEFT mac 02:AA:00:00:01:01",
        "security static peer RIGHT mac 02:aa:00:00:01:02",
        "security static peer RIGHT disable",
    )
    initial = parse("vyos", first)
    patch = parse("vyos", native("security static peer LEFT mac 02:aa:00:00:01:03"))
    result = merge(patch, initial)
    assert settings(result) == {
        "source-interface": "eth8",
        "static-peer": [
            {"name": "LEFT", "mac": "02:aa:00:00:01:03"},
            {"name": "RIGHT", "mac": "02:aa:00:00:01:02", "disabled": True},
        ],
    }
    assert settings(initial)["static-peer"][0]["mac"].endswith(":01")
    assert parse("vyos", translate("vyos", result)) == result
    assert require_valid(translate("vyos", result)).valid


@pytest.mark.parametrize(
    "option",
    [
        "security mka cak REDACTME",
        "security mka ckn REDACTME",
        "security static key REDACTME",
        "security static peer P key REDACTME",
        "security cipher gcm-aes-512",
        "security mka priority 256",
        "security mka priority -1",
        "security replay-window 4294967296",
        "security replay-window 00",
        "security mka priority 10\n" + PREFIX + "security static peer LAB mac 02:00:01:02:03:04",
        "security static peer P disable",
        "security static peer P mac 01:12:34:56:78:90",
        "security static peer P mac 00:00:00:00:00:00",
        "security static peer P mac XX:12:34:56:78:90",
        "security static peer P mac 02:00:00:00:00:01\n"
        + PREFIX
        + "security static peer Q mac 02:00:00:00:00:01",
        "source-interface eth9",
        "mtu 16001",
    ],
)
def test_reject_sensitive_unrecognized_or_incompatible_statements(option):
    with pytest.raises(ConfigError) as error:
        parse("vyos", native(option))
    assert "REDACTME" not in str(error.value)


@pytest.mark.parametrize("platform", set(PLATFORMS) - {"vyos"})
def test_logical_interface_is_not_a_physical_port_binding(platform):
    with pytest.raises(ConfigError):
        translate(platform, parse("vyos", native("security encrypt")))


@pytest.mark.parametrize(
    "source",
    [
        PREFIX + "security encrypt",
        native().replace("eth8", "macsec8"),
        native().replace("macsec8", "eth8"),
        native().replace("macsec8", "macsecX"),
        native().replace("eth8", "eth8.1"),
        native().replace("eth8", "lo"),
        native().replace("eth8", "eth8/1"),
    ],
)
def test_require_logical_and_physical_names(source):
    with pytest.raises(ConfigError):
        parse("vyos", source)


def test_cannot_silently_drop_encryption_or_change_mode():
    encrypted = parse("vyos", native("security encrypt", "security mka priority 50"))
    bad = deepcopy(encrypted)
    settings(bad)["encrypt"] = False
    with pytest.raises(ConfigError):
        validate(bad)
    static = parse("vyos", native("security static peer LAB mac 02:00:00:00:00:01"))
    with pytest.raises(ConfigError):
        merge(static, encrypted)


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        (
            [
                "security cipher gcm-aes-256",
                "security mka cak '${LAB_CAK_256_HEX}'",
                "security mka ckn '${LAB_CKN_64_HEX}'",
                "security encrypt",
            ],
            {
                "source-interface": "eth8",
                "cipher": "gcm-aes-256",
                "encrypt": True,
                "mka-cak-256-template": True,
                "mka-ckn-template": True,
            },
        ),
        (
            [
                "security cipher gcm-aes-256",
                "security static key '${LAB_SAK_256_HEX}'",
                "security static peer WEST mac 02:00:00:00:00:05",
                "security static peer WEST key '${LAB_PEER_SAK_256_HEX}'",
            ],
            {
                "source-interface": "eth8",
                "cipher": "gcm-aes-256",
                "static-tx-256-template": True,
                "static-peer": [
                    {"name": "WEST", "mac": "02:00:00:00:00:05", "static-rx-256-template": True}
                ],
            },
        ),
    ],
)
def test_fixed_256_bit_markers_round_trip_without_key_values(options, expected, monkeypatch):
    monkeypatch.setenv("LAB_CAK_256_HEX", "PRIVATE-CANARY")
    source = native(*options)
    model = parse("vyos", source)
    assert settings(model) == expected
    output = translate("vyos", model)
    assert parse("vyos", output) == model
    assert require_valid(output).valid
    assert "PRIVATE-CANARY" not in output
    assert any(marker in output for marker in ("${LAB_CAK_256_HEX}", "${LAB_SAK_256_HEX}"))
    report = validate(model)
    assert report == model
    device_report = check_device("vyos", source, readback=output)
    assert "vyos-macsec-placeholder-provisioning-required" in device_report.candidate.issues
    assert not device_report.passed_offline_checks
    pair_report = check_macsec_pair("vyos", source, "vyos", source)
    assert "left-macsec-template-only" in pair_report.issues
    assert "right-macsec-template-only" in pair_report.issues


@pytest.mark.parametrize(
    "options",
    [
        [
            "security cipher gcm-aes-128",
            "security mka cak '${LAB_CAK_256_HEX}'",
            "security mka ckn '${LAB_CKN_64_HEX}'",
        ],
        [
            "security cipher gcm-aes-256",
            "security mka cak '${LAB_CAK_128_HEX}'",
            "security mka ckn '${LAB_CKN_64_HEX}'",
        ],
        [
            "security cipher gcm-aes-256",
            "security static key '${LAB_SAK_256_HEX}'",
            "security static peer WEST mac 02:00:00:00:00:05",
            "security static peer WEST key '${LAB_PEER_CAK_128_HEX}'",
        ],
        ["security cipher gcm-aes-256", "security mka cak '${LAB_CAK_256_HEX}'"],
        [
            "security cipher gcm-aes-256",
            "security mka cak '${LAB_CAK_256_HEX}0'",
            "security mka ckn '${LAB_CKN_64_HEX}'",
        ],
    ],
)
def test_256_bit_markers_require_exact_width_matching_and_complete_pairs(options):
    with pytest.raises(ConfigError):
        parse("vyos", native(*options))
