from __future__ import annotations

import pytest

from opennv_rosetta import eos_boot
from opennv_rosetta.model import ConfigError


def test_cli_projection_renders_local_boot_image_and_console() -> None:
    projection = eos_boot.Projection("eos")
    assert projection.consume(
        type("Stmt", (), {"parents": (), "command": "boot system flash:LAB-EOS.swi"})()
    )
    assert projection.consume(
        type("Stmt", (), {"parents": (), "command": "boot console speed 57600"})()
    )
    data = projection.data()

    assert data == {
        "profile": "eos",
        "system-image": "flash:LAB-EOS.swi",
        "console-speed": 57600,
    }
    assert eos_boot.render("eos", data) == (
        "boot system flash:LAB-EOS.swi\nboot console speed 57600\n"
    )


def test_boot_config_api_is_separate_and_round_trips_supported_keys() -> None:
    data = eos_boot.parse_boot_config(
        "# synthetic local selector\nSWI=flash:/LAB-EOS.swi\nCONSOLESPEED=19200\n"
    )

    assert data == {
        "profile": "eos",
        "system-image": "flash:/LAB-EOS.swi",
        "console-speed": 19200,
    }
    assert eos_boot.parse_boot_config(eos_boot.render_boot_config(data)) == data


@pytest.mark.parametrize(
    "command",
    [
        "boot http://192.0.2.20/EOS.swi",
        "boot secret not-a-real-secret",
        "boot system flash:../EOS.swi",
        "boot system flash:EOS.bin",
        "boot console speed 12345",
        "reload",
        "redundancy manual switchover",
    ],
)
def test_execution_secret_network_and_unsupported_cli_are_rejected(command: str) -> None:
    projection = eos_boot.Projection("eos")
    stmt = type("Stmt", (), {"parents": (), "command": command})()
    if command.startswith("boot "):
        with pytest.raises(ConfigError):
            projection.consume(stmt)
    else:
        assert projection.consume(stmt) is False


@pytest.mark.parametrize(
    "text",
    [
        "PASSWORD=synthetic-placeholder\n",
        "NETAUTO=dhcp\n",
        "SWI=https://192.0.2.20/EOS.swi\n",
        "CONSOLESPEED=12345\n",
        "SWI=flash:EOS.swi\nSWI=flash:OTHER.swi\n",
    ],
)
def test_boot_config_parser_rejects_secrets_network_and_invalid_values(text: str) -> None:
    with pytest.raises(ConfigError):
        eos_boot.parse_boot_config(text)


def test_cli_projection_rejects_nested_or_duplicate_settings() -> None:
    projection = eos_boot.Projection("eos")
    nested = type(
        "Stmt", (), {"parents": ("interface Ethernet1",), "command": "boot system flash:EOS.swi"}
    )()
    with pytest.raises(ConfigError):
        projection.consume(nested)
    stmt = type("Stmt", (), {"parents": (), "command": "boot system flash:EOS.swi"})()
    assert projection.consume(stmt)
    with pytest.raises(ConfigError):
        projection.consume(stmt)


def test_projection_does_not_consume_other_profiles() -> None:
    projection = eos_boot.Projection("nxos")
    stmt = type("Stmt", (), {"parents": (), "command": "boot system flash:EOS.swi"})()
    assert projection.consume(stmt) is False
    assert projection.data() is None


@pytest.mark.parametrize(
    "value",
    [
        "FLASH:OTHER.swi",
        "flash:/dir/../NEXT.swi",
        "flash:K.swi",
        "file:/./NEXT.swi",
        "flash://host/NEXT.swi",
        "usb1:A.swi\nreload",
    ],
)
def test_boot_loader_path_is_one_local_image(value):
    with pytest.raises(ConfigError):
        eos_boot.render_boot_config({"profile": "eos", "system-image": value})


@pytest.mark.parametrize("value", ["0009600", "９６００", "0", "1" * 4600])
def test_boot_speed_is_bounded_ascii(value):
    from opennv_rosetta import parse

    with pytest.raises(ConfigError):
        eos_boot.parse_boot_config("CONSOLESPEED=" + value)
    with pytest.raises(ConfigError):
        parse("eos", "boot console speed " + value)


def test_local_boot_review_and_profile_gating():
    from opennv_rosetta import ROOT, parse, translate
    from opennv_rosetta.device_check import check_device

    text = "boot system usb1:LAB.swi\nboot console speed 1200\n"
    model = parse("eos", text)
    assert (
        eos_boot.render_boot_config(model[ROOT]["eos-boot"])
        == "SWI=usb1:/LAB.swi\nCONSOLESPEED=1200\n"
    )
    assert (
        "eos-boot-image-and-console-recovery-review-required"
        in check_device("eos", text).candidate.issues
    )
    with pytest.raises(ConfigError):
        translate("ios", model)
