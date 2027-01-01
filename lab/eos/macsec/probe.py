"""Read a detached keyless MACsec profile twice after each change on one cEOS guest."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign.run import (
    CampaignCli,
    CampaignError,
    cli_error_reason,
    verify_owned_container,
)
from lab.eos.ethernet_security.probe import status

ROOT = "mac security"
PROFILE = "profile LAB"
ANCHOR = "mka key-server priority 32"
SCI = "sci"
FALLBACK = "traffic unprotected allow"
PLAN = {
    "base": (ROOT, PROFILE, ANCHOR),
    "sci": (ROOT, PROFILE, SCI),
    "both": (ROOT, PROFILE, FALLBACK),
    "fallback-only": (ROOT, PROFILE, "no " + SCI),
    "reset": (ROOT, PROFILE, "no " + FALLBACK),
    "remove": (ROOT, "no " + PROFILE),
}
STATE = r"yes|no|true|false|allowed|denied|enabled|disabled"
QUERY = {
    "show mac security profile LAB": {
        "Profile": "lab",
        "MKA key server priority": "32",
        "SCI": STATE,
        "Include SCI": STATE,
        "Send SCI": STATE,
        "Unprotected traffic": STATE,
        "Traffic unprotected allow": STATE,
        "Allow unprotected traffic": STATE,
    }
}


def signature():
    return hashlib.sha256(json.dumps([PLAN, QUERY], separators=(",", ":")).encode()).hexdigest()


def select(text, *, allowed=frozenset({ANCHOR, SCI, FALLBACK, "no " + SCI, "no " + FALLBACK})):
    """Keep a complete, unambiguous LAB stanza only. No addresses, keys or other values."""
    root = False
    indent = 0
    selected = []
    for line in text.splitlines():
        cmd = line.strip()
        if not cmd or cmd.startswith("!"):
            continue
        if cmd == "end":
            return "".join(x + "\n" for x in selected)
        if cmd.startswith("mac security profile "):
            raise CampaignError("Unexpected profile attachment")
        if cmd == line:
            root = cmd == ROOT
            if root:
                if selected:
                    raise CampaignError("Repeated MACsec context")
                selected.append(ROOT)
            continue
        if not root:
            continue
        level = len(line) - len(line.lstrip())
        if cmd == PROFILE and not indent:
            indent = level
            selected.append(" " + cmd)
        elif indent and level > indent and cmd in allowed and "  " + cmd not in selected:
            selected.append("  " + cmd)
        else:
            raise CampaignError("Unexpected MACsec line or scope")
    raise CampaignError("Incomplete switch readback")


def configure(cli, block):
    if block not in PLAN.values():
        raise ValueError("Expected a fixed MACsec change")
    return _send(cli, block)


def _send(cli, block):
    """Issue a previously checked, fixed block in the disposable guest."""
    cli.command("configure", "global", retries=0)
    prior = cli.hostname + "(config)#"
    outcomes = []
    try:
        for cmd in block:
            os.write(cli.pty.master, cmd.encode("ascii") + b"\n")
            prompt, raw = cli.pty.wait_prompt(timeout=18)
            reason = cli_error_reason(raw)
            if reason or any(r.lstrip().startswith("%") for r in raw.splitlines()):
                if prompt != prior or cmd in (ROOT, PROFILE):
                    raise CampaignError("Unexpected diagnostic in MACsec context")
                outcomes.append(reason or "diagnostic")
                break
            if cmd in (ROOT, PROFILE):
                if prompt == prior or not re.fullmatch(
                    re.escape(cli.hostname) + r"\(config-mac[a-zA-Z0-9-]*\)#", prompt
                ):
                    raise CampaignError("Unexpected MACsec mode")
            elif prompt != prior:
                raise CampaignError("Unexpected command scope")
            prior = prompt
            outcomes.append("prompt")
    finally:
        cli.command("end", "exec", retries=0)
    return outcomes


def run(cid, out):
    if not re.fullmatch("[0-9a-f]{64}", cid) or out.exists():
        raise ValueError("Expected a new isolated lab")
    verify_owned_container(cid)
    report = {"plan_sha256": signature(), "phases": {}, "complete": False}
    cli = CampaignCli(cid, time.monotonic() + 340)
    try:
        cli.command("terminal length 0", "exec", retries=0)

        def read():
            return select(cli.command("show running-config", "exec", retries=0))

        report["before"] = read()
        if report["before"]:
            raise CampaignError("Existing MACsec configuration")
        for phase, block in PLAN.items():
            item = report["phases"][phase] = {"commands": block}
            item["outcomes"] = configure(cli, block)
            for sample in ("first", "repeat"):
                time.sleep(1)
                item[sample] = {"config": read()}
                if phase != "remove":
                    item[sample]["profile"] = status(cli, QUERY)["show mac security profile LAB"]
        report["complete"] = True
    finally:
        cli.close()
        with out.open("x", encoding="ascii") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(2)
    run(sys.argv[1], Path(sys.argv[2]))
