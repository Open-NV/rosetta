"""Hold the BPDU filter constant and vary the guard on a clean virtual switch."""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.apis.probe import signature
from lab.eos.campaign.run import CampaignCli, CampaignError, verify_owned_container
from lab.eos.stp_live import probe, recovery

ENABLE = probe.GUARD + "enable"
DISABLE = probe.GUARD + "disable"
PHASES = {
    "guard-on": ((probe.PORT, recovery.PER_PORT),),
    "guard-off": ((probe.PORT, DISABLE),),
    "guard-restored": ((probe.PORT, ENABLE),),
}
PLAN = signature([probe.SETUP, PHASES, probe.RESET])


def reason(text):
    rows = [
        line.split() for line in text.splitlines() if re.match(r"^\s*Et(?:hernet)?2\s", line, re.I)
    ]
    if not rows:
        return "none" if not text.strip() or "Reason" in text else "other"
    if len(rows) != 1 or len(rows[0]) < 3:
        raise CampaignError("Ambiguous errdisable reason")
    return "bpduguard" if rows[0][-1].lower() == "bpduguard" else "other"


def run(cid, dest):
    if not re.fullmatch(r"[a-f0-9]{64}", cid) or dest.exists():
        raise ValueError("Expected an owned switch and fresh output")
    verify_owned_container(cid)
    translated = probe.translated()
    cli = CampaignCli(cid, time.monotonic() + 325)
    report = {"plan": PLAN, "peer": recovery.PEER_HASH, "phases": {}}

    def read():
        return recovery.saved(cli.command("show running-config", "exec", retries=0))

    def measure():
        return {
            "status": probe.port_status(
                cli.command("show interfaces Ethernet2 status", "exec", retries=0)
            ),
            "received": probe.peer(cid, "test"),
        }

    try:
        cli.command("terminal length 0", "exec", retries=0)
        if read():
            raise CampaignError("Non-default guard state or recovery settings")
        for path in probe.SETUP:
            if not recovery.configure(cli, translated if path == probe.PROTECTED else path):
                raise CampaignError("Setup failed")
        time.sleep(8)
        for name, changes in PHASES.items():
            print(name, flush=True)
            for path in changes:
                recovery.configure(cli, path)
            time.sleep(3)
            row = {"before": read(), "initial": measure()}
            row["sent"] = probe.peer(cid, "on")
            try:
                row["during"] = measure()
                why = cli.command("show interfaces status errdisabled", "exec", retries=0)
                print(why, flush=True)
                row["reason"] = reason(why)
            finally:
                row["removed"] = probe.peer(cid, "off")
            row["after"] = read()
            # Use the same reset and idle time before each following encounter.
            for path in probe.RESET:
                recovery.configure(cli, path)
                time.sleep(3)
            row["restored"] = measure()
            report["phases"][name] = row
            print(row, flush=True)
        with dest.open("x", encoding="ascii") as stream:
            stream.write(json.dumps(report, indent=2) + "\n")
    finally:
        cli.close()


def counts(report):
    if (
        set(report) != {"plan", "peer", "phases"}
        or report["plan"] != PLAN
        or report["peer"] != recovery.PEER_HASH
        or list(report["phases"]) != list(PHASES)
    ):
        raise ValueError("Unexpected filter trial")
    passed = 0
    for name, row in report["phases"].items():
        guarded = name != "guard-off"
        lines = sorted(
            [probe.ACCESS[2], probe.EDGE, recovery.PER_PORT, ENABLE if guarded else DISABLE]
        )
        if set(row) != {
            "before",
            "initial",
            "sent",
            "during",
            "reason",
            "removed",
            "after",
            "restored",
        }:
            raise ValueError("Unexpected filter observation")
        passed += int(
            row["before"] == row["after"] == lines
            and recovery.delivery_matches(row["initial"], recovery.OPEN)
            and recovery.delivery_matches(row["restored"], recovery.OPEN)
            and recovery.delivery_matches(
                row["during"], recovery.BLOCKED if guarded else recovery.OPEN
            )
            and row["reason"] == ("bpduguard" if guarded else "none")
            and type(row["sent"]) is int
            and 0 < row["sent"] <= 10
            and row["removed"] is True
        )
    return passed, len(PHASES)


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]))
