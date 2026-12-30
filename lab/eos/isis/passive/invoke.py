"""Run interface- and process-level IS-IS passive checks on one private cEOS guest."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from lab.eos.campaign import run as campaign
from lab.eos.isis import invoke as adjacency
from lab.eos.peer import invoke as peer
from lab.eos.peer import prepare

CASE_SET = "eos-isis-peer-v1"
IFACE = "Ethernet1"
HOLD_SECONDS = 9
PASSIVE_WAIT_SECONDS = 20
ACTIVE_STABILITY_SECONDS = 11
BASE_INTERFACE = {
    "interface Ethernet1",
    "no switchport",
    "ip address 192.0.2.101/30",
    "isis enable EOS-ISIS-LAB",
    "isis network point-to-point",
    "isis metric 45",
}
STAGES = (
    "campaign",
    "baseline-readback",
    "peer-prepare",
    "peer-start",
    "baseline-positive",
    "interface-passive-config",
    "interface-passive-expiry",
    "interface-recovery-config",
    "interface-recovery-peer",
    "interface-recovery-stable",
    "process-passive-config",
    "process-passive-expiry",
    "process-recovery-config",
    "process-recovery-peer",
    "process-recovery-stable",
    "peer-stop",
)
EVENTS = {"armed", "ready", "down", "up", "stopped", "measuring", "suppressed"}
ERRORS = {
    "namespace",
    "carrier",
    "interfaces",
    "address",
    "endpoint",
    "header",
    "length",
    "field",
    "handshake",
    "neighbor",
    "ethernet",
    "sequence",
    "initial",
    "change",
    "send",
    "deadline",
    "zero-hold",
    "unexpected-hello",
}
DIAGNOSTICS = {
    "readback-duplicate",
    "readback-missing",
    "readback-mismatch",
    "readback-still-passive",
    "readback-extra-isis",
    "readback-missing-base",
    "neighbor-readback",
    "neighbor-stability",
    "neighbor-no-samples",
    "neighbor-reappeared",
    "neighbor-expiry",
    "peer-event-timeout",
    "peer-event-order",
    "peer-control",
    "baseline-neighbor",
    "peer-event-down",
    "peer-event-up",
    "peer-event-measuring",
    "peer-event-suppressed",
    "neighbor-identity",
    "neighbor-adjacency",
    "neighbor-state",
    "neighbor-missing-field",
    "interface-passive-readback",
    "interface-recovery-readback",
    "process-passive-readback",
    "process-recovery-readback",
} | {"peer-" + code for code in ERRORS}


class TrialError(RuntimeError):
    def __init__(self, code: str):
        self.code = (
            code if code in STAGES or code in ERRORS or code in DIAGNOSTICS else "trial-check"
        )
        super().__init__(self.code)


def interface_block(output: str) -> list[str]:
    rows: list[str] = []
    inside = False
    for line in output.splitlines():
        if line.strip() == "interface " + IFACE:
            if inside or rows:
                raise TrialError("readback-duplicate")
            rows = ["interface " + IFACE]
            inside = True
            continue
        if not inside:
            continue
        if not line.strip() or line.strip() == "!":
            inside = False
            continue
        if line[:1].isspace():
            rows.append(line.strip())
            continue
        inside = False
    if not rows:
        raise TrialError("readback-missing")
    return rows


def exact_interface(output: str, passive: bool, *, recovery: bool = False) -> list[str]:
    rows = interface_block(output)
    wanted = BASE_INTERFACE | ({"isis passive"} if passive else set())
    if recovery and not passive and "no isis passive" in rows:
        wanted = wanted | {"no isis passive"}
    if set(rows) != wanted or len(rows) != len(wanted):
        if not passive and "isis passive" in rows:
            raise TrialError("readback-still-passive")
        if not BASE_INTERFACE <= set(rows):
            raise TrialError("readback-missing-base")
        if any(extra.startswith(("isis ", "no isis ")) for extra in set(rows) - wanted):
            raise TrialError("readback-extra-isis")
        raise TrialError("readback-mismatch")
    return rows


def cli(cid: str, commands: tuple[tuple[str, str], ...], step: str) -> None:
    session = None
    try:
        session = campaign.CampaignCli(cid, time.monotonic() + 90)
        for command, mode in commands:
            session.command(command, mode, retries=0)
    except Exception as exc:
        raise TrialError(step) from exc
    finally:
        if session is not None:
            session.close()


def recovery_projection(output: str) -> dict:
    """Retain only fixture values and the number of unexpected lines."""
    rows = interface_block(output)
    allow = BASE_INTERFACE | {"isis passive", "no isis passive"}
    selected = [line for line in rows if line in allow]
    return {
        "selected": selected,
        "unrecognized_count": len(rows) - len(selected),
        "missing": sorted(BASE_INTERFACE - set(rows)),
    }


def read_interface(cid: str, passive: bool, step: str, *, evidence=None) -> list[str]:
    session = None
    try:
        session = campaign.CampaignCli(cid, time.monotonic() + 45)
        session.command("terminal length 0", "exec", retries=0)
        output = session.command("show running-config", "exec", retries=0)
        if evidence is not None:
            evidence.append(recovery_projection(output))
        return exact_interface(
            output,
            passive,
            recovery=step in {"interface-recovery-readback", "process-recovery-readback"},
        )
    except TrialError:
        raise
    except Exception as exc:
        raise TrialError(step) from exc
    finally:
        if session is not None:
            session.close()


def neighbor(cid: str) -> bool:
    try:
        return adjacency.query(cid)
    except peer.CheckError as exc:
        mapped = {
            "unexpected IS-IS identity": "neighbor-identity",
            "unexpected IS-IS adjacency": "neighbor-adjacency",
            "unexpected neighbor link or state": "neighbor-state",
        }
        if str(exc).startswith("missing IS-IS field "):
            raise TrialError("neighbor-missing-field") from exc
        raise TrialError(mapped.get(str(exc), "neighbor-readback")) from exc


def wait_stable(cid: str, wanted: bool, seconds: int) -> list[bool]:
    start = time.monotonic()
    samples = []
    while time.monotonic() - start < seconds:
        state = neighbor(cid)
        samples.append(state)
        if state != wanted:
            raise TrialError("neighbor-stability")
        time.sleep(min(1, max(0, seconds - (time.monotonic() - start))))
    if len(samples) < 3:
        raise TrialError("neighbor-no-samples")
    return samples


def wait_expiry(cid: str) -> list[bool]:
    start = time.monotonic()
    samples: list[bool] = []
    absent_seen = False
    while time.monotonic() - start < PASSIVE_WAIT_SECONDS:
        state = neighbor(cid)
        samples.append(state)
        if absent_seen and state:
            raise TrialError("neighbor-reappeared")
        absent_seen |= not state
        time.sleep(min(1, max(0, PASSIVE_WAIT_SECONDS - (time.monotonic() - start))))
    if len(samples) < 3 or any(samples[-3:]) or not absent_seen:
        raise TrialError("neighbor-expiry")
    return samples


def read_event(reader: peer.EventReader, wanted: str, timeout: int) -> None:
    try:
        line = reader.line(timeout)
    except peer.CheckError as exc:
        raise TrialError("peer-event-timeout") from exc
    if line.startswith("ERROR ") and line[6:] in ERRORS:
        raise TrialError("peer-" + line[6:])
    if line != "EVENT " + wanted or wanted not in EVENTS:
        if line.startswith("EVENT ") and line[6:] in EVENTS:
            raise TrialError("peer-event-" + line[6:])
        raise TrialError("peer-event-order")


def configure_interface(cid: str, passive: bool, step: str) -> None:
    command = "isis passive" if passive else "no isis passive"
    cli(
        cid,
        (
            ("configure", "global"),
            ("interface " + IFACE, "interface"),
            (command, "interface"),
            ("end", "exec"),
        ),
        step,
    )


def configure_process(cid: str, passive: bool, step: str) -> None:
    command = ("" if passive else "no ") + "passive ethernet 1"
    cli(
        cid,
        (
            ("configure", "global"),
            ("router isis EOS-ISIS-LAB", "isis"),
            (command, "isis"),
            ("end", "exec"),
        ),
        step,
    )


def control(proc: subprocess.Popen[bytes], command: str) -> None:
    if proc.stdin is None:
        raise TrialError("peer-control")
    try:
        proc.stdin.write((command + "\n").encode("ascii"))
        proc.stdin.flush()
    except (OSError, BrokenPipeError) as exc:
        raise TrialError("peer-control") from exc


def evidence_case(
    case_id: str, passive: bool, neighbor_samples: list[bool], rows: list[str]
) -> dict:
    return {
        "id": case_id,
        "status": "passed",
        "passive": passive,
        "verified_peer_sends_and_suppression": passive,
        "interface_readback": rows,
        "neighbor_samples": neighbor_samples,
        "neighbor_wait_seconds": PASSIVE_WAIT_SECONDS if passive else ACTIVE_STABILITY_SECONDS,
    }


def stop_worker(proc: subprocess.Popen[bytes], reader: peer.EventReader) -> None:
    if proc.poll() is not None:
        raise TrialError("peer-stop")
    control(proc, "EXIT")
    read_event(reader, "stopped", 5)
    try:
        if proc.wait(timeout=5) != 0:
            raise TrialError("peer-stop")
    except subprocess.TimeoutExpired as exc:
        raise TrialError("peer-stop") from exc


def save(path: Path, report: dict) -> None:
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    path.parent.chmod(0o700)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as output:
        json.dump(report, output, indent=2)
        output.write("\n")


def run(cid: str, output_dir: Path, *, interface_reset: bool = False) -> int:
    report = {
        "case_set_id": "eos-isis-passive-peer-v1",
        "source_case_set_id": CASE_SET,
        "network_mode": "none",
        "peer_namespace": "rosetta-peer",
        "interface": IFACE,
        "process_reset_mode": "interface" if interface_reset else "process",
        "peer_hold_seconds": HOLD_SECONDS,
        "passive_wait_seconds": PASSIVE_WAIT_SECONDS,
        "cases": [],
        "matched": False,
        "raw_cli_retained": False,
        "data_forwarding_asserted": False,
    }
    current_case = "campaign"
    worker: subprocess.Popen[bytes] | None = None
    reader = None
    try:
        code, config = campaign.run_campaign(cid, CASE_SET)
        if code or config is None:
            raise TrialError("campaign")
        current_case = "baseline-readback"
        campaign_result = json.loads(config.read_bytes())
        if (
            campaign_result["case_set_id"] != CASE_SET
            or campaign_result["overall_status"] != "passed"
        ):
            raise TrialError("baseline-readback")
        (link,) = [item for item in campaign_result["cases"] if item["id"] == "isis-peer-link"]
        exact_interface("\n".join(link["readback"]), False)
        report["config_sha256"] = hashlib.sha256(config.read_bytes()).hexdigest()
        current_case = "peer-prepare"
        prepare.prepare(cid)
        peer.verify_container(cid)
        time.sleep(3)
        if neighbor(cid):
            raise TrialError("baseline-neighbor")
        worker_text = Path(__file__).with_name("worker.py").read_text(encoding="utf-8")
        report["worker_sha256"] = hashlib.sha256(worker_text.encode("utf-8")).hexdigest()
        current_case = "peer-start"
        worker = subprocess.Popen(
            peer.peer_command(cid, worker_text),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=0,
        )
        reader = peer.EventReader(worker)
        read_event(reader, "ready", 10)
        read_event(reader, "down", 22)
        read_event(reader, "up", 22)
        time.sleep(2)
        current_case = "baseline-positive"
        if not neighbor(cid):
            raise TrialError("baseline-neighbor")
        baseline_rows = read_interface(cid, False, "baseline-readback")
        baseline_samples = wait_stable(cid, True, ACTIVE_STABILITY_SECONDS)
        report["cases"].append(
            evidence_case("baseline-positive", False, baseline_samples, baseline_rows)
        )

        current_case = "interface-passive-config"
        control(worker, "ARM")
        read_event(reader, "armed", 5)
        configure_interface(cid, True, current_case)
        interface_passive_rows = read_interface(cid, True, "interface-passive-readback")
        current_case = "interface-passive-expiry"
        control(worker, "MEASURE")
        read_event(reader, "measuring", 5)
        interface_passive_samples = wait_expiry(cid)
        control(worker, "RESET")
        read_event(reader, "suppressed", 5)
        report["cases"].append(
            evidence_case(
                "interface-passive", True, interface_passive_samples, interface_passive_rows
            )
        )

        current_case = "interface-recovery-config"
        configure_interface(cid, False, current_case)
        interface_recovery_rows = read_interface(cid, False, "interface-recovery-readback")
        current_case = "interface-recovery-peer"
        read_event(reader, "down", 22)
        read_event(reader, "up", 22)
        time.sleep(2)
        current_case = "interface-recovery-stable"
        interface_recovery_samples = wait_stable(cid, True, ACTIVE_STABILITY_SECONDS)
        report["cases"].append(
            evidence_case(
                "interface-recovery", False, interface_recovery_samples, interface_recovery_rows
            )
        )

        current_case = "process-passive-config"
        control(worker, "ARM")
        read_event(reader, "armed", 5)
        configure_process(cid, True, current_case)
        process_passive_rows = read_interface(cid, True, "process-passive-readback")
        current_case = "process-passive-expiry"
        control(worker, "MEASURE")
        read_event(reader, "measuring", 5)
        process_passive_samples = wait_expiry(cid)
        control(worker, "RESET")
        read_event(reader, "suppressed", 5)
        report["cases"].append(
            evidence_case("process-passive", True, process_passive_samples, process_passive_rows)
        )

        current_case = "process-recovery-config"
        if interface_reset:
            configure_interface(cid, False, current_case)
        else:
            configure_process(cid, False, current_case)
        projections = report["process_reset_observations"] = []
        try:
            process_recovery_rows = read_interface(
                cid, False, "process-recovery-readback", evidence=projections
            )
        except TrialError:
            # Retain a second bounded observation. A later match cannot
            # turn a mismatched first read into a successful trial.
            time.sleep(4)
            read_interface(cid, False, "process-recovery-readback", evidence=projections)
            raise
        current_case = "process-recovery-peer"
        read_event(reader, "down", 22)
        read_event(reader, "up", 22)
        time.sleep(2)
        current_case = "process-recovery-stable"
        process_recovery_samples = wait_stable(cid, True, ACTIVE_STABILITY_SECONDS)
        report["cases"].append(
            evidence_case(
                "process-recovery", False, process_recovery_samples, process_recovery_rows
            )
        )
        current_case = "peer-stop"
        stop_worker(worker, reader)
        report["matched"] = True
        report["status"] = "passed"
        report["captured_utc"] = dt.datetime.now(dt.timezone.utc).isoformat()
        save(
            output_dir
            / ("passive-" + dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ") + ".json"),
            report,
        )
        return 0
    except Exception as exc:
        if isinstance(exc, TrialError):
            report["reason"] = exc.code
        # Exception text can contain CLI output, so only preserve this fixed stage code.
        report["cases"].append({"id": current_case, "status": "failed", "step_code": current_case})
        report["status"] = "failed"
        report["failure_code"] = current_case
        report["captured_utc"] = dt.datetime.now(dt.timezone.utc).isoformat()
        try:
            save(
                output_dir
                / (
                    "passive-failed-"
                    + dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
                    + ".json"
                ),
                report,
            )
        except (OSError, ValueError):
            pass
        return 1
    finally:
        if worker is not None and worker.poll() is None:
            try:
                if worker.stdin is not None:
                    worker.stdin.write(b"EXIT\n")
                    worker.stdin.flush()
                worker.wait(timeout=2)
            except (OSError, subprocess.SubprocessError):
                worker.kill()
                worker.wait(timeout=2)


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[3] not in {"isis-passive", "isis-passive-interface-reset"}:
        raise SystemExit(2)
    os.umask(0o077)
    raise SystemExit(
        run(
            sys.argv[1],
            Path(sys.argv[2]),
            interface_reset=sys.argv[3] == "isis-passive-interface-reset",
        )
    )
