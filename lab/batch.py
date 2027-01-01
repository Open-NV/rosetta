"""Run fixed, isolated Rosetta guest batches within Docker's CPU and memory budget."""

from __future__ import annotations

import argparse
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "lab"
PREFIX = "opennv-rosetta-lab"
GIB = 1024**3
MEMORY = {"sonic": 3, "eos": 3, "vyos": 3, "c8000v": 6, "nxos": 6}
VYOS = (
    "basic",
    "extra",
    "policy",
    "ospfv3",
    "bgpcontrols",
    "aflimits",
    "largecomm",
    "staticpaths",
    "bridgeisolation",
)
IOSXE = (
    "handoff",
    "ethernet",
    "management",
    "routing",
    "transport",
    "security",
    "servers",
    "probe",
    "survey",
    "rip",
    "bgp",
    "policy",
)
CACHE = Path.home() / "Library/Caches/opennv-rosetta"


@dataclass(frozen=True)
class Job:
    profile: str
    args: tuple[str, ...]

    @property
    def name(self):
        return f"{PREFIX}-{self.profile}"

    @property
    def memory(self):
        return MEMORY[self.profile]


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True, timeout=25).strip()


def usage_bytes(text):
    total = 0
    for line in text.splitlines():
        match = re.fullmatch(
            r"([0-9]+(?:\.[0-9]+)?)\s*(B|KiB|MiB|GiB|TiB)", line.partition("/")[0].strip()
        )
        if not match:
            raise ValueError("Unrecognized Docker memory reading")
        total += int(float(match[1]) * 1024 ** ("B", "KiB", "MiB", "GiB", "TiB").index(match[2]))
    return total


def capacity():
    info = json.loads(docker("info", "--format", '{"memory":{{.MemTotal}},"cpus":{{.NCPU}}}'))
    running = docker("stats", "--no-stream", "--format", "{{.MemUsage}}")
    # Keep one GiB for Docker and leave space for unrelated active workloads.
    return (info["memory"] - usage_bytes(running) - GIB) // GIB, info["cpus"]


def waves(jobs, memory, slots):
    """First fit by decreasing size. Each profile can own just one slot at a time."""
    groups = []
    for job in sorted(jobs, key=lambda j: -j.memory):
        if job.memory > memory or slots < 1:
            raise ValueError(f"Insufficient Docker capacity for {job.profile} ({job.memory} GiB)")
        for group in groups:
            if (
                len(group) < slots
                and job.memory + sum(x.memory for x in group) <= memory
                and all(x.profile != job.profile for x in group)
            ):
                group.append(job)
                break
        else:
            groups.append([job])
    return groups


def sonic_plan(names):
    """Pack compatible database cases into one guest, clearing CONFIG_DB between snippets."""
    plan = None
    ids = []
    for name in names:
        if not re.fullmatch(r"campaign-[a-z0-9-]+\.json", name):
            raise ValueError("Use a SONiC campaign filename from lab/sonic")
        spec = json.loads((LAB / "sonic" / name).read_bytes())
        if spec["campaign_id"] in {"sonic-frr-26", "sonic-ospf-scope-8"}:
            raise ValueError("FRR rendering campaigns require their own runner")
        ids.extend(spec.pop("source_fixture_ids"))
        spec.pop("campaign_id")
        if plan is not None and plan != spec:
            raise ValueError("SONiC campaign provenance or limits differ")
        plan = spec
    if not ids or len(ids) != len(set(ids)):
        raise ValueError("Each SONiC fixture must appear once")
    plan["limits"]["container_name"] = f"{PREFIX}-sonic"
    return {**plan, "campaign_id": "sonic-batch", "source_fixture_ids": ids}


