from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from lab.vyos.observability import bundle, probe, report


def boot(progress: list[str]) -> str:
    return "\n".join(
        [
            "start " + hashlib.sha256(bundle.archive()).hexdigest(),
            "login",
            "shell",
            "verified",
            "started",
            *progress,
        ]
    )


def success(mask: str | None = None) -> str:
    return boot(
        [
            "preflight",
            "set-ok",
            "committed",
            "readback " + (mask or probe.encode_readback(probe.CANDIDATE.splitlines())),
            "complete",
            "exit 0",
        ]
    )


def test_bundle_is_deterministic_and_checked_candidate_matches_guest_plan():
    data = bundle.archive()
    assert data == bundle.archive()
    assert (bundle.ROOT / "candidate.set").read_text("ascii") == probe.CANDIDATE
    import io
    import zipfile

    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        assert archive.namelist() == ["__main__.py", "fixed.py"]
        assert archive.read("__main__.py") == (bundle.ROOT / "probe.py").read_bytes()


def test_readback_quote_masks_roundtrip_and_reject_scope_drift():
    lines = probe.CANDIDATE.splitlines()
    quoted = [lines[0], *lines[1:]]
    mask = probe.encode_readback(quoted)
    assert mask.split(",")[0] == str(1 << 5)
    assert report.decode_mask(mask) == probe.CANDIDATE
    with pytest.raises(probe.Failed):
        probe.encode_readback([*lines, "set system time-zone America/Chicago"])
    with pytest.raises(probe.Failed):
        probe.encode_readback([*lines[:-1], "set system frr bmp target 192.0.2.241 port 5000"])
    with pytest.raises(probe.Failed):
        probe.encode_readback([*lines[:-1], "set system frr bmp something"])


def test_success_report_contains_exact_readback_and_boot_identity():
    result, files = report.decode(success(), 0)
    assert result["status"] == "matched"
    assert result["scope"] == [
        "pre-login banner",
        "time-zone",
        "flow-accounting",
        "FRR BMP enable flag",
    ]
    assert files["running-readback.set"] == probe.CANDIDATE
    assert result["probe_sha256"] == hashlib.sha256(bundle.archive()).hexdigest()


@pytest.mark.parametrize(
    "progress,code",
    [
        (success().replace("committed", "set-ok"), 0),
        (success().replace("complete", "fail commit"), 1),
        (success().replace("exit 0", "exit 1"), 0),
        (success().replace("readback", "readback 999999"), 0),
    ],
)
def test_report_rejects_reordered_or_invalid_receipts(progress, code):
    with pytest.raises(ValueError):
        report.decode(progress, code)


def test_candidate_passes_offline_path_validator():
    assert (
        Path(__file__)
        .resolve()
        .parents[2]
        .joinpath("lab/vyos/observability/candidate.set")
        .read_text("ascii")
        == probe.CANDIDATE
    )


@pytest.mark.parametrize("stage", range(4))
def test_failure_keeps_last_confirmed_step(stage):
    events = ["preflight", "set-ok", "committed"]
    result, files = report.decode(boot(events[:stage] + ["fail readback"]), 1)
    assert result["status"] == "incomplete" and result["reason"] == "readback"
    assert result["last_step"] == (["started"] + events)[stage]
    assert not files


def test_ipfix_trial_has_its_own_identity_and_cannot_reuse_netflow_evidence():
    plan = probe.IPFIX
    assert plan == (bundle.ROOT / "ipfix.set").read_text("ascii")
    assert len(plan.splitlines()) == 11
    receipt = probe.encode_readback(plan.splitlines(), ipfix=True)
    start = hashlib.sha256(bundle.archive(ipfix=True)).hexdigest()
    other = hashlib.sha256(bundle.archive()).hexdigest()
    assert start != other
    progress = success(receipt).replace(other, start)
    result, files = report.decode(progress, 0, ipfix=True)
    assert result["scope"] == [
        "pre-login banner",
        "post-login banner",
        "time-zone",
        "flow-accounting",
    ]
    assert result["probe_sha256"] == start
    assert files["running-readback.set"] == plan
    with pytest.raises(ValueError):
        report.decode(progress, 0)
    with pytest.raises(ValueError):
        report.decode(success(), 0, ipfix=True)
    with pytest.raises(probe.Failed):
        probe.encode_readback(plan.replace("4740", "4739").splitlines(), ipfix=True)
    with pytest.raises(probe.Failed):
        probe.encode_readback(plan.splitlines()[1:], ipfix=True)
