from pathlib import Path

import pytest

from opennv_rosetta import check_device

ROOT = Path(__file__).resolve().parents[2]
DEVICES = ROOT / "fixtures/devices"
VARIANTS = DEVICES / "variants"
PLATFORMS = {
    "ios": "cfg",
    "iosxe": "cfg",
    "iosxe_sdwan": "cfg",
    "nxos": "cfg",
    "iosxr": "cfg",
    "eos": "cfg",
    "vyos": "set",
    "sonic": "json",
}


@pytest.mark.parametrize("platform,extension", PLATFORMS.items())
def test_synthetic_variant_is_equivalent_to_device_fixture(platform, extension):
    original = (DEVICES / f"{platform}.{extension}").read_text()
    variant = (VARIANTS / f"{platform}.{extension}").read_text()
    assert original != variant
    report = check_device(platform, original, readback=variant)
    assert report.passed_offline_checks
    assert report.comparison == "equivalent-model"
    assert report.candidate.passed and report.readback.passed


def test_missing_variant_coverage_is_detected():
    expected = {f"{platform}.{extension}" for platform, extension in PLATFORMS.items()}
    actual = {
        path.name for path in VARIANTS.iterdir() if path.is_file() and path.name != "README.md"
    }
    assert actual == expected
