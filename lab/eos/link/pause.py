#!/usr/bin/env python3
"""Test per-direction pause settings and a private link on a disposable cEOS guest."""

import json
import re
import subprocess
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign.run import CampaignCli, CampaignError, verify_owned_container
from opennv_rosetta import parse, translate
from opennv_rosetta.cisco_pause import read_snapshot
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

PORT = "interface Ethernet1"
SHOW = "show flowcontrol interface ethernet 1"
SETTINGS = {
    "both_on": ("on", "on"),
    "send_only": ("on", "off"),
    "both_off": ("off", "off"),
    "receive_only": ("off", "on"),
    "restore": ("on", "on"),
}
CONFIG_LINES = {
    f"flowcontrol {direction} {state}"
    for direction in ("send", "receive")
    for state in ("on", "off")
}


def candidate(profile, send, receive):
    """Check translated commands against a fixed list before executing any command."""
    approved = ("flowcontrol receive " + receive, "flowcontrol send " + send)
    if send != receive:
        # The OpenConfig boolean cannot express unequal directions.
        return approved
    port = "TenGigabitEthernet1/2"
    native = f"interface {port}\n flowcontrol send {send}\n flowcontrol receive {receive}\n"
    oc = to_openconfig(parse(profile, native), platform=profile)
    model = from_openconfig(oc, platform="eos", interface_map={port: "Ethernet1"})
    commands = tuple(
        line.strip()
        for line in translate("eos", model).splitlines()
        if line.strip() not in ("", "!")
    )
    if commands != (PORT, *approved):
        raise CampaignError("Unexpected translated Ethernet settings")
    return commands[1:]


def selected_config(output):
    lines = []
    in_port = False
    for raw in output.splitlines():
        line = raw.strip()
        if raw == line:
            in_port = line == PORT
            if in_port:
                lines.append(PORT)
        elif in_port and line in CONFIG_LINES:
            lines.append("   " + line)
        elif in_port and "flowcontrol" in line.lower():
            raise CampaignError("Unrecognized Ethernet1 flowcontrol configuration")
    return "\n".join(lines) + "\n"


def snapshot(cli):
    text = cli.command(SHOW, "exec")
    row = read_snapshot("eos", "Ethernet1", text)
    # The parser accepts multi-port commands, but retain only the requested interface.
    rows = [" ".join(line.split()) for line in text.splitlines() if line.strip()]
    if len(rows) != 4 or not rows[-1].startswith("Et1 "):
        raise CampaignError("Unexpected scope of flow control output")
    return {"table": "\n".join(rows) + "\n", "rx": row.received, "tx": row.sent}


def resume(cid):
    verify_owned_container(cid)
    result = subprocess.run(
        ["docker", "exec", "-i", cid, "python3", "-"],
        input=Path(__file__).with_name("resume.py").read_bytes(),
        capture_output=True,
        timeout=14,
    )
    if result.returncode:
        raise CampaignError("Private peer check failed")
    data = json.loads(result.stdout)
    if data not in ({"transmitted": 3, "seen": n, "pause_quanta": 0} for n in range(4)):
        raise CampaignError("Invalid peer observation")
    return data


def collect(cli, cid, report):
    cli.command("terminal length 0", "exec")
    report["initial"] = snapshot(cli)
    for stage, (send, receive) in SETTINGS.items():
        profile = "iosxe" if stage == "both_off" else "ios"
        commands = candidate(profile, send, receive)
        cli.command("configure terminal", "global")
        cli.command(PORT, "interface")
        for command in commands:
            cli.command(command, "interface")
        cli.command("end", "exec")
        time.sleep(1)
        running = selected_config(cli.command("show running-config", "exec"))
        if sorted(line.strip() for line in running.splitlines()) != sorted((PORT, *commands)):
            raise CampaignError("Pause settings did not match")
        sample = {
            "input": profile if send == receive else "eos",
            "selected": running,
            "before": snapshot(cli),
        }
        report["observations"][stage] = sample
        if stage in {"both_on", "both_off", "restore"}:
            sample["peer"] = resume(cid)
            time.sleep(2)
        sample["after"] = snapshot(cli)
        for key in ("before", "after"):
            row = read_snapshot("eos", "Ethernet1", sample[key]["table"])
            if row.modes["send"][0] != (send == "on") or row.modes["receive"][0] != (
                receive == "on"
            ):
                raise CampaignError("Pause admin fields did not match")
    report["complete"] = True


def run(cid, out):
    if not re.fullmatch(r"[0-9a-f]{64}", cid) or out.exists():
        raise ValueError("Expected a new isolated lab and capture path")
    verify_owned_container(cid)
    report = {"complete": False, "network_mode": "none", "command": SHOW, "observations": {}}
    cli = CampaignCli(cid, time.monotonic() + 180)
    try:
        collect(cli, cid, report)
    finally:
        cli.close()
        with out.open("x") as file:
            json.dump(report, file, indent=2)
            file.write("\n")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(2)
    run(sys.argv[1], Path(sys.argv[2]))
