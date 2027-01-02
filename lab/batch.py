"""Run fixed, isolated Rosetta guest batches within Docker's CPU and memory budget."""

from __future__ import annotations

import argparse
import getpass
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
MEMORY = {
    "sonic": 3,
    "sonic-macsec": 3,
    "sonic-ospf-paths": 0.5,
    "eos": 3,
    "vyos": 3,
    "c8000v": 6,
    "nxos": 6,
}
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
    "bridgeproxy",
    "cdp-wire",
    "ospfpaths",
    "packet-directions",
    "ntp-review",
    "ntp-recovery",
)
IOSXE = (
    "appnav",
    "cdp-filter",
    "cdp-filter-active",
    "cdp-wire",
    "dhcpv6-pd",
    "eogre",
    "handoff",
    "ethernet",
    "management",
    "routing",
    "transport",
    "links",
    "security",
    "servers",
    "probe",
    "survey",
    "levels",
    "epc",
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
        profile = "sonic" if self.profile == "sonic-macsec" else self.profile
        return f"{PREFIX}-{profile}"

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


def capacity(reserved=()):
    """Count other containers at actual use and running jobs at their full limits."""
    info = json.loads(docker("info", "--format", '{"memory":{{.MemTotal}},"cpus":{{.NCPU}}}'))
    if reserved:
        names = {job.name for job in reserved}
        rows = docker("stats", "--no-stream", "--format", "{{.Name}}\t{{.MemUsage}}")
        others = []
        for line in rows.splitlines():
            name, sep, usage = line.partition("\t")
            if not sep or not name or not usage:
                raise ValueError("Unrecognized Docker container memory reading")
            if name not in names:
                others.append(usage)
        running = "\n".join(others)
    else:
        running = docker("stats", "--no-stream", "--format", "{{.MemUsage}}")
    # Reserve even if a runner is still booting or no longer appears in Docker stats.
    memory = (info["memory"] - usage_bytes(running) - GIB) // (GIB // 2) / 2
    return memory - sum(job.memory for job in reserved), info["cpus"] - len(reserved)


def waves(jobs, memory, slots):
    """Pack by memory and give the emulated VyOS boot a head start among equal sizes."""
    groups = []
    for job in sorted(jobs, key=lambda j: (-j.memory, j.profile != "vyos")):
        if job.memory > memory or slots < 1:
            raise ValueError(f"Insufficient Docker capacity for {job.profile} ({job.memory} GiB)")
        for group in groups:
            if (
                len(group) < slots
                and job.memory + sum(x.memory for x in group) <= memory
                and all(x.name != job.name for x in group)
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
    parser.add_argument(
        "--sonic-ospf-paths",
        action="store_true",
        help="Run the isolated five-stage SONiC FRR OSPF paths trial",
    )
    parser.add_argument(
        "--sonic-macsec",
        action="store_true",
        help="Check the four fixed SONiC MACsec metadata cases in an isolated guest",
    )
    parser.add_argument(
        "--eos",
        action="append",
        metavar="NAME",
        help="A cEOS check. Repeat for compatible access switch readbacks in one boot",
    )
    parser.add_argument(
        "--eos-access",
        action="store_true",
        help="Replay all compatible cEOS access campaigns in one boot",
    )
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
    if opts.sonic_ospf_paths:
        jobs.append(Job("sonic-ospf-paths", ("ospf-paths",)))
    if opts.sonic_macsec:
        jobs.append(Job("sonic-macsec", ("macsec-metadata",)))
    if opts.eos_access:
        from lab.eos.campaign.reuse import PLANS

        if opts.eos:
            parser.error("Select --eos-access or specific --eos campaigns")
        opts.eos = list(PLANS)
    if opts.eos:
        allowed = re.findall(
            r"^  (campaign(?:-[a-z0-9-]+)?)\) start_container ",
            (LAB / "eos/run.sh").read_text(),
            re.M,
        )
        if len(opts.eos) > 1:
            from lab.eos.campaign.reuse import plan

            try:
                plan(opts.eos)
            except ValueError as error:
                parser.error(str(error))
        if any(
            name
            not in {
                "bgp-reflector",
                "learning",
                "lldp",
                "vmtracer",
                "timed-session",
                "ospf-paths",
                "dns-order",
                "stp-guard",
                "stp-live",
                "stp-recovery",
                "stp-precedence",
                "stp-filter",
                "license-help",
                "macsec-status",
                "macsec-portable",
                "macsec-attachment",
                "fdb-openconfig",
                "environment",
            }
            and name not in allowed
            for name in opts.eos
        ):
            parser.error("Unknown EOS campaign. See bash lab/eos/run.sh help")
        jobs.append(Job("eos", tuple(opts.eos)))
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
    if profile == "eos" and len(job.args) > 1:
        return [*command, "batch-readback", *job.args], env
    if profile == "sonic-ospf-paths":
        return [sys.executable, "-m", "lab.sonic.split.ospf.run"], env
    if profile in {"sonic", "sonic-macsec"}:
        for file in ("docker-sonic-vs.gz", "docker-sonic-vs.gz.sha256", "sonic-image.ref"):
            (folder / file).symlink_to((cache / file).resolve(strict=True))
        if profile == "sonic-macsec":
            env["ROSETTA_BATCH_PROFILE"] = "sonic"
            return ["bash", str(LAB / "sonic/run.sh"), "macsec-metadata"], env
        spec = folder / "plan.json"
        spec.write_text(json.dumps(sonic_plan(job.args), indent=2) + "\n")
        return [*command, "campaign", str(spec)], env
    if profile == "vyos":
        for suffix in ("iso", "iso.minisig"):
            (cache / ("vyos-2026.12.24-0014-rolling-generic-amd64." + suffix)).resolve(strict=True)
        if job.args in {("ntp-review",), ("ntp-recovery",)}:
            env["ROSETTA_VYOS_ISO_DIR"] = str(cache)
            env["ROSETTA_BATCH_CONTAINER_NAME"] = job.name
            plan = "ntp_review" if job.args == ("ntp-review",) else "ntp_recovery"
            return [
                "bash",
                str(LAB / "vyos/commit_review/run.sh"),
                str(folder / "captures"),
                plan,
            ], env
        # Use the cached, built runner. Keep raw scratch data outside the repository.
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


def eos_counts(names, captures):
    # One interpreter for all reports. Owner validation uses the runner environment.
    checked = subprocess.run(
        [sys.executable, "-m", "lab.eos.campaign.compare", str(captures), *names],
        cwd=ROOT,
        env={**os.environ, "ROSETTA_BATCH_PROFILE": "eos"},
        capture_output=True,
        timeout=60,
    )
    if checked.returncode:
        raise ValueError("Invalid cEOS campaign report")
    return json.loads(checked.stdout)


def case_counts(job, folder):
    """Validate complete per-case reports when the runner supports them."""
    if job.profile == "sonic-macsec":
        from lab.sonic.macsec.report import report as public_report

        report = json.loads((folder / "macsec-metadata-result.json").read_bytes())
        checks = report["checks"]
        bits = [row["exact_match_in_guest"] for row in checks]
        if not all(type(bit) is bool for bit in bits):
            raise ValueError("Unexpected SONiC MACsec result type")
        expected = public_report(
            "".join("1" if bit else "0" for bit in bits),
            report["archive_sha256"],
            report["image_config_id"],
            batch=True,
        )
        del report["observed_utc"]
        if report != expected:
            raise ValueError("Unexpected SONiC MACsec case report")
        return {"passed": sum(bits), "failed": len(bits) - sum(bits)}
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
    elif job.profile == "sonic-ospf-paths":
        from lab.sonic.split.ospf.guest import STAGES
        from lab.sonic.split.ospf.run import issues

        report = json.loads((folder / "runner.log").read_bytes())
        failures = issues(report)
        failed_stages = sum(
            any(issue.startswith(stage + "-") for issue in failures) for stage in STAGES
        )
        return {"passed": len(STAGES) - failed_stages, "failed": failed_stages}
    elif job.profile == "c8000v" and job.args == ("links",):
        from lab.c8000v.routing_report import summary

        report = summary(folder / "captures/c8000v-links.psv", links=True)
        return {"confirmed": report["confirmed"], "grades": report["counts"]}
    elif job.profile == "c8000v" and job.args == ("epc",):
        from lab.c8000v.replay_epc import summary

        report = summary(folder / "captures/c8000v-epc.psv")
        passed = sum(row["passed"] for row in report.values())
        return {"passed": passed, "failed": len(report) - passed}
    elif job.profile == "c8000v" and job.args == ("levels",):
        from lab.c8000v.survey_report import levels

        report = levels(folder / "captures/c8000v-levels.psv")
        return {
            "package_table_observed": report["reported_packages"] is not None,
            "usage_observed": report["usage_observations"] is not None,
        }
    elif job.profile == "c8000v" and job.args == ("dhcpv6-pd",):
        from lab.c8000v.replay_pd import replay

        report = replay((folder / "captures/c8000v-dhcpv6-pd.psv").read_bytes())
        matched = report["counts"].get("matched", 0)
        total = sum(report["counts"].values())
        return {"passed": matched, "failed": total - matched}
    elif job.profile == "c8000v" and job.args in {
        ("appnav",),
        ("cdp-filter",),
        ("cdp-filter-active",),
    }:
        if job.args == ("appnav",):
            from lab.c8000v.replay_appnav import replay
        else:
            from lab.c8000v.replay_cdp_filter import replay

        report = replay(
            (folder / f"captures/c8000v-{job.args[0]}.psv").read_bytes().decode("ascii")
        )
        states = report["by_status"]
        first, repeat = (set(report["readback"][key]) for key in ("first", "repeat"))
        extra = {}
        if job.args != ("appnav",):
            if ("activation" in report) != (job.args == ("cdp-filter-active",)):
                raise ValueError("Unexpected CDP activation trial")
            if "activation" in report:
                extra = {key: report[key] for key in ("before", "activation", "after")}
        # Default interfaces and command-mode changes are not service settings.
        accepted = set(states["accepted"]) - {"interface", "global-exit", "edge-exit"}
        return {
            **extra,
            "matched_twice": len(accepted & first & repeat),
            "accepted_without_two_matches": len(accepted - (first & repeat)),
            **{key: len(ids) for key, ids in states.items() if key != "accepted"},
        }
    elif job.profile == "c8000v" and job.args == ("cdp-wire",):
        from lab.c8000v.replay_cdp_wire import counts, replay

        report = replay((folder / "captures/c8000v-cdp-wire.psv").read_bytes())
        passed, total = counts(report)
    elif job.profile == "c8000v" and job.args == ("eogre",):
        from lab.c8000v.replay_eogre import replay

        report = replay((folder / "captures/c8000v-eogre.psv").read_bytes())
        matched = report["counts"].get("matched", 0)
        total = sum(report["counts"].values())
        return {"passed": matched, "failed": total - matched}
    elif job.profile == "vyos" and job.args == ("packet-directions",):
        from lab.vyos.packet_directions.report import counts, decode

        capture = folder / "captures"
        result = json.loads((capture / "result.json").read_bytes())
        progress = (capture / "progress.txt").read_bytes().decode("ascii")
        code = result["exit_code"]
        if decode(progress, code) != result:
            raise ValueError("Capture summary disagrees with guest counts")
        passed, total = counts(progress, code)
    elif job.profile == "vyos" and job.args == ("ospfpaths",):
        from lab.vyos.ospfpaths.report import counts

        report = json.loads((folder / "captures/trial.json").read_bytes())
        passed, total = counts(report)
    elif job.profile == "vyos" and job.args == ("cdp-wire",):
        from lab.discovery.check import vyos_counts

        report = json.loads((folder / "captures/observation.json").read_bytes())
        return vyos_counts(report)
    elif job.profile == "vyos" and job.args in {("bridgeisolation",), ("bridgeproxy",)}:
        if job.args == ("bridgeproxy",):
            from lab.vyos.bridgeproxy import report as isolation
        else:
            from lab.vyos.bridgeisolation import report as isolation

        evidence = json.loads((folder / "captures/trial.json").read_bytes())
        passed, total = isolation.counts(evidence)
    elif job.profile == "vyos" and job.args in {("ntp-review",), ("ntp-recovery",)}:
        from lab.vyos.ntp_review import report

        plan = "settings" if job.args == ("ntp-review",) else "recovery"
        observed = report.export(
            plan, (folder / "captures/observed.tsv").read_text(encoding="ascii")
        )
        expected = json.loads(
            (ROOT / "fixtures/captures/vyos/ntp-review" / f"{plan}.json").read_bytes()
        )
        return report.counts(observed, expected)
    elif job.profile == "eos" and job.args == ("environment",):
        from lab.eos.environment import counts

        report = json.loads((folder / "captures/environment/observations.json").read_bytes())
        passed, total = counts(report)
    elif job.profile == "eos" and job.args == ("fdb-openconfig",):
        from lab.eos.fdb.context.probe import WORKER
        from lab.eos.fdb.context.verify_report import validate_report

        report = json.loads((folder / "captures/fdb-openconfig/observations.json").read_bytes())
        validate_report(report, WORKER, portable=True)
        passed = total = len(report["phases"])
    elif job.profile == "eos" and job.args == ("macsec-attachment",):
        from lab.eos.macsec.attachment import counts

        report = json.loads((folder / "captures/macsec-attachment/observations.json").read_bytes())
        passed, total = counts(report)
    elif job.profile == "eos" and job.args == ("macsec-portable",):
        from lab.eos.macsec.portable import counts

        report = json.loads((folder / "captures/macsec-portable/observations.json").read_bytes())
        passed, total = counts(report)
    elif job.profile == "eos" and job.args == ("macsec-status",):
        from lab.eos.macsec.status import counts

        report = json.loads((folder / "captures/macsec-status/observations.json").read_bytes())
        passed, total = counts(report)
    elif job.profile == "eos" and job.args == ("bgp-reflector",):
        from lab.eos.peer.reflect_session import counts

        report = json.loads((folder / "captures/bgp-reflector/observations.json").read_bytes())
        passed, total = counts(report)
    elif job.profile == "eos" and job.args == ("stp-precedence",):
        from lab.eos.stp_live.precedence import counts

        report = json.loads((folder / "captures/stp-precedence/observations.json").read_bytes())
        passed, total = counts(report)
    elif job.profile == "eos" and job.args == ("stp-recovery",):
        from lab.eos.stp_live.recovery import counts

        report = json.loads((folder / "captures/stp-recovery/observations.json").read_bytes())
        passed, total = counts(report)
    elif job.profile == "eos" and job.args == ("stp-live",):
        from lab.eos.stp_live.probe import counts

        report = json.loads((folder / "captures/stp_live/observations.json").read_bytes())
        passed, total = counts(report)
    elif job.profile == "eos" and job.args in {("stp-guard",), ("stp-filter",)}:
        from lab.eos.stp_guard import counts

        report = json.loads((folder / "captures" / job.args[0] / "observations.json").read_bytes())
        passed, total = counts(report, job.args[0])
    elif job.profile == "eos" and job.args == ("dns-order",):
        from lab.eos.dns_order import counts

        report = json.loads((folder / "captures/dns-order/observations.json").read_bytes())
        passed, total = counts(report)
    elif job.profile == "eos" and job.args == ("license-help",):
        from lab.eos.macsec.licensing import counts

        report = json.loads((folder / "captures/license-help/observations.json").read_bytes())
        passed, total = counts(report)
    elif job.profile == "eos" and job.args == ("ospf-paths",):
        from lab.eos.ospf.paths import counts

        report = json.loads((folder / "captures/ospf-paths/observations.json").read_bytes())
        passed, total = counts(report)
    elif job.profile == "eos" and job.args == ("timed-session",):
        from lab.eos.transactions.timed import counts

        report = json.loads((folder / "captures/timed-session/observations.json").read_bytes())
        passed, total = counts(report)
    elif job.profile == "eos" and job.args == ("vmtracer",):
        from lab.eos.vmtracer.run import counts

        report = json.loads((folder / "captures/vmtracer/observations.json").read_bytes())
        passed, total = counts(report)
    elif job.profile == "eos" and job.args == ("lldp",):
        from lab.eos.lldp.run import counts

        report = json.loads((folder / "captures/lldp/observations.json").read_bytes())
        passed, total = counts(report)
    elif job.profile == "eos" and job.args == ("learning",):
        from lab.eos.learning.probe import counts

        report = json.loads((folder / "captures/learning/observations.json").read_bytes())
        passed, total = counts(report)
    elif job.profile == "eos":
        return eos_counts(job.args, folder / "captures")
    else:
        # VM exit codes describe execution. Each phase has its own acceptance checks.
        return {}
    return {"passed": passed, "failed": total - passed}


def verify_removed(jobs):
    leftover = set(
        docker("ps", "--all", "--format", "{{.Names}}", "--filter", "name=^/" + PREFIX).splitlines()
    )
    if any(job.name in leftover for job in jobs):
        raise RuntimeError("A named guest remains. Check the private owner log before continuing")


def ready_jobs(pending, waiting):
    """Start what fits alongside the unfinished jobs, preserving the plan's priority."""
    memory, slots = capacity(pending)
    ready = []
    owners = {job.name for job in pending}
    for job in waiting:
        if slots > 0 and job.name not in owners and job.memory <= memory:
            ready.append(job)
            owners.add(job.name)
            memory -= job.memory
            slots -= 1
    return ready


def execute(group, commands, root, *, waiting=None, vyos_input=None):
    pending = {}
    started_at = {}
    overlaps = set()
    results = {}
    started = time.monotonic()

    def launch(job):
        command, env = commands[job]
        use_pipe = job.profile == "vyos" and vyos_input is not None
        with (root / job.profile / "runner.log").open("xb") as log:
            started_at[job] = time.monotonic()
            pending[job] = subprocess.Popen(
                command,
                env=env,
                cwd=ROOT,
                stdout=log,
                stderr=subprocess.STDOUT,
                stdin=subprocess.PIPE if use_pipe else subprocess.DEVNULL,
            )
            if use_pipe:
                with pending[job].stdin as stream:
                    stream.write(vyos_input)

    try:
        for job in group:
            launch(job)
        while pending:
            owners = tuple(sorted(job.profile for job in pending))
            if len(owners) > 1 and owners not in overlaps:
                running = active_names()
                sample = tuple(sorted(job.profile for job in pending if job.name in running))
                if len(sample) > 1:
                    overlaps.add(sample)
            finished = []
            for job, proc in list(pending.items()):
                if (rc := proc.poll()) is None:
                    continue
                results[job.profile] = {
                    "inputs": list(job.args),
                    "exit_code": rc,
                    "elapsed_seconds": round(time.monotonic() - started_at[job], 1),
                }
                del pending[job]
                finished.append(job)
            if finished and pending and waiting:
                verify_removed(finished)
                for job in ready_jobs(pending, waiting):
                    launch(job)
                    waiting.remove(job)
            if pending:
                time.sleep(1)
    finally:
        # The existing owners handle their own container IDs, including signal cleanup.
        for proc in pending.values():
            if proc.poll() is None:
                proc.terminate()
        for proc in pending.values():
            proc.wait()
    verify_removed(started_at)
    for job in started_at:
        result = results[job.profile]
        # A completed traffic trial exits nonzero if a measurement disagrees.
        # Keep the failure visible alongside the verified per-stage counts.
        has_trial = (
            job.profile == "vyos"
            and job.args in {("bridgeisolation",), ("bridgeproxy",)}
            and (root / job.profile / "captures/trial.json").is_file()
        ) or (
            job.profile == "sonic-ospf-paths"
            and result["exit_code"] == 1
            and (root / job.profile / "runner.log").is_file()
        )
        complete_eos = (
            job.profile == "eos"
            and len(job.args) > 1
            and (root / job.profile / "captures/restores.json").is_file()
        )
        macsec_result = (
            job.profile == "sonic-macsec"
            and (root / job.profile / "macsec-metadata-result.json").is_file()
        )
        if result["exit_code"] == 0 or has_trial or complete_eos or macsec_result:
            try:
                result.update(case_counts(job, root / job.profile))
            except (KeyError, OSError, TypeError, ValueError):
                result["invalid_report"] = True
    return {
        "results": results,
        "simultaneously_running": list(
            max(overlaps, key=lambda item: (len(item), item), default=())
        ),
        "observed_overlaps": [list(row) for row in sorted(overlaps)],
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
    waiting = [job for group in groups for job in group]
    vyos_input = None
    if any(job.profile == "vyos" for job in waiting):
        # Ask before any guests boot. Only the VyOS launcher gets the private input.
        try:
            value = getpass.getpass("VyOS live ISO console password (hidden input): ")
        except EOFError:
            raise ValueError("VyOS requires a live ISO console password") from None
        if not value or any(c in value for c in "\r\n\0") or len(value.encode()) > 512:
            raise ValueError("Invalid VyOS console input")
        vyos_input = value.encode() + b"\n"
        del value
    while waiting:
        if reports:
            group = waves(waiting, *capacity())[0]
        else:
            group = groups[0]
        for job in group:
            waiting.remove(job)
        result = execute(group, commands, root, waiting=waiting, vyos_input=vyos_input)
        if "vyos" in result["results"]:
            vyos_input = None
        reports.append(result)
        (root / "summary.json").write_text(json.dumps(reports, indent=2) + "\n")
        print(json.dumps(result), flush=True)
    return int(
        any(
            r["exit_code"] or r.get("invalid_report") or r.get("failed") or r.get("changed_cases")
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
