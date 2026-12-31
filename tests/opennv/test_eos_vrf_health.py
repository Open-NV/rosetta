"""Check private cEOS network settings and the sequence of isolated lab runs."""

import hashlib
import json
from datetime import datetime
from pathlib import Path

import pytest

from lab.eos import vrf_health as health
from lab.eos.campaign.run import CampaignError

ROOT = Path(__file__).resolve().parents[2] / "fixtures/captures/eos"
STATIC = ROOT / "static-paths"
TAGGED = ROOT / "rip-tagged"
PROTECTED = {"read_only": True, "writable": False}
WRITABLE = {"read_only": False, "writable": True}
STABLE = {"ira_terminations": 0, "ira_delayed_restart": False, "ira_namespace_setup_assertion": 0}


def test_failed_run_had_read_only_network_settings_in_the_named_table_only():
    obs = json.loads((STATIC / "trial-4/observations.json").read_text())
    sample = json.loads((STATIC / "trial-4/health.json").read_text())
    assert obs["started"] < sample["at"] < obs["finished"]
    assert sample["default"] == {"ipv4": WRITABLE, "ipv6": WRITABLE}
    assert sample["VrfRED"] == {"ipv4": PROTECTED, "ipv6": PROTECTED}
    assert sample["agent"] == {
        "ira_terminations": 4,
        "ira_delayed_restart": True,
        "ira_namespace_setup_assertion": 5,
    }
    assert len(obs["stages"]) == 7
    for row in obs["stages"]:
        assert row["readback"] == row["repeat"]
        assert all(not tables["VrfRED"] for tables in row["readback"]["tables"].values())
    assert not json.loads((STATIC / "trial-5/observations.json").read_text())["stages"]


@pytest.mark.parametrize("raw", ["", "1 0\n" * 3, "0 1\n" * 5, "1 1\n" * 4, "0 2\n" * 4])
def test_incomplete_or_impossible_permissions_are_rejected(raw):
    with pytest.raises(CampaignError):
        health.permissions(raw)


def test_unknown_namespace_is_refused_before_any_guest_query():
    with pytest.raises(CampaignError, match="unexpected test namespace"):
        health.stack_snapshot("unused", "unrelated")


@pytest.mark.parametrize("scope", ["default", "named"])
@pytest.mark.parametrize("area", ["ipv4", "ipv6", "kernel", "vm"])
def test_fail_if_either_network_stack_is_read_only_or_other_settings_writable(scope, area):
    snapshot = {name: health.permissions("0 1\n0 1\n1 0\n1 0\n") for name in ("default", "named")}
    snapshot["agent"] = STABLE.copy()
    health.check_stack(snapshot)
    snapshot[scope][area] = PROTECTED if area in {"ipv4", "ipv6"} else WRITABLE
    with pytest.raises(CampaignError):
        health.check_stack(snapshot)


@pytest.mark.parametrize("symptom", STABLE)
def test_routing_agent_failures_block_a_pass(symptom):
    snapshot = {name: health.permissions("0 1\n0 1\n1 0\n1 0\n") for name in ("default", "named")}
    snapshot["agent"] = {**STABLE, symptom: 1}
    with pytest.raises(CampaignError, match="instability"):
        health.check_stack(snapshot)


def test_guest_runs_do_not_overlap_and_only_healthy_guests_count_as_passes():
    end = None
    for folder, number, success in (
        (STATIC, 4, False),
        (STATIC, 5, False),
        (TAGGED, 7, True),
        (STATIC, 6, True),
        (TAGGED, 8, True),
    ):
        directory = folder / f"trial-{number}"
        meta = json.loads((directory / "provenance.json").read_text())
        data = json.loads((directory / "observations.json").read_text())
        assert meta["removed"] and meta["container"] == {
            "network": "none",
            "cpu_limit": 1,
            "memory_limit_bytes": 3 * 1024**3,
            "mounts": 0,
        }
        start = datetime.fromisoformat(meta["started_utc"])
        assert end is None or end <= start
        end = datetime.fromisoformat(meta["finished_utc"])
        assert start < end and (meta["exit_status"] == 0) is success
        assert data["complete"] is success
        assert set(meta["artifact_sha256"]) == (
            {"observations.json", "health.json"} if number == 4 else {"observations.json"}
        )
        for name, digest in meta["artifact_sha256"].items():
            assert hashlib.sha256((directory / name).read_bytes()).hexdigest() == digest
        if success:
            assert "lab/eos/vrf_health.py" in meta["runner_sha256"]
            health.check_stack(data["health"])
            assert data["health"]["agent"] == STABLE
            for scope in ("default", "named"):
                assert data["health"][scope] == {
                    "ipv4": WRITABLE,
                    "ipv6": WRITABLE,
                    "kernel": PROTECTED,
                    "vm": PROTECTED,
                }
