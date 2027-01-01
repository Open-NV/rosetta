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
        ["vyos", "sonic"],
        ["eos"],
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


@pytest.mark.parametrize("plan", ["ntp-review", "ntp-recovery"])
def test_vyos_ntp_batch_uses_commit_review_runner(plan, tmp_path):
    jobs, _ = batch.arguments(["--vyos", plan, "--sonic", "campaign-ntp-8.json"])
    vyos = next(job for job in jobs if job.profile == "vyos")
    for suffix in ("iso", "iso.minisig"):
        (tmp_path / ("vyos-2026.12.24-0014-rolling-generic-amd64." + suffix)).touch()
    command, env = batch.prepare(vyos, tmp_path / "vyos", tmp_path)
    assert env["ROSETTA_VYOS_ISO_DIR"] == str(tmp_path)
    assert command[:3] == [
        "bash",
        str(batch.LAB / "vyos/commit_review/run.sh"),
        str(tmp_path / "vyos/captures"),
    ]
    assert command[3] == ("ntp_review" if plan == "ntp-review" else "ntp_recovery")
    assert env["ROSETTA_BATCH_CONTAINER_NAME"] == vyos.name


def test_vyos_ntp_counts_compare_snapshots_and_stage_outcomes(monkeypatch, tmp_path):
    from lab.vyos.ntp_review import report

    expected = json.loads(
        (batch.ROOT / "fixtures/captures/vyos/ntp-review/settings.json").read_bytes()
    )
    observed_path = tmp_path / "captures/observed.tsv"
    observed_path.parent.mkdir()
    observed_path.write_text("captured", encoding="ascii")
    monkeypatch.setattr(report, "export", lambda plan, text: expected)
    job = batch.Job("vyos", ("ntp-review",))
    result = batch.case_counts(job, tmp_path)
    assert result == {"passed": 1 + len(expected["stages"]), "failed": 0}

    changed = json.loads(json.dumps(expected))
    changed["stages"][0]["reason"] = "unspecified"
    monkeypatch.setattr(report, "export", lambda plan, text: changed)
    result = batch.case_counts(job, tmp_path)
    assert result == {"passed": len(expected["stages"]), "failed": 1}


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


def test_iosxe_eogre_is_schedulable_and_reports_two_read_matches(tmp_path):
    jobs, _ = batch.arguments(["--iosxe", "eogre", "--eos", *EOS, "--plan"])
    iosxe = next(job for job in jobs if job.profile == "c8000v")
    assert iosxe.args == ("eogre",)
    # The six GiB Catalyst guest remains subject to the same capacity rules.
    assert [[job.profile for job in group] for group in batch.waves(jobs, 9, 2)] == [
        ["c8000v", "eos"]
    ]

    capture_dir = tmp_path / "captures"
    capture_dir.mkdir()
    projection = (
        batch.ROOT / "fixtures/captures/iosxe/c8000v-eogre/trial-6/projection.txt"
    ).read_bytes()
    capture = capture_dir / "c8000v-eogre.psv"
    capture.write_bytes(projection)
    assert batch.case_counts(iosxe, tmp_path) == {"passed": 37, "failed": 0}

    rows = projection.splitlines()
    fields = rows[0].split(b"|")
    fields[-1] = b"0"
    rows[0] = b"|".join(fields)
    capture.write_bytes(b"\n".join(rows) + b"\n")
    assert batch.case_counts(iosxe, tmp_path) == {"passed": 36, "failed": 1}


def test_released_memory_counts_other_jobs_at_their_limit(monkeypatch):
    eos = batch.Job("eos", EOS)
    sonic = batch.Job("sonic", SONIC)
    vyos = batch.Job("vyos", ("bridgeisolation",))
    large = batch.Job("c8000v", ("handoff",))

    def docker(command, *args):
        if command == "info":
            return json.dumps({"memory": 8 * batch.GIB, "cpus": 3})
        assert command == "stats"
        return f"{eos.name}\t1.5GiB / 3GiB\nother\t1GiB / 4GiB"

    monkeypatch.setattr(batch, "docker", docker)
    assert batch.capacity([eos]) == (3, 2)
    assert batch.ready_jobs([eos], [large, eos, vyos, sonic]) == [vyos]
    # Even if VyOS is still booting and missing from stats, reserve all its RAM.
    assert batch.capacity([eos, vyos]) == (0, 1)
    assert batch.ready_jobs([eos, vyos], [sonic]) == []


