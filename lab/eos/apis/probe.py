"""Isolated cEOS management transports. Only fixed paths and state labels leave the console."""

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

from lab.eos.campaign.run import CampaignCli, CampaignError, StepError, verify_owned_container

ROOT = Path(__file__).resolve().parent
VRF = "vrf instance LAB-API"
ACL = "ip access-list standard LAB-OPS"
GNMI = "management api gnmi"
SSH = "management api netconf"
HTTPS = "management api restconf"
SERVICES = (GNMI, SSH, HTTPS)
# A path is one independent CLI descent. Re-enter the header for each
# option so a rejected setting can never change the parent of another.
BASE = (
    (VRF,),
    (ACL, "10 permit 192.0.2.0/24"),
    (ACL, "20 deny any"),
)
NAMED = (
    (GNMI, "transport grpc LABRPC", "vrf LAB-API"),
    (GNMI, "transport grpc LABRPC", "port 16030"),
    (GNMI, "transport grpc LABRPC", "ip access-group LAB-OPS"),
    (GNMI, "transport grpc LABRPC", "authorization requests"),
    (SSH, "transport ssh LABSSH", "vrf LAB-API"),
    (SSH, "transport ssh LABSSH", "port 10830"),
    (HTTPS, "transport https LABHTTPS", "vrf LAB-API"),
    (HTTPS, "transport https LABHTTPS", "port 16020"),
)
CHANGED = (
    (GNMI, "transport grpc LABRPC", "port 16031"),
    (SSH, "transport ssh LABSSH", "port 10831"),
    (HTTPS, "transport https LABHTTPS", "port 16021"),
)
RESTORED = (NAMED[1], NAMED[5], NAMED[7])
ADDITIONAL = (
    (GNMI, "transport grpc default", "port 16032"),
    (GNMI, "no shutdown"),
)
PHASES = {"named": BASE + NAMED, "changed": CHANGED, "restored": RESTORED, "additional": ADDITIONAL}
PLAN = tuple(
    dict.fromkeys(
        path[:i] for paths in PHASES.values() for path in paths for i in range(1, len(path) + 1)
    )
)
HEADERS = {path[0] for path in PLAN}
MARKERS = ("LAB-API", "LAB-OPS", "LABRPC", "LABSSH", "LABHTTPS", *SERVICES)
SIGNATURE = hashlib.sha256(json.dumps(PHASES, separators=(",", ":")).encode("ascii")).hexdigest()


def commands(paths):
    return "".join("configure\n" + "\n".join(path) + "\nend\n" for path in paths)


def project(config: str):
    """Scope lines by actual indentation. Unknown lines are counted, never exported."""
    stack = []
    hits = []
    unexpected = 0
    repeated = 0
    banner = False
    for raw in config.splitlines():
        line = raw.strip()
        if banner:
            if line == "EOF":
                banner = False
            continue
        if line.startswith("banner "):
            stack.clear()
            banner = True
            continue
        if not line or line.startswith("!"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        while stack and stack[-1][0] >= indent:
            stack.pop()
        if not stack and indent:
            continue
        stack.append((indent, line))
        path = tuple(part for _, part in stack)
        if path[0] not in HEADERS:
            continue
        if path not in PLAN:
            unexpected += 1
            continue
        slot = PLAN.index(path)
        if slot in hits:
            repeated += 1
        else:
            hits.append(slot)
    if banner:
        raise ValueError("Incomplete banner in running configuration")
    return {"indices": hits, "unexpected": unexpected, "duplicates": repeated}


def selected(snapshot):
    indices = snapshot["indices"]
    if any(type(i) is not int or not 0 <= i < len(PLAN) for i in indices) or len(
        set(indices)
    ) != len(indices):
        raise ValueError("Invalid observation index")
    chain = []
    lines = []
    for index in indices:
        path = PLAN[index]
        if path[:-1] != tuple(chain[: len(path) - 1]):
            raise ValueError("Missing observed parent")
        chain = list(path)
        lines.append("   " * (len(path) - 1) + path[-1])
    return "\n".join([*lines, ""])


def status(output):
    """Only report explicitly recognized status. No raw host or location strings."""
    enabled = re.findall(r"(?im)^[ \t]*Enabled:[ \t]*(Yes|No)[ \t]*$", output)
    servers = re.findall(
        r"(?im)^[ \t]*Server:[ \t]*running on port ([0-9]+), in (LAB-API|default) VRF[ \t]*$",
        output,
    )
    values = [
        (int(port), vrf)
        for port, vrf in servers
        if int(port) in {16030, 16031, 10830, 10831, 16020, 16021, 16032}
    ]
    return {
        "enabled": enabled[0].lower() if len(enabled) == 1 else "unknown",
        "servers": [list(v) for v in values],
    }


def apply(cli, path):
    if not any(path in paths for paths in PHASES.values()):
        raise ValueError("Not a fixed management API path")
    cli.command("configure", "global", retries=0)
    current = cli.hostname + "(config)#"
    try:
        for i, line in enumerate(path):
            os.write(cli.pty.master, line.encode("ascii") + b"\n")
            prompt, output = cli.pty.wait_prompt(timeout=25)
            if any(t.lstrip().startswith("%") for t in output.splitlines()):
                return ["diagnostic", i]
            if not re.fullmatch(
                re.escape(cli.hostname) + r"\(config(?:-[A-Za-z0-9_.:-]+)+\)#", prompt
            ):
                return ["unexpected-mode", i]
            if i + 1 < len(path) and current == prompt:
                return ["no-submode", i]
            if i and i + 1 == len(path) and prompt != current:
                return ["unexpected-submode", i]
            current = prompt
        return ["prompt", len(path)]
    finally:
        cli.command("end", "exec", retries=0)


def read(cli):
    result = project(cli.command("show running-config", "exec", retries=0))
    result["status"] = {}
    for header in SERVICES:
        try:
            result["status"][header] = status(cli.command("show " + header, "exec", retries=0))
        except StepError:
            result["status"][header] = None
    return result


def run(cid, out):
    verify_owned_container(cid)
    if not re.fullmatch(r"[a-f0-9]{64}", cid):
        raise ValueError("Expected immutable container ID")
    if out.exists():
        raise ValueError("Use a new output file")
    result = {"plan_sha256": SIGNATURE, "phases": {}, "preflight": False, "complete": False}
    cli = CampaignCli(cid, time.monotonic() + 540)
    try:
        cli.command("terminal length 0", "exec", retries=0)
        initial = cli.command("show running-config", "exec", retries=0)
        if any(m.lower() in initial.lower() for m in MARKERS):
            raise CampaignError("Existing target in initial configuration")
        result["preflight"] = True
        for phase, paths in PHASES.items():
            record = {"results": []}
            result["phases"][phase] = record
            for path in paths:
                record["results"].append(apply(cli, path))
            time.sleep(4)
            record["immediate"] = read(cli)
            time.sleep(6)
            record["repeat"] = read(cli)
        result["complete"] = True
    finally:
        cli.close()
        with out.open("x", encoding="ascii") as stream:
            json.dump(result, stream, indent=2)
            stream.write("\n")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(2)
    run(sys.argv[1], Path(sys.argv[2]))
