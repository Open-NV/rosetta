"""The three EOS view trials form a progression from rejection of an
unexpected projection to a confirmed action spelling and cleanup.
"""

import hashlib
import json
from datetime import datetime
from pathlib import Path

import pytest

from lab.eos.views import probe
from opennv_rosetta import ROOT, check_device, parse, translate

BASE = Path(__file__).parents[2] / "fixtures/captures/eos/snmp-views"
PINS = (
    (
        "e6213ac978347e4097dd40db3969c72c5bd52513",
        "35ce4406f50007f94672b0050c6c7d501ca9fd08e1f3c42ee5b7b5bff89d1bc9",
    ),
    (
        "66673092afe5d5c9c9d9af41e381188dec19872a",
        "4e6ce2d57ddbad271f33a470b9870acd725f29fe724e099fa85567d85772a7f7",
    ),
    (
        "628edb5f85d27602797a72d94b87df673ea886a3",
        "775cf9fc88252796675ded1003662af8781262d1d13ce42aeb28110cc6410744",
    ),
)


def trial(number):
    folder = BASE / f"trial-{number}"
    return json.loads((folder / "observations.json").read_bytes())


@pytest.mark.parametrize("number", [1, 2, 3])
def test_capture_lineage(number):
    folder = BASE / f"trial-{number}"
    revision, digest = PINS[number - 1]
    raw = (folder / "provenance.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == digest
    meta = json.loads(raw)
    assert meta["runner_revision"] == revision
    assert meta["archive_sha512"] in (BASE.parents[3] / "lab/eos/run.sh").read_text()
    assert meta["version"] == "cEOSarm-lab 4.35.8M" and meta["platform"] == "eos"
    assert meta["trial"] == number and meta["removed"] is True
    assert meta["container"] == {
        "network": "none",
        "cpu_limit": 1,
        "memory_limit_bytes": 3221225472,
        "mounts": 0,
    }
    assert meta["exit_status"] == (1, 3, 0)[number - 1]
    assert meta["artifact_sha256"] == {
        "observations.json": hashlib.sha256((folder / "observations.json").read_bytes()).hexdigest()
    }
    assert meta["plan_sha256"] == trial(number)["plan_sha256"]
    assert datetime.fromisoformat(meta["started_utc"]) < datetime.fromisoformat(
        meta["finished_utc"]
    )
    if number > 1:
        last = json.loads((BASE / f"trial-{number - 1}" / "provenance.json").read_bytes())
        assert last["finished_utc"] <= meta["started_utc"]


def test_earlier_trials_report_incomplete_and_unclassified_evidence():
    first = trial(1)
    assert first["complete"] is False
    assert first["phases"] == {
        "system_include": {"commands": [probe.SYS_ROOT], "outcomes": ["prompt"]}
    }
    second = trial(2)
    assert second["complete"] is True
    assert list(second["phases"]) == list(probe.PLAN)[:6]
    for name, phase in second["phases"].items():
        assert phase["immediate"] == phase["repeat"] and phase["stable"] is True
        assert phase["repeat"]["views"] == []
        assert phase["matches_expected"] is (name == "cleanup")
        assert len(phase["repeat"].get("unknown", [])) == len(probe.EXPECTED[name])
    assert second["phases"]["oid_exclude"]["repeat"]["unknown"] == [
        ["numeric", "included"],
        ["numeric", "excluded"],
        ["other", "included"],
        ["other", "excluded"],
    ]


def test_canonical_guest_readback_and_final_removal():
    data = trial(3)
    assert data["complete"] is True and data["plan_sha256"] == probe.signature()
    assert data["baseline"] == {"views": []} and list(data["phases"]) == list(probe.PLAN)
    for name, commands in probe.PLAN.items():
        phase = data["phases"][name]
        assert phase["commands"] == list(commands) and phase["outcomes"] == ["prompt"] * len(
            commands
        )
        assert phase["matches_expected"] is phase["stable"] is True
        assert phase["immediate"] == phase["repeat"]
        lines = phase["repeat"]["views"]
        assert phase["repeat"] == {"views": lines}
        assert {probe.CANONICAL[line] for line in lines} == probe.EXPECTED[name]
        if not lines:
            assert name in {"cleanup", "final_cleanup"}
            continue
        assert all(line.endswith((" included", " excluded")) for line in lines)
        long = "".join(line + "\n" for line in lines)
        short = "".join(probe.CANONICAL[line] + "\n" for line in lines)
        model = parse("eos", long)
        assert len(model[ROOT]["snmp-views"]["view-rule"]) == len(lines)
        assert parse("eos", short) == model
        assert translate("eos", model) == long
        result = check_device("eos", short, readback=long)
        assert result.comparison == "equivalent-model"
        assert not result.passed_offline_checks
        assert "snmp-view-access-and-mib-review-required" in result.candidate.issues
