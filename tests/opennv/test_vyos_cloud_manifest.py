"""Keep a live ISO package list distinct from a provisioned cloud guest."""

import json
from pathlib import Path

import pytest

from lab.vyos.cloud import manifest

ROOT = Path(__file__).resolve().parents[2]
CAPTURES = ROOT / "fixtures/captures/vyos/cloud"


def test_saved_summary_names_the_verified_image_and_manifest():
    saved = json.loads((CAPTURES / "manifest.json").read_bytes())
    assert saved["iso_sha256"] == manifest.EXPECTED_SHA256
    assert saved["iso_sha256"] in (ROOT / "lab/vyos/run-container.sh").read_text()
    assert (
        saved["manifest_sha256"]
        == "64a61af1f3c4c07bda5459b54d63962478eda7ad448a235514580711ab081af7"
    )
    assert saved["package_count"] == 791
    assert saved["cloud_init_present"] is False
    assert saved["versions"] == {"systemd": "252.39-1~deb12u2", "vyos-1x": "999.0-15632-g7c14251f8"}


def test_detection_includes_positive_control_and_rejects_ambiguous_packages():
    sample = (CAPTURES / "filesystem.packages.txt").read_bytes()
    assert not manifest.summarize(sample)["cloud_init_present"]
    assert manifest.summarize(sample + b"cloud-init\t1.0\n")["cloud_init_present"]
    for data in (b"", b"foo\t1\n", sample * 2, sample + b"cloud-init\n"):
        with pytest.raises(ValueError):
            manifest.summarize(data)


def test_unknown_image_refused_before_extraction(tmp_path):
    path = tmp_path / "test.iso"
    path.write_bytes(b"")
    with pytest.raises(ValueError, match="digest"):
        manifest.inspect_image(path)
