#!/usr/bin/env python3
"""Bounded cEOS VM Tracer CDP discovery trial on the isolated peer link."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign.run import CampaignCli, CampaignError, StepError, verify_owned_container

WORKER = Path(__file__).with_name("frames.py")
CODEC = Path(__file__).resolve().parents[2] / "discovery/cdp.py"
# Ship the same offline decoder to the guest. No packet bytes leave the private link.
OBSERVER = CODEC.read_bytes() + b"\n" + WORKER.read_bytes()
INTERFACE = "interface Ethernet1"
VMTRACER = "vmtracer vmware-esx"
NO_VMTRACER = "no vmtracer vmware-esx"
GLOBAL = {"lldp timer 5"}
SELECTED = GLOBAL | {"lldp run", "no lldp run", INTERFACE, VMTRACER, NO_VMTRACER}
SUMMARY_ACCEPTED = "VM Tracer CLI activation and removal were read back. Fixed peer-link windows record observed LLDP and CDP frame counts."
SUMMARY_REJECTED = "EOS rejected the documented VM Tracer interface command. Before and after-rejection windows are limited control observations."


def project_config(text: str) -> list[str]:
    found = []
    in_interface = False
    for row in text.splitlines():
        stripped = row.strip()
        if stripped == INTERFACE:
            found.append(stripped)
            in_interface = True
        elif row and not row[0].isspace():
            in_interface = False
            if stripped in GLOBAL or stripped in {"lldp run", "no lldp run"}:
                found.append(stripped)
        elif in_interface and stripped in {VMTRACER, NO_VMTRACER}:
            found.append(stripped)
    return found


def validate_window(value) -> dict[str, int]:
    if (
        not isinstance(value, dict)
        or set(value) != {"lldp", "cdp"}
        or any(type(value[key]) is not int or not 0 <= value[key] <= 100 for key in value)
    ):
        raise CampaignError("invalid discovery frame observation")
    return {"lldp": value["lldp"], "cdp": value["cdp"]}


def state_matches(lines: list[str], *, enabled: bool) -> bool:
    values = set(lines)
    return (
        "no lldp run" not in values
        and GLOBAL <= values
        and INTERFACE in values
        and (VMTRACER in values) == enabled
        and NO_VMTRACER not in values
    )


def read_config(cli: CampaignCli, *, enabled: bool) -> list[str]:
    cli.command("end", "exec")
    lines = project_config(cli.command("show running-config", "exec"))
    if not state_matches(lines, enabled=enabled):
        raise CampaignError("selected VM Tracer readback mismatch")
    return lines


def observe(cid: str, *, enabled=False) -> dict[str, int]:
    verify_owned_container(cid)
    result = subprocess.run(
        ["docker", "exec", "-i", cid, "python3", "-", "enabled" if enabled else "control"],
        input=OBSERVER,
        capture_output=True,
        timeout=82 if enabled else 24,
        check=False,
    )
    if result.returncode:
        raise CampaignError("private peer frame observer failed")
    try:
        return validate_window(json.loads(result.stdout))
    except (ValueError, json.JSONDecodeError) as exc:
        raise CampaignError("invalid private peer frame observer output") from exc


def validate_report(report: dict) -> bool:
    if (
        not isinstance(report, dict)
        or set(report)
        != {"complete", "failure", "activation", "states", "windows", "summary", "worker_sha256"}
        or report.get("complete") is not True
        or report.get("failure") is not None
        or report.get("worker_sha256") != hashlib.sha256(OBSERVER).hexdigest()
    ):
        raise CampaignError("incomplete VM Tracer observations")
    status = report.get("activation")
    if status == "accepted":
        if report.get("summary") != SUMMARY_ACCEPTED:
            raise CampaignError("invalid VM Tracer summary")
        expected = {"before", "enabled", "removed"}
    elif status == "rejected":
        if report.get("summary") != SUMMARY_REJECTED:
            raise CampaignError("invalid VM Tracer summary")
        expected = {"before", "after_rejection"}
    else:
        raise CampaignError("invalid VM Tracer activation outcome")
    if any(
        not isinstance(report[key], dict) or set(report[key]) != expected
        for key in ("states", "windows")
    ):
        raise CampaignError("incomplete VM Tracer state windows")
    for key, lines in report["states"].items():
        if (
            not isinstance(lines, list)
            or not all(isinstance(line, str) for line in lines)
            or len(lines) != len(set(lines))
            or not set(lines) <= SELECTED
        ):
            raise CampaignError("unexpected VM Tracer readback")
        if not state_matches(lines, enabled=(key == "enabled")):
            raise CampaignError("VM Tracer state did not match selected readback")
    for window in report["windows"].values():
        if validate_window(window)["lldp"] == 0:
            raise CampaignError("Missing live LLDP control")
    return status == "accepted"


def counts(report: dict) -> tuple[int, int]:
    """Return complete state-window checks and preserve rejected trials as limited."""
    accepted = validate_report(report)
    return (3, 3) if accepted else (0, 1)


def configure_interface(cli: CampaignCli) -> None:
    cli.command("configure", "global")
    cli.command(INTERFACE, "interface")


def run(cid: str, output_dir: Path) -> None:
    output = output_dir / "observations.json"
    if output.exists():
        raise ValueError("output must be a new file")
    verify_owned_container(cid)
    report = {
        "complete": False,
        "worker_sha256": hashlib.sha256(OBSERVER).hexdigest(),
        "activation": None,
        "summary": None,
        "states": {},
        "windows": {},
        "failure": None,
    }
    cli = CampaignCli(cid, time.monotonic() + 230)
    try:
        cli.command("terminal length 0", "exec")
        cli.command("configure", "global")
        cli.command("lldp run", "global")
        cli.command("lldp timer 5", "global")
        cli.command("interface Ethernet1", "interface")
        cli.command("no shutdown", "interface")
        report["states"]["before"] = read_config(cli, enabled=False)
        time.sleep(1)
        report["windows"]["before"] = observe(cid)

        configure_interface(cli)
        try:
            cli.command(VMTRACER, "interface")
        except StepError as exc:
            if exc.category != "cli_rejected":
                raise
            report["activation"] = "rejected"
            report["summary"] = SUMMARY_REJECTED
            report["states"]["after_rejection"] = read_config(cli, enabled=False)
            time.sleep(1)
            report["windows"]["after_rejection"] = observe(cid)
        else:
            report["activation"] = "accepted"
            report["states"]["enabled"] = read_config(cli, enabled=True)
            time.sleep(1)
            report["windows"]["enabled"] = observe(cid, enabled=True)
            configure_interface(cli)
            cli.command(NO_VMTRACER, "interface")
            report["states"]["removed"] = read_config(cli, enabled=False)
            time.sleep(1)
            report["windows"]["removed"] = observe(cid)
            report["summary"] = SUMMARY_ACCEPTED
        report["complete"] = True
        validate_report(report)
    except Exception as exc:
        report["failure"] = "trial_error"
        print(type(exc).__name__, file=sys.stderr)
    finally:
        cli.close()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    if report["failure"] or not report["complete"]:
        raise CampaignError(report["failure"] or "VM Tracer trial failed")


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print("usage: run.py CONTAINER_ID OUTPUT_DIR", file=sys.stderr)
        return 2
    try:
        run(argv[1], Path(argv[2]))
    except (CampaignError, OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
