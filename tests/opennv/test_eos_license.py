"""Focused coverage for the bounded EOS offline license adapter."""

import pytest

from opennv_rosetta import ConfigError
from opennv_rosetta import eos_license as license_ops


@pytest.mark.parametrize(
    ("command", "expected"),
    [
        (
            "license import flash:offline-license.json",
            {"profile": "eos", "action": "license-import", "filename": "offline-license.json"},
        ),
        ("license update", {"profile": "eos", "action": "license-update"}),
        ("show license", {"profile": "eos", "action": "show-license"}),
        ("show license files", {"profile": "eos", "action": "show-license-files"}),
    ],
)
def test_parse_and_render_one_allowed_command(command, expected):
    parsed = license_ops.parse(command + "\n")
    assert parsed == expected
    assert license_ops.render(parsed) == command + "\n"


@pytest.mark.parametrize(
    "command",
    [
        "license import flash:../license.json",
        "license import flash:./license.json",
        "license import flash:.hidden.json",
        "license import flash:license.JSON",
        "license import flash:license.json https://example.invalid/key",
        "license import flash:license.json; license update",
        "license import flash:license.json\nlicense update",
        "license import flash:license.json\n\n",
        "license import flash:license.json\\nlicense update",
        "license import disk:license.json",
        "license import flash:license.thing",
        "license install flash:license.json",
        "license smart trust idtoken example",
        "show license\nshow license files",
        " show license",
    ],
)
def test_parse_rejects_unsafe_or_unsupported_commands(command):
    with pytest.raises(ConfigError):
        license_ops.parse(command)


@pytest.mark.parametrize(
    "data",
    [
        {"profile": "iosxe", "action": "license-update"},
        {"profile": "eos", "action": "license-import"},
        {"profile": "eos", "action": "license-import", "filename": "../key.json"},
        {"profile": "eos", "action": "license-import", "filename": ".hidden.json"},
        {"profile": "eos", "action": "license-update", "filename": "key.json"},
        {"profile": "eos", "action": "register"},
    ],
)
def test_validate_rejects_wrong_profile_shape_and_unsafe_names(data):
    with pytest.raises(ConfigError):
        license_ops.validate(data)
