"""Observe fixed SNMP view configuration on an isolated cEOSarm guest."""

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

SYS_ROOT = "snmp-server view LAB-SYS system include"
SYS_CHILD = "snmp-server view LAB-SYS system.2 exclude"
OID_ROOT = "snmp-server view LAB-OID 1.3.6.1.2.1.1 include"
OID_CHILD = "snmp-server view LAB-OID 1.3.6.1.2.1.1.5 exclude"
OID_CHILD_REMOVE = "no snmp-server view LAB-OID 1.3.6.1.2.1.1.5"
PLAN = {
    "system_include": (SYS_ROOT,),
    "system_exclude": (SYS_CHILD,),
    "oid_include": (OID_ROOT,),
    "oid_exclude": (OID_CHILD,),
    "oid_restore": (OID_CHILD_REMOVE,),
    "cleanup": (
        "no snmp-server view LAB-SYS system.2",
        "no snmp-server view LAB-SYS system",
        "no snmp-server view LAB-OID 1.3.6.1.2.1.1",
    ),
    "readback_spelling": (SYS_ROOT + "d", SYS_CHILD + "d"),
    "final_cleanup": ("no snmp-server view LAB-SYS system.2", "no snmp-server view LAB-SYS system"),
}

# Permit equivalent spellings of the three planned subtrees only. Keep
# the original line in each snapshot. Canonical keys are for comparison.
SYSTEM = (
    "system",
    "1.3.6.1.2.1.1",
    ".1.3.6.1.2.1.1",
    "iso.3.6.1.2.1.1",
    "mib-2.1",
    "SNMPv2-MIB::system",
    "iso.org.dod.internet.mgmt.mib-2.system",
)


def variants(command, arc="", aliases=()):
    server, view, name, _, action = command.split()
    subtrees = [root + arc for root in SYSTEM] + list(aliases)
    return tuple(
        f"{server} {view} {name} {tree} {spelling}"
        for spelling in (action, action + "d")
        for tree in subtrees
    )


LINES = {
    SYS_ROOT: variants(SYS_ROOT),
    SYS_CHILD: variants(SYS_CHILD, ".2", ("sysObjectID", "SNMPv2-MIB::sysObjectID")),
    OID_ROOT: variants(OID_ROOT),
    OID_CHILD: variants(OID_CHILD, ".5", ("sysName", "SNMPv2-MIB::sysName")),
}
CANONICAL = {literal: key for key, forms in LINES.items() for literal in forms}
EXPECTED = {
    "baseline": frozenset(),
    "system_include": frozenset({SYS_ROOT}),
    "system_exclude": frozenset({SYS_ROOT, SYS_CHILD}),
    "oid_include": frozenset({SYS_ROOT, SYS_CHILD, OID_ROOT}),
    "oid_exclude": frozenset({SYS_ROOT, SYS_CHILD, OID_ROOT, OID_CHILD}),
    "oid_restore": frozenset({SYS_ROOT, SYS_CHILD, OID_ROOT}),
    "cleanup": frozenset(),
    "readback_spelling": frozenset({SYS_ROOT, SYS_CHILD}),
    "final_cleanup": frozenset(),
}


def signature() -> str:
    payload = json.dumps({"plan": PLAN, "lines": LINES}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("ascii")).hexdigest()


def select(text: str) -> dict:
    """Keep only allowlisted global lines in observed order and spelling."""
    selected: list[str] = []
    unrecognized = []
    ended = False
    banner = False
    for raw in text.splitlines():
        line = raw.strip()
        if banner:
            banner = raw != "EOF"
            continue
        if ended:
            if line:
                raise ValueError("Unexpected line after configuration")
            continue
        if raw == "end":
            ended = True
            continue
        if raw.startswith("banner "):
            banner = True
            continue
        if not line or line.startswith("!") or line.startswith("banner "):
            continue
        if raw in CANONICAL:
            selected.append(raw)
        elif re.match(r"snmp-server view LAB-(?:SYS|OID)(?:\s|$)", line):
            if raw != line or len(line.split()) > 12:
                raise ValueError("Unexpected LAB view scope")
            # Preserve a bounded syntax classification only for unknown
            # forms, never the device's arbitrary subtree or adjacent text.
            tokens = line.split()[3:]
            unrecognized.append(
                [
                    token
                    if token in ("include", "exclude", "included", "excluded")
                    else "numeric"
                    if re.fullmatch(r"[.0-9]+", token)
                    else "qualified"
                    if "::" in token
                    else "other"
                    for token in tokens
                ]
            )
            if len(unrecognized) > 8:
                raise ValueError("Unexpected view count")
    if not ended or banner or len(selected) != len({CANONICAL[x] for x in selected}):
        raise ValueError("Unframed or duplicate view configuration")
    return {"views": selected, **({"unknown": unrecognized} if unrecognized else {})}


def configure(cli, block: tuple[str, ...]) -> list[str]:
    if block not in PLAN.values():
        raise ValueError("Only fixed probe steps are permitted")
    outcomes = []
    cli.command("configure", "global", retries=0)
    prompt_expected = cli.hostname + "(config)#"
    try:
        for line in block:
            if time.monotonic() >= cli.deadline:
                raise CampaignError("View declaration deadline exceeded")
            os.write(cli.pty.master, line.encode("ascii") + b"\n")
            prompt, response = cli.pty.wait_prompt(
                timeout=min(25, max(1, int(cli.deadline - time.monotonic())))
            )
            if prompt != prompt_expected:
                raise CampaignError("Unexpected prompt while configuring view")
            diagnostic = any(item.lstrip().startswith("%") for item in response.splitlines())
            outcomes.append("diagnostic" if diagnostic else "prompt")
    finally:
        cli.command("end", "exec", retries=0)
    return outcomes


def snapshot(cli) -> dict:
    return select(cli.command("show running-config", "exec", retries=0))


def observe(cli, expected: frozenset[str], observation: dict) -> None:
    states = []
    for key in ("immediate", "repeat"):
        time.sleep(2)
        state = snapshot(cli)
        observation[key] = state
        states.append(state)
    observation["matches_expected"] = all(
        "unknown" not in state and {CANONICAL[line] for line in state["views"]} == expected
        for state in states
    )
    observation["stable"] = states[0] == states[1]


def experiment(cli, report: dict) -> None:
    cli.command("terminal length 0", "exec", retries=0)
    baseline = snapshot(cli)
    report["baseline"] = baseline
    if baseline != {"views": []}:
        raise CampaignError("Existing selected SNMP view declarations")
    for phase, commands in PLAN.items():
        item = {"commands": list(commands), "outcomes": []}
        report["phases"][phase] = item
        item["outcomes"] = configure(cli, commands)
        observe(cli, EXPECTED[phase], item)
    report["complete"] = True


def run(cid: str, out: Path) -> None:
    if not re.fullmatch(r"[0-9a-f]{64}", cid) or out.exists():
        raise ValueError("A new output and a full container ID are required")
    verify_owned_container(cid)
    cli = CampaignCli(cid, time.monotonic() + 330)
    report = {"plan_sha256": signature(), "phases": {}, "complete": False}
    try:
        experiment(cli, report)
    finally:
        cli.close()
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("x", encoding="ascii") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(2)
    path = Path(sys.argv[2])
    run(sys.argv[1], path)
    result = json.loads(path.read_text())
    if not result["complete"]:
        raise SystemExit(1)
    if any(
        not item["matches_expected"] or not item["stable"] or "diagnostic" in item["outcomes"]
        for item in result["phases"].values()
    ):
        raise SystemExit(3)
