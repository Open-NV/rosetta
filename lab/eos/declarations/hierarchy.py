"""Investigate only inert configuration on a disposable, network-isolated cEOS."""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign.run import CampaignCli, CampaignError, verify_owned_container
from lab.eos.telemetry.probe import (
    FILES,
    PACKAGE,
    WORDS,
    checked_lines,
    enter,
    keywords,
    project,
    send,
)

REPO = "repository LAB-EXT"
URL = "https://repo.example.invalid/eos/extensions/"
DESCRIPTION = "description ROSETTA"
STEPS = {
    "file": (FILES, "nfs file: /exports/files"),
    "file-short": (FILES, "nfs file:"),
    "flash": (FILES, "nfs flash: /exports/flash"),
    "flash-short": (FILES, "nfs flash:"),
    "repository": (PACKAGE, REPO),
    "description": (PACKAGE, REPO, DESCRIPTION),
    "endpoint": (PACKAGE, REPO, "url " + URL),
    "type-url": (PACKAGE, REPO, "type url " + URL),
    "yum": (PACKAGE, REPO, "type yum url " + URL),
}
UPDATES = {
    "flash-help": STEPS["flash-short"],
    "format": (PACKAGE, REPO, "type yum"),
    "endpoint": STEPS["endpoint"],
    "description": STEPS["description"],
    "alternate": (PACKAGE, REPO, "url https://repo.example.invalid:8443/eos/staging/"),
    "label": (PACKAGE, REPO, "description ROSETTA staging"),
    "reset-label": STEPS["description"],
    "restored": STEPS["endpoint"],
}
PLANS = {"hierarchy": STEPS, "repo-update": UPDATES}
PATHS = {
    block[:i]
    for plan in PLANS.values()
    for block in plan.values()
    for i in range(1, len(block) + 1)
}
PATHS.update(
    {
        (PACKAGE, REPO, 'description "ROSETTA"'),
        (PACKAGE, REPO, "type yum"),
        (PACKAGE, REPO, "type url"),
        (FILES, "nfs file: /exports/files flash: /exports/flash"),
        (FILES, "nfs flash: /exports/flash file: /exports/files"),
        (FILES, "nfs file: flash:"),
        (FILES, "nfs flash: file:"),
    }
)
TOKENS = WORDS | {
    "baseurl",
    "base-url",
    "remote",
    "https",
    "transport",
    "path",
    "directory",
    "config",
    "enabled",
    "disabled",
    "protocol",
    "source",
    "protocols",
    "rpm",
    "string",
    "STRING",
    "TEXT",
    "<TEXT>",
    "<WORD>",
}


def snapshot(cli):
    view = project(cli.command("show running-config", "exec", retries=0), PATHS)
    checked_lines(view, PATHS)
    return view


def step(cli, key, help_data, plan):
    block = PLANS[plan][key]
    cli.command("configure", "global", retries=0)
    prompt = cli.hostname + "(config)#"
    try:
        for index, line in enumerate(block[:-1]):
            prompt = enter(cli, line, prompt)
            if not prompt:
                return ["diagnostic", index]
        if key == "file":
            help_data[FILES] = keywords(
                cli, prompt, ("nfs file:", "nfs flash:", "nfs file: /exports/files"), TOKENS
            )
        reply, diag = send(cli, block[-1])
        if diag:
            return ["diagnostic", len(block) - 1]
        if reply == prompt:
            return ["prompt", len(block) - 1]
        if not re.fullmatch(re.escape(cli.hostname) + r"\(config-[A-Za-z0-9_.:-]+\)#", reply):
            raise CampaignError("unexpected mode")
        if key == "flash-help":
            help_data["nfs flash:"] = keywords(
                cli,
                reply,
                ("",),
                TOKENS
                | {
                    "export",
                    "mount-point",
                    "remote-path",
                    "host",
                    "address",
                    "destination",
                    "options",
                    "shutdown",
                    "version",
                    "read-only",
                    "read-write",
                    "nfs-server",
                    "directory",
                    "local-interface",
                    "share",
                },
            )
        if key == "repository":
            help_data[REPO] = keywords(
                cli, reply, ("", "type", "type yum", "url", "description"), TOKENS
            )
        return ["mode", len(block) - 1]
    finally:
        cli.command("end", "exec", retries=0)


def run(cid, out, plan):
    steps = PLANS[plan]
    if not re.fullmatch("[a-f0-9]{64}", cid) or out.exists():
        raise ValueError("need an immutable container ID and a fresh result path")
    verify_owned_container(cid)
    report = {"help": {}, "phases": {}}
    cli = CampaignCli(cid, time.monotonic() + 360)
    try:
        cli.command("terminal length 0", "exec", retries=0)
        start = snapshot(cli)
        if start["paths"] or start["other"]:
            raise CampaignError("existing declarations")
        report["baseline"] = start
        for key in steps:
            outcome = step(cli, key, report["help"], plan)
            record = {"steps": [outcome]}
            report["phases"][key] = record
            for read in ("first", "second"):
                time.sleep(2)
                record[read] = snapshot(cli)
            if key == "repository" and outcome[0] != "mode":
                break
        report["complete"] = True
    finally:
        cli.close()
        with out.open("x", encoding="ascii") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")


if __name__ == "__main__":
    if len(sys.argv) not in {3, 4}:
        raise SystemExit(2)
    try:
        run(sys.argv[1], Path(sys.argv[2]), sys.argv[3] if len(sys.argv) == 4 else "hierarchy")
    except Exception as exc:
        raise SystemExit("Hierarchy trial incomplete: " + type(exc).__name__) from None
