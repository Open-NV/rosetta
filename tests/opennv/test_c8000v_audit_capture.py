"""Exercise the captured IOS XE accounting differences without live devices."""

import hashlib
import json
from datetime import datetime
from pathlib import Path

import pytest

from lab.c8000v import replay_audit as probe
from opennv_rosetta import ROOT, check_device, parse, translate

ROOT_DIR = Path(__file__).parents[2]
TRIAL = ROOT_DIR / "fixtures/captures/iosxe/c8000v-audit/trial-1"
OBS = json.loads((TRIAL / "observations.json").read_bytes())
META = json.loads((TRIAL / "provenance.json").read_bytes())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def test_scoped_capture_is_reproducible_without_raw_terminal_output():
    assert META["platform"] == "iosxe" and META["release"] == "17.18.5"
    assert META["runner_revision"] == "cd706a3ea3f429f9c0400a2b76758e11afc15373"
    assert META["runner_sha256"][META["candidate"]] == probe.EXPECTED
    assert META["runner_sha256"]["lab/c8000v/replay_audit.py"] == digest(
        Path(probe.__file__).read_bytes()
    )
    assert (
        digest((TRIAL / "provenance.json").read_bytes())
        == "64cac35362f207801fd46f3015bc0fd5cae90ff618d68dbdeaf4ddd0b218a171"
    )
    assert META["artifact_sha256"] == {
        name: digest((TRIAL / name).read_bytes())
        for name in ("observations.json", "selected-1.cfg", "selected-2.cfg")
    }
    assert META["removed"] is True and META["resources"]["network"] == "none"
    assert META["resources"]["cpus"] == 1 and META["resources"]["host_mounts"] is False
    assert datetime.fromisoformat(META["started_utc"]) < datetime.fromisoformat(
        META["finished_utc"]
    )
    assert META["exit_code"] == 3 and META["matched_both"] == 12 and META["expected_lines"] == 18
    rows = ["ROSETTA-C8000V audit v1"]
    for index, item in enumerate(OBS["steps"], 1):
        rows.append(f"{index}|{item['status']}")
    assert all(item["status"] == "prompt" for item in OBS["steps"])
    assert OBS["first"] == OBS["second"]
    for phase in ("first", "second"):
        rows.extend(f"{phase}|{line}" for line in OBS[phase]["selected"])
        assert OBS[phase]["unclassified"] == 0
        rows.append(f"{phase}|unclassified|0")
    raw = "\n".join(rows) + "\n"
    assert digest(raw.encode("ascii")) == META["projection_sha256"]
    assert probe.decode(raw) == OBS


@pytest.mark.parametrize("number,key", [(1, "first"), (2, "second")])
def test_differences_survive_typed_replay(number, key):
    plan = probe.commands()
    readback = (TRIAL / f"selected-{number}.cfg").read_text()
    selected = readback.splitlines()
    assert selected == OBS[key]["selected"]
    assert set(selected) <= set(plan)
    absent = [i for i, cmd in enumerate(plan, 1) if cmd not in selected]
    assert absent == [2, 3, 4, 7, 8, 9]
    assert all("group radius" in plan[i - 1] for i in absent[:5])
    assert plan[8] == "aaa accounting commands 1 LAB-OFF none"
    assert "aaa accounting exec LAB-OFF none" in selected
    model = parse("iosxe", readback)
    assert parse("iosxe", translate("iosxe", model)) == model
    rows = model[ROOT]["aaa-servers"]["command-method-list"]
    assert sorted(r["privilege-level"] for r in rows) == [5, 15]
    assert all(r["method"] == ["group tacacs+"] for r in rows)
    assert len(model[ROOT]["snmp-views"]["view-rule"]) == 6
    source = probe.PLAN.read_text()
    assert set(s for s in plan if s.startswith("snmp-server view ")) <= set(selected)
    result = check_device("iosxe", source, readback=readback)
    assert result.comparison == "different" and not result.passed_offline_checks
    assert result.candidate.round_trip and result.readback.round_trip
    assert {
        "aaa-command-accounting-radius-support-review-required",
        "aaa-accounting-disabled-review-required",
        "snmp-view-wildcard-review-required",
    } <= set(result.candidate.issues)
