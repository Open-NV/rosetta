"""Observe expiry and confirmation in one disposable, isolated cEOS guest."""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.transactions import probe

SECONDS = 30
TIMER = f"commit timer 00:00:{SECONDS}"
TRIALS = {"expire": ("LAB-EXPIRE", "Ethernet6"), "confirm": ("LAB-KEEP", "Ethernet6-commit")}
CONFIRM = "configure session LAB-KEEP commit"
COMMANDS = {
    "terminal length 0",
    "configure terminal",
    "interface Ethernet6",
    "interface Ethernet7",
    "description " + probe.DESCRIPTIONS["Ethernet7"],
    "exit",
    "end",
    "no description",
    TIMER,
    CONFIRM,
    *("configure session " + name for name, _ in TRIALS.values()),
    *("description " + probe.DESCRIPTIONS[key] for _, key in TRIALS.values()),
}


def expected():
    clean = {"Ethernet6": None, "Ethernet7": None}
    baseline = {**clean, "Ethernet7": "Ethernet7"}
    result = {"initial": clean, "baseline": baseline}
    for phase, (_, key) in TRIALS.items():
        during = {**baseline, "Ethernet6": key}
        result[phase + "_active"] = during
        result[phase + "_after"] = baseline if phase == "expire" else during
    return {**result, "cleanup": clean}


def counts(report):
    if report.get("complete") is not True or report.get("timer_seconds") != SECONDS:
        return 0, 2
    for label, state in expected().items():
        if report["observations"].get(label) != {"first": state, "repeat": state, "stable": True}:
            return 0, 2
    for phase in TRIALS:
        elapsed = report["elapsed_ms"][phase]
        if not (0 < elapsed["active"] < SECONDS * 1000 < elapsed["after"]):
            return 0, 2
        if phase == "confirm" and not elapsed["active"] <= elapsed["confirmed"] < SECONDS * 1000:
            return 0, 2
    return 2, 2


def run(cid, out):
    if not re.fullmatch(r"[0-9a-f]{64}", cid) or out.exists():
        raise ValueError("Expected immutable owned guest ID and new output path")
    probe.verify_owned_container(cid)
    result = {
        "timer_seconds": SECONDS,
        "elapsed_ms": {},
        "stages": {},
        "observations": {},
        "complete": False,
    }
    states = expected()
    cli = probe.CampaignCli(cid, time.monotonic() + 300)

    def send(label, command, mode="exec"):
        if command not in COMMANDS or label in result["stages"]:
            raise ValueError("Outside fixed timed-session plan")
        outcome, digest, _ = probe._exchange(cli, command, mode)
        if not probe._record(result, label, outcome, digest):
            raise probe.CampaignError("Timed session command failed at " + label)

    def check(label):
        if probe._read(cli, result, label) != states[label]:
            raise probe.CampaignError("Unexpected selected descriptions at " + label)

    try:
        send("paging", "terminal length 0")
        check("initial")
        send("setup", "configure terminal", "config")
        send("untouched", "interface Ethernet7", "config")
        send("sentinel", "description " + probe.DESCRIPTIONS["Ethernet7"], "config")
        send("leave", "end")
        check("baseline")
        for phase, (name, key) in TRIALS.items():
            send(phase + "_open", "configure session " + name, "session")
            send(phase + "_interface", "interface Ethernet6", "session")
            send(phase + "_description", "description " + probe.DESCRIPTIONS[key], "session")
            send(phase + "_exit", "exit", "session")
            started = time.monotonic()
            send(phase + "_timer", TIMER)
            acknowledged = time.monotonic()
            check(phase + "_active")
            elapsed = result["elapsed_ms"][phase] = {
                "active": int(1000 * (time.monotonic() - started))
            }
            if phase == "confirm":
                if time.monotonic() - started >= SECONDS - 5:
                    raise probe.CampaignError("Insufficient confirmation time")
                send("confirm_named", CONFIRM)
                elapsed["confirmed"] = int(1000 * (time.monotonic() - started))
            time.sleep(max(0, acknowledged + SECONDS + 8 - time.monotonic()))
            elapsed["after"] = int(1000 * (time.monotonic() - acknowledged))
            check(phase + "_after")
        send("restore", "configure terminal", "config")
        for port in ("Ethernet6", "Ethernet7"):
            send("restore_" + port, "interface " + port, "config")
            send("clear_" + port, "no description", "config")
        send("finish", "end")
        check("cleanup")
        result["complete"] = True
    finally:
        cli.close()
        with out.open("x", encoding="ascii") as stream:
            json.dump(result, stream, indent=2)
            stream.write("\n")
    return counts(result)


if __name__ == "__main__":
    if len(sys.argv) != 3 or run(sys.argv[1], Path(sys.argv[2])) != (2, 2):
        raise SystemExit(1)
