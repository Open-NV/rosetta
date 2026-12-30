"""Compare fixed EOS access declarations on a fresh switch with no external network."""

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

from lab.eos.campaign.run import CampaignCli, CampaignError, verify_owned_container

ROLE = "role LAB-OBSERVER"
NFS = "management file-systems"
CONSOLE = "aaa authentication login console local"
DEFAULT = "aaa authentication login default local"
RULES = (
    "10 permit mode exec command show clock",
    "20 deny mode exec command reload",
    "30 deny mode config command router",
)
INSERT = "15 permit mode exec command show version"
TARGET = "nfs crash: /exports/crash"
PHASES = {
    "role": ((ROLE, *RULES),),
    "insert": ((ROLE, INSERT),),
    "methods": ((CONSOLE,), (DEFAULT,)),
    "files": ((NFS, TARGET),),
    "restore": (("no " + ROLE,), ("no " + CONSOLE,), ("no " + DEFAULT,), ("no " + NFS,)),
}


def signature():
    return hashlib.sha256(json.dumps(PHASES, separators=(",", ":")).encode("ascii")).hexdigest()


def select(text: str):
    """Only exact scoped values may leave the terminal. Ignore banner bodies."""
    parent = None
    banner = False
    ended = False
    seen = []
    unknown = 0
    for raw in text.splitlines():
        line = raw.strip()
        if banner:
            banner = raw != "EOF"
            continue
        if ended and line:
            raise ValueError("Unexpected line after configuration")
        if raw.startswith("banner "):
            banner = True
            parent = None
        elif raw == "end":
            ended = True
        elif not line or line.startswith("!"):
            parent = None
        elif not raw[0].isspace():
            parent = raw if raw in (ROLE, NFS) else None
            if raw in (ROLE, CONSOLE, DEFAULT, NFS):
                seen.append(raw)
            elif raw.startswith(("aaa authentication login ", ROLE, NFS)):
                unknown += 1
        elif parent:
            expected = (*RULES, INSERT) if parent == ROLE else (TARGET,)
            if raw.startswith("   ") and raw[3:] in expected:
                seen.append(raw)
            else:
                unknown += 1
    if not ended or banner or len(seen) != len(set(seen)):
        raise ValueError("Unframed, duplicate or incomplete configuration")
    return {"selected": seen, "unknown": unknown}


def configure(cli, block):
    if not any(block in blocks for blocks in PHASES.values()):
        raise ValueError("Only fixed probe steps are permitted")
    cli.command("configure", "global", retries=0)
    original = cli.hostname + "(config)#"
    prior = original
    outcomes = []
    try:
        for index, line in enumerate(block):
            if time.monotonic() >= cli.deadline:
                raise CampaignError("Declaration deadline exceeded")
            os.write(cli.pty.master, line.encode("ascii") + b"\n")
            prompt, response = cli.pty.wait_prompt(timeout=25)
            if any(t.lstrip().startswith("%") for t in response.splitlines()):
                if prompt != prior:
                    raise CampaignError("Unexpected prompt on diagnostic")
                outcomes.append("diagnostic")
                if index == 0:
                    outcomes.extend(["skipped"] * (len(block) - 1))
                    break
                continue
            if index == 0 and len(block) > 1:
                if not re.fullmatch(
                    re.escape(cli.hostname) + r"\(config-[A-Za-z0-9_.:-]+\)#", prompt
                ):
                    raise CampaignError("Expected submode before entering child commands")
                prior = prompt
            elif prompt != prior:
                raise CampaignError("CLI mode changed unexpectedly")
            outcomes.append("prompt")
    finally:
        cli.command("end", "exec", retries=0)
    return outcomes


def snapshot(cli):
    return select(cli.command("show running-config", "exec", retries=0))


def experiment(cli, report):
    cli.command("terminal length 0", "exec", retries=0)
    report["baseline"] = snapshot(cli)
    if report["baseline"] != {"selected": [], "unknown": 0}:
        raise CampaignError("Existing access or file declarations")
    for label, blocks in PHASES.items():
        observation = {"outcomes": []}
        report["phases"][label] = observation
        for block in blocks:
            observation["outcomes"].append(configure(cli, block))
        for key in ("immediate", "repeat"):
            time.sleep(2)
            observation[key] = snapshot(cli)
    report["complete"] = True


def run(cid: str, out: Path):
    if not re.fullmatch(r"[0-9a-f]{64}", cid) or out.exists():
        raise ValueError("A new output and a full container ID are required")
    verify_owned_container(cid)
    cli = CampaignCli(cid, time.monotonic() + 330)
    report = {"plan_sha256": signature(), "phases": {}, "complete": False}
    try:
        experiment(cli, report)
    finally:
        cli.close()
        with out.open("x", encoding="ascii") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(2)
    run(sys.argv[1], Path(sys.argv[2]))
