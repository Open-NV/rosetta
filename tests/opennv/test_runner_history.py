"""Verify manifest integrity without requiring a .git directory in release archives."""

import hashlib

import pytest

from tools import runner_history as history

REV = "a" * 40
DIGEST = hashlib.sha256(b"original\n").hexdigest()
SOURCE = "lab/eos/run.sh"


def manifest():
    return {"runner_revision": REV, "runner_sha256": {SOURCE: DIGEST}}


def test_registered_trials_and_nested_phase_hashes():
    checks = list(history.inputs(history.manifests()))
    assert (
        hashlib.sha256(history.INDEX.read_bytes()).hexdigest()
        == "2a5cf22121fc32497831262e12d60bf5618590c4c70a102969f52b4b2cf44978"
    )
    assert len(checks) >= 324 and len({record for record, *_ in checks}) >= 40
    assert sum(row[0] == "sonic/largecomm/provenance.json" for row in checks) == 9
    assert sum(row[0] == "eos/declarations/repositories.json" for row in checks) == 5


def test_audit_reads_bytes_at_the_recorded_revision_and_detects_drift():
    sources = {(REV, SOURCE): b"original\n"}
    records = [("example.json", manifest())]
    assert history.audit(records, lambda rev, name: sources[rev, name]) == {
        "records": 1,
        "file_checks": 1,
        "by_record": {"example.json": 1},
    }
    with pytest.raises(ValueError, match="Runner mismatch"):
        history.audit(records, lambda *_: b"changed\n")


@pytest.mark.parametrize(
    "change",
    [
        {"runner_revision": "HEAD"},
        {"runner_revision": "-p"},
        {"runner_sha256": {}},
        {"runner_sha256": {"lab/../other": DIGEST}},
        {"runner_sha256": {"outside": DIGEST}},
        {"runner_sha256": {"opennv_rosetta/../other.py": DIGEST}},
        {"runner_sha256": {"examples/credentials.txt": DIGEST}},
        {"runner_sha256": {"opennv_rosetta/subdir/extra.py": DIGEST}},
        {"runner_sha256": {"fixtures/captures/inputs.json": DIGEST}},
        {"runner_sha256": {"ntc_rosetta/yang/a.yang": DIGEST}},
        {"runner_sha256": {"ntc_rosetta/yang/other.json": DIGEST}},
        {"runner_sha256": {"fixtures/devices/acl/other/eos.cfg": DIGEST}},
        {"runner_sha256": {"/absolute": DIGEST}},
        {"runner_sha256": {"lab/": DIGEST}},
        {"runner_sha256": {"lab/a:b": DIGEST}},
        {"runner_sha256": {SOURCE: "00"}},
    ],
)
def test_manifest_cannot_select_unbounded_git_inputs(change):
    with pytest.raises(ValueError):
        history.audit(
            [("example.json", manifest() | change)], lambda *_: pytest.fail("unexpected read")
        )


def test_empty_or_duplicate_trial_rejected():
    for records in [[], [("a", manifest())] * 2, [("x", {"runner_revision": REV})]]:
        with pytest.raises(ValueError):
            history.audit(records, lambda *_: b"original\n")
