"""Sanitized records preserve the two incomplete Nexus CLI trials."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CAPTURES = ROOT / "fixtures/captures/nxos"
EXPECTED_SHA512 = (
    "7de870ef75957b68a73bf14dffa9343cfb25b3af06878e4983f9bd3a5a870cb8"
    "853fcdaef7e4f5c17123479adfb166247ad174f94ab23e531874c0dca7fa7d55"
)
EXPECTED_STAGES = [
    "QEMU TCG started with OVMF",
    "OVMF firmware output detected",
    "serial console silent while waiting for guest",
    "Linux startup output detected",
]


def test_both_trials_record_only_sanitized_pre_cli_evidence():
    first = json.loads((CAPTURES / "trial-1.json").read_text())
    second = json.loads((CAPTURES / "trial-2.json").read_text())

    assert (first["trial"], second["trial"]) == (1, 2)
    for result in (first, second):
        assert result["platform"] == "nxos"
        assert result["release"] == "10.7(1)"
        assert result["image_sha512"] == EXPECTED_SHA512
        assert result["evidence"] == "incomplete"
        assert result["sanitized_stages"] == EXPECTED_STAGES
        assert result["cli_prompt_reached"] is False
        assert result["synthetic_configuration_started"] is False
        assert result["readback_capture_created"] is False
        assert result["raw_console_retained"] is False

    assert first["qemu_process_exit"] == "not recorded"
    assert second["qemu_process_exit"] == "normal"
    assert "normally" not in first["failure"]
    assert "normally" in second["failure"]


def test_evidence_files_do_not_include_raw_console_or_credentials():
    for path in CAPTURES.glob("trial-*.json"):
        text = path.read_text().lower()
        assert "console_output" not in text
        assert "password" not in text
        assert "license" not in text
        assert "candidate" not in text
