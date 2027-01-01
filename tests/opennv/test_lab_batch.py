"""Exercise the scheduler and report checks without Docker or licensed images."""

import json
import subprocess
from pathlib import Path

import pytest

from lab import batch

SONIC = ("campaign-netconf-startup-6.json", "campaign-port-rates-7.json")
EOS = ("campaign-link-openconfig",)


def test_docker_capacity_accounts_for_existing_workloads(monkeypatch):
    def docker(command, *args):
        if command == "info":
            return json.dumps({"memory": 8 * batch.GIB, "cpus": 4})
        assert command == "stats"
        return "768.0MiB / 2GiB\n0.25GiB / 8GiB"

    monkeypatch.setattr(batch, "docker", docker)
    assert batch.capacity() == (6, 4)
    with pytest.raises(ValueError):
        batch.usage_bytes("unavailable")


def test_two_concurrent_guests_and_large_vms_on_their_own():
    jobs, opts = batch.arguments(
        [
            "--eos",
            *EOS,
            "--sonic",
            SONIC[0],
            "--sonic",
            SONIC[1],
            "--vyos",
            "extra",
            "--iosxe",
            "handoff",
            "--nxos",
            "--plan",
        ]
    )
    assert opts.plan
    assert [[j.profile for j in group] for group in batch.waves(jobs, 6, 12)] == [
        ["c8000v"],
        ["nxos"],
        ["sonic", "eos"],
        ["vyos"],
    ]
    assert len({job.name for job in jobs}) == len(jobs)
    assert len(batch.waves(jobs, 25, 1)) == 5
    assert len(batch.waves(jobs, 25, 8)) == 1
    with pytest.raises(ValueError, match="Insufficient"):
        batch.waves(jobs, 5, 4)


def test_combined_sonic_plan_keeps_limits_and_rejects_overlap():
    spec = batch.sonic_plan(SONIC)
    assert len(spec["source_fixture_ids"]) == 13
    assert spec["limits"]["container_name"] == batch.Job("sonic", SONIC).name
    assert spec["limits"]["network"] == "none"
    with pytest.raises(ValueError, match="once"):
        batch.sonic_plan(SONIC + SONIC)
    with pytest.raises(ValueError):
        batch.sonic_plan(("../campaign-other.json",))
    with pytest.raises(SystemExit):
        batch.arguments(["--eos", "start"])


def test_plan_never_starts_a_guest(monkeypatch, capsys):
    monkeypatch.setattr(batch, "capacity", lambda: (6, 2))
    monkeypatch.setattr(batch, "prepare", lambda *args: pytest.fail("started guest"))
    assert batch.main(["--eos", *EOS, "--sonic", SONIC[0], "--plan"]) == 0
    assert "sonic (3 GiB) + eos (3 GiB)" in capsys.readouterr().out


def test_nonzero_exit_missing_report_and_actual_overlap(monkeypatch, tmp_path):
    jobs = [batch.Job("eos", EOS), batch.Job("sonic", SONIC)]
    for job in jobs:
        (tmp_path / job.profile).mkdir()
    monkeypatch.setattr(batch, "active_names", lambda: {job.name for job in jobs})
    monkeypatch.setattr(batch, "docker", lambda *args: "")

    class Guest:
        def __init__(self, command, **kwargs):
            self.rc = command[0]

        def poll(self):
            return self.rc

    monkeypatch.setattr(subprocess, "Popen", Guest)
    commands = {job: ([index], {}) for index, job in enumerate(jobs)}
    result = batch.execute(jobs, commands, tmp_path)
    assert result["results"]["sonic"]["exit_code"] == 1
    assert result["results"]["eos"]["invalid_report"]
    assert result["simultaneously_running"] == ["eos", "sonic"]
    monkeypatch.setattr(batch, "docker", lambda *args: jobs[0].name)
    for job in jobs:
        (tmp_path / job.profile / "runner.log").unlink()
    with pytest.raises(RuntimeError, match="guest remains"):
        batch.execute(jobs, commands, tmp_path)


def test_interrupt_stops_and_waits_for_each_owner(monkeypatch, tmp_path):
    jobs = [batch.Job("eos", EOS), batch.Job("sonic", SONIC)]
    events = []

    class Guest:
        def __init__(self, command, **kwargs):
            self.profile = command[0]

        def poll(self):
            return None

        def terminate(self):
            events.append(("terminate", self.profile))

        def wait(self):
            events.append(("wait", self.profile))

    for job in jobs:
        (tmp_path / job.profile).mkdir()

    def interrupt():
        raise KeyboardInterrupt

    monkeypatch.setattr(batch, "active_names", interrupt)
    monkeypatch.setattr(subprocess, "Popen", Guest)
    with pytest.raises(KeyboardInterrupt):
        batch.execute(jobs, {j: ([j.profile], {}) for j in jobs}, tmp_path)
    assert events == [(action, j.profile) for action in ("terminate", "wait") for j in jobs]


def test_parallel_capture_and_per_case_validation(tmp_path):
    capture = json.loads(
        (
            Path(__file__).parents[2] / "fixtures/captures/batch/ethernet-and-netconf.json"
        ).read_bytes()
    )
    assert capture["simultaneously_running"] == ["eos", "sonic"]
    assert capture["results"]["eos"]["passed"] == 4
    job = batch.Job("sonic", SONIC)
    directory = tmp_path / "campaigns/sonic-batch"
    directory.mkdir(parents=True)
    cases = []
    for filename in job.args:
        plan = json.loads((batch.LAB / "sonic" / filename).read_bytes())
        for key in plan["source_fixture_ids"]:
            cases.append({"fixture_id": key, "status": "passed"})
            saved = json.loads(
                (
                    batch.ROOT
                    / "fixtures/captures/sonic/campaigns"
                    / plan["campaign_id"]
                    / f"{key}.json"
                ).read_bytes()
            )
            last = directory / f"{key}.readback.json"
            last.write_text(json.dumps(saved["sanitized_readback_config"]))
    report = directory / "sonic-probe-summary.json"
    report.write_text(json.dumps({"cases": cases}))
    assert batch.case_counts(job, tmp_path) == {"passed": 13, "failed": 0}
    assert capture["results"]["sonic"]["passed"] == len(cases)
    last.write_text("{}")
    assert batch.case_counts(job, tmp_path)["failed"] == 1
    report.write_text(json.dumps({"cases": cases[1:]}))
    with pytest.raises(ValueError):
        batch.case_counts(job, tmp_path)
