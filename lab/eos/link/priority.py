#!/usr/bin/env python3
"""Read back PFC priority and mode independently on a disposable cEOS port."""

import json
import re
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign.run import CampaignCli, CampaignError, StepError, verify_owned_container

PORT = "interface Ethernet1"
MARKER = "description ROSETTA-PFC-TEST"
PRIORITY = "priority-flow-control priority 5 no-drop"
MODE = "priority-flow-control on"
STAGES = {
    "initial": None,
    "priority_only": PRIORITY,
    "enabled": MODE,
    "disable": "no " + MODE,
    "reset": "no priority-flow-control",
    "mode_first": MODE,
    "documented_order": PRIORITY,
    "restore": "no priority-flow-control",
}


def selected(text):
    """Only retain PFC settings for the selected test port."""
    rows = []
    marker_count = 0
    in_port = False
    for raw in text.splitlines():
        line = raw.strip()
        if not raw or not line:
            continue
        if not raw[0].isspace():
            in_port = line == PORT
        elif in_port and line == MARKER:
            marker_count += 1
        elif in_port and "priority-flow-control" in line:
            if line not in {MODE, PRIORITY} or line in rows:
                raise CampaignError("Unexpected PFC line")
            rows.append(line)
    if marker_count != 1:
        raise CampaignError("Missing or ambiguous Ethernet1 description")
    return PORT + "\n" + "".join("   " + line + "\n" for line in rows) if rows else ""


def notice(reply):
    """Keep only the classification of a device notice."""
    if reply.strip().lower() == (
        "% the hardware does not support priority flow control, "
        "or forwarding agent is still initializing."
    ):
        return "hardware_or_initialization"
    return "other"


def collect(cli, report):
    cli.command("terminal length 0", "exec")
    cli.command("configure terminal", "global")
    cli.command(PORT, "interface")
    cli.command(MARKER, "interface")
    cli.command("end", "exec")
    for stage, command in STAGES.items():
        row = {"command": command}
        if command:
            cli.command("configure terminal", "global")
            cli.command(PORT, "interface")
            try:
                reply = cli.command(command, "interface").strip()
                if reply:
                    row["notice"] = notice(reply)
            except StepError as error:
                if error.category != "cli_rejected":
                    raise
                row["rejected"] = error.reason or "cli_rejected"
            cli.command("end", "exec")
            time.sleep(4 if stage in {"enabled", "documented_order"} else 1)
        row["selected"] = selected(cli.command("show running-config", "exec"))
        row["description_seen"] = True
        report["observations"][stage] = row
    report["complete"] = True


def run(cid, out):
    if not re.fullmatch(r"[0-9a-f]{64}", cid) or out.exists():
        raise ValueError("Expected a new isolated lab and capture path")
    verify_owned_container(cid)
    report = {"complete": False, "network_mode": "none", "observations": {}}
    cli = CampaignCli(cid, time.monotonic() + 180)
    try:
        collect(cli, report)
    finally:
        cli.close()
        with out.open("x") as file:
            json.dump(report, file, indent=2)
            file.write("\n")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(2)
    run(sys.argv[1], Path(sys.argv[2]))
