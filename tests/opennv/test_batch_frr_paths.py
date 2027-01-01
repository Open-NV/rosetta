"""Batch integration for the isolated SONiC OSPF paths trial."""

import json
import subprocess

from lab import batch
from lab.sonic.split.ospf import run


def test_frr_paths_is_a_dedicated_batch_job():
    jobs, opts = batch.arguments(
        ["--sonic-ospf-paths", "--eos", "ospf-paths", "--vyos", "ospfpaths", "--plan"]
    )
    assert opts.plan
    assert [(job.profile, job.args) for job in jobs] == [
        ("sonic-ospf-paths", ("ospf-paths",)),
        ("eos", ("ospf-paths",)),
        ("vyos", ("ospfpaths",)),
    ]
    assert len({job.name for job in jobs}) == 3
    assert batch.Job("sonic-ospf-paths", ()).name == "opennv-rosetta-lab-sonic-ospf-paths"
    assert run.OWNER == "opennv.rosetta.sonic.ospf.paths"
    assert run.frr_lab.container_name(run.OWNER) == jobs[0].name
    assert len(batch.waves(jobs, 6.5, 3)) == 1
    assert len(batch.waves(jobs, 6, 3)) == 2
    assert len(batch.waves(jobs, 6.5, 2)) == 2


def test_prepare_uses_module_runner(tmp_path):
    job = batch.Job("sonic-ospf-paths", ("ospf-paths",))
    folder = tmp_path / job.profile
    command, env = batch.prepare(job, folder, tmp_path)
    assert command == [batch.sys.executable, "-m", "lab.sonic.split.ospf.run"]
    assert env["ROSETTA_BATCH_PROFILE"] == job.profile
    assert env["ROSETTA_CACHE_DIR"] == str(folder)


def test_completed_frr_measurements_are_counted_on_exit_one(monkeypatch, tmp_path):
    job = batch.Job("sonic-ospf-paths", ("ospf-paths",))
    folder = tmp_path / job.profile
    folder.mkdir()
    report = {"phase": "complete", "observations": {}}
    monkeypatch.setattr(run, "issues", lambda data: ["higher-cost-red", "restored-blue"])

    class Finished:
        def __init__(self, command, *, stdout, **kwargs):
            stdout.write((json.dumps(report) + "\n").encode())

        def poll(self):
            return 1

        def wait(self):
            return 1

    monkeypatch.setattr(subprocess, "Popen", Finished)
    monkeypatch.setattr(batch, "docker", lambda *args: "")
    result = batch.execute([job], {job: (["runner"], {})}, tmp_path)
    assert result["results"][job.profile] == {
        "inputs": ["ospf-paths"],
        "exit_code": 1,
        "elapsed_seconds": result["results"][job.profile]["elapsed_seconds"],
        "passed": 3,
        "failed": 2,
    }


def test_frr_report_counts_unique_failed_stages(tmp_path, monkeypatch):
    job = batch.Job("sonic-ospf-paths", ("ospf-paths",))
    (tmp_path / "runner.log").write_text('{"observations": {}}\n')
    monkeypatch.setattr(run, "issues", lambda data: ["one-red", "one-blue", "restored-red"])
    assert batch.case_counts(job, tmp_path) == {"passed": 3, "failed": 2}


def test_memory_uses_half_gib_slots_after_reserve(monkeypatch):
    def docker(command, *args):
        if command == "info":
            return json.dumps({"memory": 8 * batch.GIB, "cpus": 4})
        return "450MiB / 8GiB"

    monkeypatch.setattr(batch, "docker", docker)
    assert batch.capacity() == (6.5, 4)


def test_runner_measurement_failure_keeps_machine_readable_output(tmp_path, monkeypatch, capsys):
    from pathlib import Path

    sample = Path(__file__).resolve().parents[2] / "fixtures/captures/ospf-paths/sonic-4.json"
    data = json.loads(sample.read_bytes())
    data["observations"]["one"]["red"]["replies"] = 2
    monkeypatch.setattr(run.frr_lab, "execute", lambda *a, **kw: data)
    assert run.main() == 1
    log = capsys.readouterr()
    (tmp_path / "runner.log").write_text(log.out + log.err)
    assert batch.case_counts(batch.Job("sonic-ospf-paths", ("ospf-paths",)), tmp_path) == {
        "passed": 4,
        "failed": 1,
    }
