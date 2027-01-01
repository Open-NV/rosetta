"""Bounded, sanitized Private VLAN forwarding trial on an owned fresh cEOS guest."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign.run import CampaignCli, CampaignError, verify_owned_container

WORKER = Path(__file__).with_name("frames.py")
PLAN = [
    ("vlan 320", "vlan"),
    ("name LAB_PVLAN_320", "vlan"),
    ("private-vlan isolated primary vlan 310", "vlan"),
    ("vlan 330", "vlan"),
    ("name LAB_PVLAN_330", "vlan"),
    ("private-vlan community primary vlan 310", "vlan"),
    ("interface Ethernet2", "interface"),
    ("switchport access vlan 320", "interface"),
    ("interface Ethernet3", "interface"),
    ("switchport access vlan 320", "interface"),
]
EXPECTED_BY_CONTEXT = {
    "vlan 310": {"name LAB_PVLAN_310"},
    "vlan 320": {"name LAB_PVLAN_320", "private-vlan isolated primary vlan 310"},
    "vlan 330": {"name LAB_PVLAN_330", "private-vlan community primary vlan 310"},
    "interface Ethernet2": {"switchport access vlan 320"},
    "interface Ethernet3": {"switchport access vlan 320"},
    "interface Ethernet4": {"switchport access vlan 310"},
}


def selected_config(text: str) -> dict[str, list[str]]:
    """Retain fixed commands inside each exact VLAN or interface stanza."""
    found = {context: [] for context in EXPECTED_BY_CONTEXT}
    context = None
    for row in text.splitlines():
        stripped = row.strip()
        if stripped in EXPECTED_BY_CONTEXT:
            context = stripped
        elif row and not row[0].isspace():
            context = None
        elif context in EXPECTED_BY_CONTEXT and stripped in EXPECTED_BY_CONTEXT[context]:
            found[context].append(stripped)
    return found


def frame_counts(cid: str) -> dict[str, int]:
    verify_owned_container(cid)
    proc = subprocess.run(
        ["docker", "exec", "-i", cid, "python3", "-"],
        input=WORKER.read_bytes(),
        capture_output=True,
        timeout=20,
        check=False,
    )
    if proc.returncode:
        raise CampaignError("Private guest frame probe failed")
    values = json.loads(proc.stdout)
    keys = {"isolated_a_to_b", "isolated_b_to_a", "isolated_a_to_primary", "primary_to_isolated_a"}
    if set(values) != keys or any(type(v) is not int or not 0 <= v <= 8 for v in values.values()):
        raise CampaignError("Invalid private guest frame counts")
    return values


def passed(report: dict) -> bool:
    """Require isolation and a working upstream path in a complete, restored trial."""
    return report.get("complete") is True and report.get("forwarding") == {
        "isolated_a_to_b": 0,
        "isolated_b_to_a": 0,
        "isolated_a_to_primary": 8,
        "primary_to_isolated_a": 8,
    }


def run(cid: str, output: Path) -> None:
    if output.exists():
        raise ValueError("Output must be a new file")
    verify_owned_container(cid)
    cli = CampaignCli(cid, time.monotonic() + 360)
    report = {
        "plan_sha256": hashlib.sha256(json.dumps(PLAN).encode()).hexdigest(),
        "worker_sha256": hashlib.sha256(WORKER.read_bytes()).hexdigest(),
        "complete": False,
        "configured": [],
        "positive_control_before": {},
        "forwarding": {},
        "positive_control_after_restore": {},
        "restoration": {},
    }
    try:
        cli.command("terminal length 0", "exec", retries=0)
        baseline = cli.command("show running-config", "exec", retries=0)
        if any(
            x in baseline for x in ("LAB_PVLAN_", "private-vlan", "switchport vlan translation")
        ):
            raise CampaignError("Fresh guest contains a Private VLAN collision")
        cli.command("configure", "global", retries=0)
        cli.command("vlan 310", "vlan", retries=0)
        cli.command("name LAB_PVLAN_310", "vlan", retries=0)
        cli.command("exit", "global", retries=0)
        for port in ("Ethernet2", "Ethernet3", "Ethernet4"):
            cli.command(f"interface {port}", "interface", retries=0)
            cli.command("switchport access vlan 310", "interface", retries=0)
            cli.command("exit", "global", retries=0)
        cli.command("end", "exec", retries=0)
        time.sleep(70)
        report["positive_control_before"] = frame_counts(cid)
        report["positive_control_before_passed"] = all(
            value == 8 for value in report["positive_control_before"].values()
        )
        cli.command("configure", "global", retries=0)
        current = "global"
        for command, mode in PLAN:
            # Re-enter global before each VLAN/interface selector; subcommands stay in context.
            if command.startswith(("vlan ", "interface ")):
                if current != "global":
                    cli.command("exit", "global", retries=0)
                cli.command(command, mode, retries=0)
                current = mode
            else:
                cli.command(command, current, retries=0)
            report["configured"].append(command)
        cli.command("end", "exec", retries=0)
        time.sleep(70)
        running = cli.command("show running-config", "exec", retries=0)
        observed = selected_config(running)
        report["readback_by_context"] = observed
        report["readback_missing_by_context"] = {
            context: sorted(commands - set(observed.get(context, [])))
            for context, commands in EXPECTED_BY_CONTEXT.items()
            if commands - set(observed.get(context, []))
        }
        report["forwarding"] = frame_counts(cid)
        report["forwarding_complete"] = set(report["forwarding"]) == {
            "isolated_a_to_b",
            "isolated_b_to_a",
            "isolated_a_to_primary",
            "primary_to_isolated_a",
        }
        report["measurement_valid"] = (
            report.get("positive_control_before_passed") is True
            and report["forwarding_complete"] is True
            and report["readback_missing_by_context"] == {}
        )
    finally:
        try:
            cli.command("configure", "global", retries=0)
            for port in ("Ethernet2", "Ethernet3", "Ethernet4"):
                cli.command(f"interface {port}", "interface", retries=0)
                cli.command("no switchport access vlan", "interface", retries=0)
                cli.command("exit", "global", retries=0)
            for vlan in (320, 330, 310):
                cli.command(f"no vlan {vlan}", "global", retries=0)
            cli.command("end", "exec", retries=0)
            restored = cli.command("show running-config", "exec", retries=0)
            report["restoration"] = {
                "pvlan_lines_absent": not any(
                    x in restored
                    for x in ("LAB_PVLAN_", "private-vlan", "switchport vlan translation")
                )
            }
            report["restoration"]["baseline_empty"] = not any(
                x in restored for x in ("vlan 310", "vlan 320", "vlan 330")
            )
            time.sleep(70)
            report["positive_control_after_restore"] = frame_counts(cid)
            report["positive_control_after_restore_passed"] = all(
                value == 8 for value in report["positive_control_after_restore"].values()
            )
            report["complete"] = (
                report.get("measurement_valid") is True
                and report["restoration"].get("pvlan_lines_absent") is True
                and report["restoration"].get("baseline_empty") is True
                and report.get("positive_control_before_passed") is True
                and report.get("positive_control_after_restore_passed") is True
            )
        except Exception as exc:  # Keep raw CLI diagnostics private in the runner log.
            report["restoration"] = {"error_type": type(exc).__name__}
        cli.close()
        with output.open("x", encoding="ascii") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")

    if not passed(report):
        raise CampaignError("Incomplete trial or unexpected private VLAN traffic")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(2)
    run(sys.argv[1], Path(sys.argv[2]))
