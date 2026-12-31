"""One private cEOS switch. Measure port limits separately from unkeyed profile readback."""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign.run import (
    CampaignCli,
    CampaignError,
    StepError,
    cli_error_reason,
    verify_owned_container,
)

WORKER = Path(__file__).with_name("frames.py")
INGRESS, EGRESS, LINK = ("interface Ethernet" + str(i) for i in (2, 3, 4))
ACCESS = ("switchport", "switchport mode access", "switchport access vlan 314")
SECURE = "switchport port-security"
LIMIT = SECURE + " mac-address maximum "
ACTION = SECURE + " violation protect log"
MAC = "mac security"
PROFILE = "profile LAB"
BIND = "mac security profile LAB"
TAGGED = LINK + ".10"
ENCAP = "encapsulation dot1q vlan 20"
INITIAL = (
    "cipher aes128-gcm-xpn",
    "mka key-server priority 32",
    "mka session rekey-period 600",
    "replay protection window 100",
)
CHANGED = (
    "cipher aes256-gcm-xpn",
    "mka key-server priority 7",
    "mka session rekey-period 60",
    "replay protection window 200",
)
PLAN = {
    "access": (("vlan 314",), (INGRESS, *ACCESS), (EGRESS, *ACCESS)),
    "profile": ((MAC, PROFILE, *INITIAL), (LINK, "no switchport"), (TAGGED, ENCAP, BIND)),
    "profile-change": ((MAC, PROFILE, *CHANGED),),
    "profile-remove": (
        (TAGGED, "no " + BIND),
        ("no " + TAGGED,),
        (LINK, "switchport"),
        (MAC, "no " + PROFILE),
    ),
    # Replay the compact running configuration returned in trial 1.
    "two": ((INGRESS, ACTION, LIMIT + "2"),),
    "three": ((INGRESS, LIMIT + "3"),),
    "remove": ((INGRESS, "no " + ACTION, "no " + LIMIT.rstrip(), "no " + SECURE),),
    "restore": (
        (INGRESS, "no switchport access vlan", "default switchport mode"),
        (EGRESS, "no switchport access vlan", "default switchport mode"),
        ("no vlan 314",),
    ),
}
CHECKS = {
    "show interfaces Ethernet2 switchport": {
        "Administrative Mode": r"(?:static )?access|trunk|dynamic auto|routed",
        "Operational Mode": r"(?:static )?access|trunk|down|routed",
        "Access Mode VLAN": r"[0-9]{1,4}(?: \(VLAN[0-9]+\))?",
    },
    "show port-security interface Ethernet2": {
        "Port Security": "enabled|disabled",
        "Port Status": "secure-(?:up|down|shutdown)",
        "Violation Mode": r"protect(?: log)?|shutdown",
        "Maximum MAC Addresses": r"[0-9]{1,5}",
        "Total MAC Addresses": r"[0-9]{1,5}",
        "Security Violation Count": r"[0-9]{1,19}",
    },
}
ALLOWED = {
    INGRESS: {*ACCESS, SECURE, LIMIT + "2", LIMIT + "3", ACTION, SECURE + " violation protect"},
    EGRESS: set(ACCESS),
    LINK: {BIND, "no switchport"},
    TAGGED: {ENCAP, BIND},
    MAC: {PROFILE},
    PROFILE: {*INITIAL, *CHANGED},
}


PROFILE_CHECK = {
    "show mac security profile LAB": {
        "Profile": "lab",
        "Cipher": "aes(?:128|256)-gcm-xpn",
        "MKA key server priority": "[0-9]{1,3}",
        "Session rekey period": r"[0-9]{1,6}(?: seconds)?",
        "Replay protection window": r"[0-9]{1,10}",
    }
}


def signature():
    return hashlib.sha256(
        json.dumps([PLAN, CHECKS, PROFILE_CHECK], separators=(",", ":")).encode()
    ).hexdigest()


def project(raw):
    """Keep exact known commands in context. Unknown related lines invalidate the comparison."""
    result = []
    root = None
    profile_indent = None
    unknown = False
    end = False
    for row in raw.splitlines():
        text = row.strip()
        if text == "end":
            end = True
            break
        if not text or text.startswith("!"):
            continue
        if row == text:
            root = text
            profile_indent = None
            if root in (MAC, "vlan 314"):
                result.append(root)
            continue
        if root not in ALLOWED:
            if text == BIND or text.startswith(SECURE):
                unknown = True
            continue
        indent = len(row) - len(row.lstrip())
        if root == MAC and text == PROFILE:
            profile_indent = indent
            result.append(" " + PROFILE)
        elif (
            root == MAC
            and profile_indent is not None
            and indent > profile_indent
            and text in ALLOWED[PROFILE]
        ):
            result.append("  " + text)
        elif root != MAC and text in ALLOWED[root]:
            if root not in result:
                result.append(root)
            result.append(" " + text)
        elif root == MAC or text.startswith(
            (
                "mac security",
                "switchport port-security",
                "switchport mode",
                "switchport access vlan",
            )
        ):
            unknown = True
    if not end:
        raise CampaignError("Incomplete running configuration")
    return {"config": "".join(line + "\n" for line in result), "unknown": unknown}