@pytest.mark.parametrize("leftover", [False, True])
def test_sonic_can_release_its_slot_to_vyos_while_eos_runs(monkeypatch, tmp_path, leftover):
    eos = batch.Job("eos", EOS)
    sonic = batch.Job("sonic", SONIC)
    vyos = batch.Job("vyos", ("bridgeisolation",))
    jobs = (eos, sonic, vyos)
    for job in jobs:
        (tmp_path / job.profile).mkdir()
    commands = {job: ([job], {}) for job in jobs}
    active = set()
    events = []
    clock = [0]

    class Guest:
        def __init__(self, command, **kwargs):
            self.job = command[0]
            events.append(("start", self.job.profile))
            active.add(self.job.name)
            self.finish = {"sonic": 1, "eos": 3, "vyos": 2}[self.job.profile]

        def poll(self):
            if clock[0] >= self.finish:
                events.append(("stop", self.job.profile))
                active.discard(self.job.name)
                return 0
            return None

        def terminate(self):
            active.discard(self.job.name)

        def wait(self):
            assert self.job.name not in active

    def advance(seconds):
        clock[0] += seconds

    monkeypatch.setattr(batch.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(batch.time, "sleep", advance)
    monkeypatch.setattr(batch, "capacity", lambda pending: (3, 1))
    monkeypatch.setattr(batch, "case_counts", lambda *args: {"passed": 1})
    monkeypatch.setattr(batch, "active_names", lambda: set(active))
    monkeypatch.setattr(
        batch, "docker", lambda *args: sonic.name if leftover else "\n".join(active)
    )
    monkeypatch.setattr(subprocess, "Popen", Guest)
    waiting = [vyos]
    if leftover:
        with pytest.raises(RuntimeError, match="guest remains"):
            batch.execute([eos, sonic], commands, tmp_path, waiting=waiting)
        assert waiting == [vyos]
        assert ("start", "vyos") not in events
        assert not active
        return
    report = batch.execute([eos, sonic], commands, tmp_path, waiting=waiting)
    assert not waiting and not active
    assert events == [
        ("start", "eos"),
        ("start", "sonic"),
        ("stop", "sonic"),
        ("start", "vyos"),
        ("stop", "vyos"),
        ("stop", "eos"),
    ]
    assert report["observed_overlaps"] == [["eos", "sonic"], ["eos", "vyos"]]
    assert report["results"]["vyos"]["elapsed_seconds"] == 1
    assert report["elapsed_seconds"] == 3


def test_only_vyos_receives_the_console_input(monkeypatch, tmp_path):
    eos = batch.Job("eos", EOS)
    vyos = batch.Job("vyos", ("bridgeisolation",))
    events = []

    # Use real child pipes and a synthetic value. Nothing private goes to the log.
    def prepare(job, folder, cache):
        folder.mkdir()
        script = (
            "import sys; assert sys.stdin.buffer.read() == b'synthetic\\n'"
            if job == vyos
            else "import sys; assert sys.stdin.buffer.read() == b''"
        )
        return [batch.sys.executable, "-c", script], {}

    def prompt(_):
        events.append("prompt")
        return "synthetic"

    monkeypatch.setattr(batch, "prepare", prepare)
    monkeypatch.setattr(batch.getpass, "getpass", prompt)
    monkeypatch.setattr(batch, "docker", lambda *args: "")
    monkeypatch.setattr(batch, "case_counts", lambda *args: {"passed": 1})
    assert batch.run_groups([[eos, vyos]], tmp_path) == 0
    assert events == ["prompt"]
    for file in tmp_path.rglob("*"):
        if file.is_file():
            assert b"synthetic" not in file.read_bytes()


def test_missing_console_input_stops_before_boot(monkeypatch, tmp_path):
    vyos = batch.Job("vyos", ("bridgeisolation",))
    monkeypatch.setattr(batch, "prepare", lambda *args: None)
    monkeypatch.setattr(batch.getpass, "getpass", lambda _: "")
    monkeypatch.setattr(batch, "execute", lambda *a, **kw: pytest.fail("unexpected guest launch"))
    with pytest.raises(ValueError, match="console"):
        batch.run_groups([[vyos]], tmp_path)


def test_saved_lab_overlap_relates_each_guest_to_its_own_results():
    root = Path(__file__).parents[2] / "fixtures/captures/batch"
    first, second = [
        json.loads((root / f"isolation-and-mclag-{n}.json").read_bytes()) for n in (1, 2)
    ]
    assert first["results"]["vyos"]["exit_code"] != 0
    assert "passed" not in first["results"]["vyos"]
    assert first["results"]["sonic"]["passed"] == 24
    assert second["observed_overlaps"] == [["eos", "sonic"], ["sonic", "vyos"]]
    rows = second["results"]
    assert {key: r["passed"] for key, r in rows.items()} == {"eos": 6, "sonic": 12, "vyos": 4}
    assert all(r["exit_code"] == r["failed"] == 0 for r in rows.values())
    assert second["elapsed_seconds"] < sum(r["elapsed_seconds"] for r in rows.values())
    from lab.vyos.bridgeisolation import report

    trial = json.loads((root.parent / "vyos/bridgeisolation/trial-2.json").read_bytes())
    assert report.counts(trial) == (4, 4)