def arguments(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--sonic",
        action="append",
        metavar="campaign-NAME.json",
        help="Combine compatible CONFIG_DB campaigns in one guest",
    )
    parser.add_argument("--eos", metavar="campaign-NAME", help="A checked-in cEOS campaign")
    parser.add_argument("--vyos", choices=VYOS)
    parser.add_argument("--iosxe", choices=IOSXE, help="A standalone Catalyst 8000V batch")
    parser.add_argument("--nxos", action="store_true", help="Attempt the experimental Nexus VM")
    parser.add_argument("--plan", action="store_true", help="Show groups without starting guests")
    parser.add_argument(
        "--cache", type=Path, default=CACHE, help="Root of the existing verified lab cache"
    )
    opts = parser.parse_args(argv)
    jobs = []
    if opts.sonic:
        sonic_plan(opts.sonic)
        jobs.append(Job("sonic", tuple(opts.sonic)))
    if opts.eos:
        allowed = re.findall(
            r"^  (campaign(?:-[a-z0-9-]+)?)\) start_container ",
            (LAB / "eos/run.sh").read_text(),
            re.M,
        )
        if opts.eos not in allowed:
            parser.error("Unknown EOS campaign. See bash lab/eos/run.sh help")
        jobs.append(Job("eos", (opts.eos,)))
    if opts.vyos:
        jobs.append(Job("vyos", (opts.vyos,)))
    if opts.iosxe:
        jobs.append(Job("c8000v", (opts.iosxe,)))
    if opts.nxos:
        jobs.append(Job("nxos", ("run",)))
    if not jobs:
        parser.error("Select one or more lab batches")
    return jobs, opts


def prepare(job, folder, cache):
    folder.mkdir(mode=0o700)
    profile = job.profile
    env = {
        **os.environ,
        "ROSETTA_BATCH_PROFILE": profile,
        "ROSETTA_CACHE_DIR": str(folder),
        "PATH": str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"],
    }
    command = ["bash", str(LAB / profile / "run.sh")]
    if profile == "sonic":
        for file in ("docker-sonic-vs.gz", "docker-sonic-vs.gz.sha256", "sonic-image.ref"):
            (folder / file).symlink_to((cache / file).resolve(strict=True))
        spec = folder / "plan.json"
        spec.write_text(json.dumps(sonic_plan(job.args), indent=2) + "\n")
        return [*command, "campaign", str(spec)], env
    if profile == "vyos":
        # Use the cached, built runner. Keep raw scratch data outside the repository.
        for suffix in ("iso", "iso.minisig"):
            (cache / ("vyos-2026.12.24-0014-rolling-generic-amd64." + suffix)).resolve(strict=True)
        image = docker("image", "inspect", "--format", "{{.Id}}", "opennv-rosetta-vyos-lab:local")
        if not re.fullmatch("sha256:[0-9a-f]{64}", image):
            raise ValueError("VyOS runner image unavailable")
        return [
            sys.executable,
            str(LAB / profile / "run-container.py"),
            str(cache),
            str(folder / "captures"),
            image,
            job.name,
            *job.args,
        ], env
    if profile == "nxos":
        env["NXOS_CAPTURE_DIR"] = str(folder)
    return [*command, *job.args], env


def active_names():
    return set(docker("ps", "--format", "{{.Names}}", "--filter", "name=^/" + PREFIX).splitlines())


def case_counts(job, folder):
    """Validate complete per-case reports when the runner supports them."""
    if job.profile == "sonic":
        from lab.sonic.verify_readback import compare

        ids = sonic_plan(job.args)["source_fixture_ids"]
        directory = folder / "campaigns/sonic-batch"
        report = json.loads((directory / "sonic-probe-summary.json").read_bytes())
        if [row["fixture_id"] for row in report["cases"]] != ids:
            raise ValueError("Unexpected SONiC case list")
        native = {
            item["id"]: json.loads(item["native"])
            for item in json.loads((ROOT / "fixtures/research/sonic.json").read_bytes())
            if item["id"] in ids
        }
        passed = sum(
            row["status"] == "passed"
            and not compare(
                native[key], json.loads((directory / f"{key}.readback.json").read_bytes())
            )
            for row, key in zip(report["cases"], ids, strict=True)
        )
        total = len(ids)
    elif job.profile == "vyos" and job.args == ("bridgeisolation",):
        from lab.vyos.bridgeisolation import report as isolation

        evidence = json.loads((folder / "captures/trial.json").read_bytes())
        passed, total = isolation.counts(evidence)
    elif job.profile == "eos":
        (report,) = (folder / "captures/campaign").glob("campaign-*.json")
        # The validator checks the exact owner name at import time. Use the
        # same isolated environment as the campaign without changing the host.
        checked = subprocess.run(
            [sys.executable, str(LAB / "eos/campaign/validate_report.py"), str(report)],
            env={**os.environ, "ROSETTA_BATCH_PROFILE": "eos"},
            stdout=subprocess.DEVNULL,
            timeout=60,
        )
        if checked.returncode:
            raise ValueError("Invalid cEOS campaign report")
        cases = json.loads(report.read_bytes())["cases"]
        passed = sum(row["status"] == "passed" for row in cases)
        total = len(cases)
    else:
        # VM exit codes describe execution. Each phase has its own acceptance checks.
        return {}
    return {"passed": passed, "failed": total - passed}


