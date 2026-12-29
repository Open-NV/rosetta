"""Replay literal cEOS observations separately from the synthetic-peer checks."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path

import pytest

from lab.eos.campaign.validate_report import validate_report

ROOT = Path(__file__).resolve().parents[2]
CAPTURES = ROOT / "fixtures/captures/eos"
HISTORICAL = {
    "lab/eos/run.sh": "735d0b50cccded881f9a2ac015fafd507e18613686ffb368eedc162ba7eb332a",
    "lab/eos/campaign/run.py": "eac5bda788c6a402fc8daf3f448550a4203fb9e232a38c43add6920e056219b9",
}


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _load(name):
    return json.loads((CAPTURES / name).read_text(encoding="ascii"))


@pytest.mark.parametrize(
    ("folder", "revision", "archived"),
    [
        ("largecomm", "bd971a0a8079b3e74337b3170b30095504e84ace", HISTORICAL),
        (
            "largecomm-decimal",
            "53369a1973562448af6ed4234347535842c9d7da",
            {
                "lab/eos/run.sh": "9431ae495293cf38220314467d1c75f2a2bf7ee99d490d4123d95fe9885802e7",
            },
        ),
    ],
)
def test_revalidate_selected_outputs_and_archives(folder, revision, archived):
    path = CAPTURES / folder / "trial-1.json"
    provenance = _load(f"{folder}/provenance.json")
    report = _load(f"{folder}/trial-1.json")
    validate_report(path)
    assert report["network_mode"] == "none"
    assert report["raw_cli_output_retained"] is False
    assert report["case_set_id"] == f"eos-{folder}-v1"
    assert provenance["runner_revision"] == revision
    assert provenance["configuration_only"] is True
    assert provenance["release"] == "4.35.8M"
    assert provenance["archive_sha512"] == _load("pref64/provenance.json")["archive_sha512"]
    assert _sha(path) == provenance["artifact_sha256"]
    files = (
        "run.sh",
        "cli_session.py",
        "campaign/run.py",
        f"campaign/{folder}-v1.json",
        "campaign/validate_report.py",
    )
    assert provenance["runner_sha256"] == {
        p: archived.get(p, _sha(ROOT / p)) for p in (f"lab/eos/{name}" for name in files)
    }
    assert (
        datetime.fromisoformat(provenance["started_utc"])
        < datetime.fromisoformat(report["captured_utc"])
        < datetime.fromisoformat(provenance["finished_utc"])
    )


def test_commands_survive_except_dotted_representation_and_overflow():
    first, *matched, overflow = _load("largecomm/trial-1.json")["cases"]
    assert len(matched) == 7
    assert all(c["status"] == "passed" and c["readback"] == c["expected_readback"] for c in matched)
    assert first["id"] == "literal-replace-multiple" and first["cli_status"] == "accepted"
    assert first["status"] == "readback_mismatch"
    assert first["missing"] == ["   set large-community 10.10:20:30 40.40:50:60 1000:80:90"]
    assert overflow["failed_command"] == "set large-community 4294967296:1:1"
    assert overflow["status"] == "cli_rejected"
    assert overflow["commands"][overflow["failed_command_index"]]["cli_reason"] == "invalid_input"


def test_administrator_conversion_and_sorting_are_independent():
    from opennv_rosetta import parse, translate
    from opennv_rosetta.large_community import value_for

    def members(header, line):
        model = parse("eos", header + "\n   " + line.strip() + "\n")
        assert parse("eos", translate("eos", model)) == model
        (policy,) = model["opennv-rosetta:device"]["routing-policy"]["route-map"]
        (statement,) = policy["statement"]
        action = statement["set-large-community"]
        assert action["operation"] == "replace"
        return action["member"]

    trials = _load("largecomm-decimal/trial-1.json")["cases"]
    assert [c["id"] for c in trials] == [
        "origin-asdot-single",
        "origin-asdot-order",
        "origin-asdot-sort",
        "origin-decimal-order",
        "origin-decimal-sort",
        "origin-ascending",
    ]
    for index, case in enumerate(trials):
        assert case["cli_status"] == "accepted"
        header, expected = case["expected_readback"]
        submitted = members(header, case["commands"][2]["command"])
        literal = [value_for("eos", v) for v in submitted]
        assert literal == (
            ["655370:20:30"]
            if index == 0
            else ["1000:80:90", "655370:20:30", "2621480:50:60"]
            if index == 5
            else ["655370:20:30", "2621480:50:60", "1000:80:90"]
        )
        if index in (1, 3):
            assert case["status"] == "readback_mismatch"
            assert case["readback"] == [header]
            assert case["missing"] == [expected]
            assert literal == members(header, expected)
        else:
            assert case["status"] == "passed"
            assert case["readback"] == [header, expected]
            observed = members(header, case["readback"][1])
            assert sorted(literal, key=lambda v: tuple(map(int, v.split(":")))) == observed
        if index in (1, 2):
            assert submitted[:2] == ["10.10:20:30", "40.40:50:60"]
