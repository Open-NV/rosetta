"""Fixed event and package declarations. No link transitions, package commands or remote hosts."""

from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.apis.probe import signature
from lab.eos.campaign.run import CampaignCli, CampaignError, verify_owned_container

HANDLER = "event-handler LAB-LINK"
ACTION = "action bash echo LAB_LINK"
TRIGGER = "trigger on-intf ethernet 1 operstatus"
PACKAGE = "management package"
URL = "https://repo.example.invalid:8443/eos/"
REPO = "repository LAB-EXT type url " + URL
YUM = "repository LAB-PKG type yum url " + URL
PHASES = {
    "initial": (
        (HANDLER, ACTION),
        (HANDLER, TRIGGER),
        (HANDLER, "delay 60"),
        (PACKAGE + " " + REPO,),
    ),
    "changed": ((HANDLER, "delay 15"), (PACKAGE, REPO), (PACKAGE, YUM)),
    "restored": ((HANDLER, "delay 60"),),
    "removed": (("no " + HANDLER,),),
}
# Keep the original plan reproducible. Each alternative in this follow-up
# uses a separate name in a new guest, and none invokes an extension.
ORIGIN = "https://repo.example.invalid/eos/extensions/"
REPOSITORIES = {
    "global": ((PACKAGE + " repository lab-ext type url " + ORIGIN,),),
    "nested": ((PACKAGE, "repository lab-child type url " + ORIGIN),),
    "full-in-mode": ((PACKAGE, PACKAGE + " repository lab-full type url " + ORIGIN),),
    "url-only": ((PACKAGE, "repository lab-url url " + ORIGIN),),
    "type-yum": ((PACKAGE, "repository lab-yum type yum url " + ORIGIN),),
    "type-remote": ((PACKAGE, "repository lab-remote type remote url " + ORIGIN),),
}
REPO_LINES = {paths[0][-1].removeprefix(PACKAGE + " ") for paths in REPOSITORIES.values()}
CHILDREN = {
    HANDLER: {
        ACTION,
        TRIGGER,
        "trigger on-intf Ethernet1 operstatus",
        "trigger on-intf Ethernet 1 operstatus",
        "delay 15",
        "delay 60",
        "no shutdown",
        "shutdown",
    },
    PACKAGE: {REPO, YUM, *REPO_LINES},
}
TOP = {HANDLER, PACKAGE, PACKAGE + " " + REPO, PACKAGE + " " + YUM} | {
    PACKAGE + " " + line for line in REPO_LINES
}


def project(output):
    """Allowlist each level. Drop unknown data and report a count."""
    parent = None
    banner = False
    selected = []
    unknown = 0
    for raw in output.splitlines():
        if banner:
            banner = raw != "EOF"
            continue
        if raw.startswith("banner "):
            parent = None
            banner = True
            continue
        line = raw.strip()
        if not line or line.startswith("!"):
            parent = None
            continue
        if not raw[0].isspace():
            parent = line if line in CHILDREN else None
            if line in TOP:
                selected.append(line)
            elif line.startswith(("event-handler LAB-", PACKAGE)):
                unknown += 1
        elif parent:
            if line in CHILDREN[parent]:
                selected.append("   " + line)
            else:
                unknown += 1
    if banner:
        raise ValueError("Incomplete banner")
    return {"lines": selected, "unknown": unknown}


def diagnostic(raw):
    for line in raw.splitlines():
        if line.lstrip().startswith("%"):
            for stem in (
                "Invalid input",
                "Incomplete command",
                "Ambiguous command",
                "Unrecognized command",
            ):
                if line.lstrip().startswith("% " + stem):
                    return stem
    return "other"


def apply(cli, path):
    if not any(path in steps for steps in (*PHASES.values(), *REPOSITORIES.values())):
        raise ValueError("Expected a fixed declaration")
    cli.command("configure", "global", retries=0)
    try:
        prompt = cli.hostname + "(config)#"
        for i, line in enumerate(path):
            previous = prompt
            os.write(cli.pty.master, line.encode("ascii") + b"\n")
            prompt, response = cli.pty.wait_prompt(timeout=25)
            if any(t.lstrip().startswith("%") for t in response.splitlines()):
                if any(path in steps for steps in REPOSITORIES.values()):
                    return ["diagnostic", i, diagnostic(response)]
                return ["diagnostic", i]
            if not re.fullmatch(
                re.escape(cli.hostname) + r"\(config(?:-[A-Za-z0-9_.:-]+)*\)#", prompt
            ):
                raise CampaignError("Unexpected CLI mode")
            if i == 0 and len(path) == 2:
                if prompt == previous:
                    return ["no-child-mode", i]
                child = "handler-" if line == HANDLER else "mgmt-package"
                if "(config-" + child not in prompt and not (
                    line == HANDLER and "(config-event-" in prompt
                ):
                    return ["unrecognized-child", i]
            elif previous != prompt:
                return ["mode-change", i]
        return ["prompt", len(path)]
    finally:
        cli.command("end", "exec", retries=0)


def run(cid, out, *, repositories=False):
    plan = REPOSITORIES if repositories else PHASES
    if not re.fullmatch(r"[0-9a-f]{64}", cid) or out.exists():
        raise ValueError("Expected immutable guest ID and new output")
    verify_owned_container(cid)
    cli = CampaignCli(cid, time.monotonic() + 360)
    report = {"plan_sha256": signature(plan), "preflight": False, "phases": {}, "complete": False}
    try:
        cli.command("terminal length 0", "exec", retries=0)
        initial = cli.command("show running-config", "exec", retries=0)
        if any(marker in initial for marker in (HANDLER, "LAB-EXT", "LAB-PKG", PACKAGE)):
            raise CampaignError("Pre-existing declaration")
        report["preflight"] = True
        for phase, steps in plan.items():
            result = {"outcomes": []}
            report["phases"][phase] = result
            for path in steps:
                result["outcomes"].append(apply(cli, path))
            for key in ("immediate", "repeat"):
                time.sleep(4)
                result[key] = project(cli.command("show running-config", "exec", retries=0))
        report["complete"] = True
    finally:
        cli.close()
        with out.open("x", encoding="ascii") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")


if __name__ == "__main__":
    if len(sys.argv) != 3 and sys.argv[3:] not in (["declarations"], ["repositories"]):
        raise SystemExit(2)
    run(sys.argv[1], Path(sys.argv[2]), repositories=sys.argv[3:] == ["repositories"])
