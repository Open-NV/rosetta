"""Recovery evidence is distinct from a single working software link."""

import hashlib
import re
import subprocess
import sys
from pathlib import Path

import pytest

from lab.vyos.macsec_recovery import bundle, report

SHA = "e" * 64
START = f"start {SHA}\nlogin\nshell\nverified\nstarted\n"
SAMPLE = "PASS 3 3 3 0 3 3 3 252 3 252 4 350 4 350\n"
SCRIPT = Path(__file__).parents[2] / "lab/vyos/macsec/run.exp"


def test_distinct_measurements_and_peer_outage():
    result = report.decode_progress(START + SAMPLE, SHA, 0)
    assert result["status"] == "pass"
    assert result["peer_parent_down"] == {"sent": 3, "received": 0}
    assert result["baseline"]["counter_delta"] == dict(
        zip(report.COLUMNS, [3, 252, 3, 252], strict=True)
    )
    assert result["restored"]["counter_delta"] == dict(
        zip(report.COLUMNS, [4, 350, 4, 350], strict=True)
    )
    for key in ("physical_link_tested", "key_rollover_tested", "wire_confidentiality_tested"):
        assert result[key] is False


@pytest.mark.parametrize("index", range(8))
def test_each_counter_needs_to_cover_its_three_probes(index):
    tokens = SAMPLE.split()
    tokens[7 + index] = "251" if index % 2 else "2"
    with pytest.raises(ValueError):
        report.decode_progress(START + " ".join(tokens), SHA, 0)


@pytest.mark.parametrize(
    "text,code",
    [
        (START, 0),
        (START + SAMPLE, 1),
        (START + SAMPLE + SAMPLE, 0),
        (START + SAMPLE + "extra\n", 0),
        (START + "fail arbitrary\n", 1),
        (START + "fail cleanup\n", 0),
        (START.replace("verified\n", "") + SAMPLE, 0),
        (START.replace(SHA, "f" * 64) + SAMPLE, 0),
        (START + SAMPLE.replace("3 0", "3 1"), 0),
        (START + SAMPLE.replace("350", "1" * 11), 0),
        (START + SAMPLE.replace("350", "1000000001"), 0),
        (START + SAMPLE.replace(" 252", " 0252"), 0),
        (START + "fail cleanup\n", -1),
    ],
)
def test_incomplete_untrusted_or_inconsistent_status(text, code):
    with pytest.raises(ValueError):
        report.decode_progress(text, SHA, code)


def test_console_and_decoder_accept_only_the_same_fixed_failure_codes():
    allowed = re.search(r"ROSETTA_MACSEC_RECOVERY FAIL \(([a-z0-9_|]+)\)", SCRIPT.read_text())
    assert allowed and set(allowed[1].split("|")) == report.FAILURES == report.probe.FAILURE_REASONS
    for reason in report.FAILURES:
        result = report.decode_progress(START + f"fail {reason}\n", SHA, 1)
        assert result["status"] == "fail" and result["reason"] == reason
        assert "baseline" not in result and "restored" not in result
    for reason in report.initial.BOOT_FAILURES:
        assert (
            report.decode_progress(START.partition("verified")[0] + f"fail {reason}\n", SHA, 1)[
                "reason"
            ]
            == reason
        )


def test_recovery_archive_identity_is_bound_to_both_guest_sources(tmp_path):
    packed = bundle.archive()
    assert packed == bundle.archive()
    path = tmp_path / "probe.py"
    path.write_bytes(packed)
    digest = hashlib.sha256(packed).hexdigest()
    (tmp_path / "progress").write_text(START.replace(SHA, digest) + SAMPLE)
    assert report.evidence(tmp_path, 0)["archive_sha256"] == digest
    result = subprocess.run([sys.executable, "-I", str(path)], capture_output=True, timeout=10)
    assert result.returncode == 1 and result.stderr == b""
    assert result.stdout.split() == [
        b"ROSETTA_STARTED",
        b"ROSETTA_MACSEC_RECOVERY",
        b"FAIL",
        b"preflight",
    ]
    path.write_bytes(packed + b"changed")
    with pytest.raises(ValueError):
        report.evidence(tmp_path, 0)


def test_original_deadline_trial_retains_failure_without_sample_credit():
    import json

    path = SCRIPT.parents[3] / "fixtures/captures/vyos/macsec-recovery/trial-1.json"
    actual = json.loads(path.read_text())
    assert actual.pop("capture_time_utc")
    digest = "0be8b78081df7741f85379c7d2ccf472ccc3f9434cd5d394bc0a5c0d236e13f4"
    assert actual == report.decode_progress(
        START.replace(SHA, digest) + "fail down_ping\n", digest, 1
    )
    assert "baseline" not in actual and "restored" not in actual


def test_signed_iso_outage_and_recovery_replay_strict_marker():
    import json

    path = SCRIPT.parents[3] / "fixtures/captures/vyos/macsec-recovery/trial-2.json"
    actual = json.loads(path.read_text())
    assert actual.pop("capture_time_utc")
    digest = hashlib.sha256(bundle.archive()).hexdigest()
    assert actual["archive_sha256"] == digest
    assert actual["peer_parent_down"] == {"sent": 3, "received": 0}
    samples = []
    for key in ("baseline", "restored"):
        stage = actual[key]
        assert stage["sent"] == stage["received"] == 3
        samples.extend(str(stage["counter_delta"][col]) for col in report.COLUMNS)
    value = START.replace(SHA, digest) + "PASS 3 3 3 0 3 3 " + " ".join(samples) + "\n"
    assert actual == report.decode_progress(value, digest, 0)
    assert not any(
        actual[key]
        for key in ("key_rollover_tested", "wire_confidentiality_tested", "physical_link_tested")
    )