def status(cli, queries=CHECKS):
    data = {}
    for query, fields in queries.items():
        try:
            response = cli.command(query, "exec", retries=0)
        except StepError as err:
            if err.category != "cli_rejected":
                raise
            data[query] = {"rejected": True}
            continue
        found = {}
        for line in response.splitlines():
            key, _, value = line.strip().partition(":")
            key, value = key.strip(), value.strip().lower()
            if key in fields and re.fullmatch(fields[key], value, re.ASCII):
                if key in found:
                    raise CampaignError("Ambiguous status data")
                found[key] = value
        data[query] = found
    return data


def configure(cli, block):
    if not any(block in group for group in PLAN.values()):
        raise ValueError("Expected fixed trial commands")
    cli.command("configure", "global", retries=0)
    prior = cli.hostname + "(config)#"
    outcomes = []
    try:
        for index, line in enumerate(block):
            if time.monotonic() >= cli.deadline:
                raise CampaignError("Configuration deadline exceeded")
            os.write(cli.pty.master, line.encode("ascii") + b"\n")
            prompt, response = cli.pty.wait_prompt(timeout=20)
            rejected = cli_error_reason(response)
            if rejected or any(r.lstrip().startswith("%") for r in response.splitlines()):
                if prompt != prior:
                    raise CampaignError("Unexpected diagnostic context")
                outcomes.append(rejected or "diagnostic")
                if line in {MAC, PROFILE, INGRESS, EGRESS, LINK, TAGGED, SECURE, ENCAP, ACTION}:
                    outcomes.extend(["skipped"] * (len(block) - index - 1))
                    break
                continue
            if line in (INGRESS, EGRESS, LINK, TAGGED):
                expected = (
                    cli.hostname + "(config-if-Et" + line.removeprefix("interface Ethernet") + ")#"
                )
            elif line in (MAC, PROFILE, "vlan 314"):
                family = r"mac[a-zA-Z0-9-]*" if line != "vlan 314" else r"vlan(?:-314)?"
                if prompt == prior or not re.fullmatch(
                    re.escape(cli.hostname) + r"\(config-" + family + r"\)#", prompt
                ):
                    raise CampaignError("Unexpected submode")
                expected = prompt
            else:
                expected = prior
            if prompt != expected:
                raise CampaignError("Unexpected prompt")
            prior = prompt
            outcomes.append("prompt")
    finally:
        cli.command("end", "exec", retries=0)
    return outcomes


def counts(cid, worker):
    verify_owned_container(cid)
    proc = subprocess.run(
        ["docker", "exec", "-i", cid, "python3", "-"],
        input=worker,
        capture_output=True,
        timeout=18,
        check=False,
    )
    if proc.returncode:
        raise CampaignError("Guest frame worker failed")
    data = json.loads(proc.stdout)
    if not isinstance(data, dict) or set(data) != {
        "first",
        "second",
        "third",
        "repeat_first",
        "unexpected",
    }:
        raise CampaignError("Invalid frame report")
    for name, count in data.items():
        if type(count) is not int or not 0 <= count <= (10000 if name == "unexpected" else 4):
            raise CampaignError("Invalid count")
    return data


def run(cid, out):
    if not re.fullmatch("[0-9a-f]{64}", cid) or out.exists():
        raise ValueError("Expected disposable guest and new output")
    verify_owned_container(cid)
    worker = WORKER.read_bytes()
    report = {
        "plan_sha256": signature(),
        "worker_sha256": hashlib.sha256(worker).hexdigest(),
        "phases": {},
        "complete": False,
    }
    cli = CampaignCli(cid, time.monotonic() + 370)
    try:
        cli.command("terminal length 0", "exec", retries=0)

        def read():
            return project(cli.command("show running-config", "exec", retries=0))

        baseline = report["before"] = read()
        if baseline["config"] or baseline["unknown"]:
            raise CampaignError("Unclean switch")
        ready = 0
        for name, blocks in PLAN.items():
            phase = report["phases"][name] = {"commands": []}
            for block in blocks:
                outcomes = configure(cli, block)
                phase["commands"].append(outcomes)
                if name == "access" and set(outcomes) != {"prompt"}:
                    raise CampaignError("Failed to create private switch topology")
            if name == "access":
                ready = time.monotonic() + 70
            time.sleep(2)
            phase["immediate"] = read()
            if name in {"profile", "profile-change"}:
                phase["profile_status"] = status(cli, PROFILE_CHECK)
            if name in {"two", "three", "remove"}:
                time.sleep(max(0, ready - time.monotonic()))
                phase["pre"] = status(cli)
                phase["received"] = counts(cid, worker)
                time.sleep(2)
                phase["post"] = status(cli)
            else:
                time.sleep(2)
            phase["repeat"] = read()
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
