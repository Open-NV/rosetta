"""Reject MACsec interface fields that a target renderer would discard."""

import pytest

from opennv_rosetta import ConfigError, parse, translate
from opennv_rosetta.macsec import lines


@pytest.mark.parametrize(
    ("target", "binding"),
    [
        ("eos", {"policy": "P", "key-chain": "K"}),
        ("eos", {"policy": "P", "fallback-key-chain": "K2"}),
        ("eos", {"policy": "P", "replay-window": 64}),
        ("eos", {"policy": "P", "access-control": "must-secure"}),
        ("eos", {"policy": "P", "network-link": True}),
        ("nxos", {"policy": "P", "key-chain": "K", "fallback-key-chain": "K2"}),
        ("nxos", {"policy": "P", "key-chain": "K", "replay-window": 64}),
        ("nxos", {"policy": "P", "key-chain": "K", "access-control": "must-secure"}),
        ("nxos", {"policy": "P", "key-chain": "K", "network-link": True}),
        ("iosxr", {"policy": "P", "key-chain": "K", "replay-window": 64}),
        ("iosxr", {"policy": "P", "key-chain": "K", "access-control": "must-secure"}),
        ("iosxr", {"policy": "P", "key-chain": "K", "network-link": True}),
    ],
)
def test_macsec_binding_renderer_rejects_unrepresentable_fields(target, binding):
    with pytest.raises(ConfigError, match="MACsec binding fields unavailable"):
        lines(target, binding)


def test_iosxe_to_eos_translation_rejects_binding_key_and_replay_loss():
    model = parse(
        "iosxe",
        "interface GigabitEthernet1/0/1\n"
        " mka policy P\n"
        " mka pre-shared-key key-chain K fallback key-chain K2\n"
        " macsec replay-protection window-size 64",
    )

    with pytest.raises(ConfigError, match="MACsec binding fields unavailable on eos"):
        translate("eos", model)


@pytest.mark.parametrize(
    ("target", "binding", "expected"),
    [
        ("eos", {"policy": "P"}, [" mac security profile P"]),
        ("nxos", {"policy": "P", "key-chain": "K"}, [" macsec keychain K policy P"]),
        (
            "iosxr",
            {"policy": "P", "key-chain": "K", "fallback-key-chain": "K2"},
            [" macsec psk-keychain K fallback-key-chain K2 policy P"],
        ),
    ],
)
def test_target_supported_macsec_binding_fields_are_rendered(target, binding, expected):
    assert lines(target, binding) == expected