def execute(group, commands, root):
    pending = {}
    observed = set()
    results = {}
    started = time.monotonic()
    try:
        for job in group:
            command, env = commands[job]
            with (root / job.profile / "runner.log").open("xb") as log:
                pending[job] = subprocess.Popen(
                    command,
                    env=env,
                    cwd=ROOT,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    stdin=subprocess.DEVNULL,
                )
        while pending:
            if len(pending) > 1 and len(observed) < len(pending):
                running = active_names()
                sample = {job.profile for job in pending if job.name in running}
                if len(sample) > len(observed):
                    observed = sample
            for job, proc in list(pending.items()):
                if (rc := proc.poll()) is None:
                    continue
                results[job.profile] = {
                    "inputs": list(job.args),
                    "exit_code": rc,
                    "elapsed_seconds": round(time.monotonic() - started, 1),
                }
                del pending[job]
            if pending:
                time.sleep(1)
    finally:
        # The existing owners handle their own container IDs, including signal cleanup.
        for proc in pending.values():
            if proc.poll() is None:
                proc.terminate()
        for proc in pending.values():
            proc.wait()
    leftover = set(
        docker("ps", "--all", "--format", "{{.Names}}", "--filter", "name=^/" + PREFIX).splitlines()
    )
    if any(job.name in leftover for job in group):
        raise RuntimeError("A named guest remains. Check the private owner log before continuing")
    for job in group:
        result = results[job.profile]
        if result["exit_code"] == 0:
            try:
                result.update(case_counts(job, root / job.profile))
            except (KeyError, OSError, TypeError, ValueError):
                result["invalid_report"] = True
    return {
        "results": results,
        "simultaneously_running": sorted(observed),
        "elapsed_seconds": round(time.monotonic() - started, 1),
    }


def main(argv=None):
    jobs, opts = arguments(argv)
    memory, slots = capacity()
    groups = waves(jobs, memory, slots)
    for n, group in enumerate(groups, 1):
        print(
            f"Group {n}  " + " + ".join(f"{j.profile} ({j.memory} GiB)" for j in group), flush=True
        )
    if opts.plan:
        return 0
    os.umask(0o077)
    cache = opts.cache.expanduser().resolve(strict=True)
    import fcntl

    with (cache / ".batch.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError("Another lab batch is already using this cache") from None
        return run_groups(groups, cache)


def run_groups(groups, cache):
    root = Path(tempfile.mkdtemp(prefix="batch-", dir=cache))
    print("Private run directory", root, flush=True)
    commands = {job: prepare(job, root / job.profile, cache) for group in groups for job in group}
    reports = []
    for index, group in enumerate(groups):
        if index:
            free, cpus = capacity()
            if sum(job.memory for job in group) > free or len(group) > cpus:
                raise RuntimeError("Docker resources changed. Replan the remaining jobs")
        result = execute(group, commands, root)
        reports.append(result)
        (root / "summary.json").write_text(json.dumps(reports, indent=2) + "\n")
        print(json.dumps(result), flush=True)
    return int(
        any(
            r["exit_code"] or r.get("invalid_report") or r.get("failed")
            for wave in reports
            for r in wave["results"].values()
        )
    )


def interrupted(*_):
    raise KeyboardInterrupt


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGHUP, interrupted)
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except (ValueError, KeyError, RuntimeError, OSError, subprocess.SubprocessError) as error:
        sys.exit(f"Batch failed. {error}")
