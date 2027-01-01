"""Measure L2 frame handling configuration in one disposable, isolated EOS guest."""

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
    StepError,
    cli_error_reason,
    verify_owned_container,
)

ROOT = "l2-protocol"
QUERY = "show l2-protocol forwarding interface detail"
RULES = {
    "LABT": ("macsec tagged forward", "isis forward", "pause untagged forward"),
    "LABU": ("macsec untagged forward", "lldp tagged forward", "lacp forward", "stp forward"),
    "LABF": ("macsec forward",),
    "LABD": ("macsec tagged drop",),
}
PORTS = {f"Ethernet{i}": name for i, name in enumerate(RULES, 1)}
PLAN = {
    **{name: (ROOT, f"forwarding profile {name}", *lines) for name, lines in RULES.items()},
    **{
        port: (f"interface {port}", f"l2-protocol forwarding profile {name}")
        for port, name in PORTS.items()
    },
    "detach": ("interface Ethernet1", "no l2-protocol forwarding profile"),
    "rebind": ("interface Ethernet1", "l2-protocol forwarding profile LABF"),
}
SECURITY = "mac security"
PROFILE = "profile LAB"
TX = "eapol mac destination tx 0100.5e7f.1234"
RX = "eapol mac destination rx physical only"
BOTH = TX + " rx physical only"
CLEAR = "no eapol mac destination"
RETIRE = "key retirement immediate"
WAN = {
    "anchor": (SECURITY, PROFILE, "mka key-server priority 32"),
    "retire": (SECURITY, PROFILE, RETIRE),
    "restore-retirement": (SECURITY, PROFILE, "no " + RETIRE),
    "transmit": (SECURITY, TX),
    "both": (SECURITY, BOTH),
    "clear": (SECURITY, CLEAR),
    "receive": (SECURITY, RX),
    "restore": (SECURITY, CLEAR),
    "compact": (SECURITY, TX.replace(" tx ", " ")),
    "compact-unicast": (SECURITY, "eapol mac destination 0200.0000.0012"),
    "colon": (SECURITY, "eapol mac destination 01:00:5e:7f:12:34"),
    "clear-compact": (SECURITY, CLEAR),
    "profile-compact": (SECURITY, PROFILE, TX.replace(" tx ", " ")),
    "profile-tx": (SECURITY, PROFILE, TX),
    "profile-rx": (SECURITY, PROFILE, RX),
    "profile-restore": (SECURITY, PROFILE, CLEAR),
    "remove": (SECURITY, "no " + PROFILE),
    "encrypt-control": (SECURITY, "l2-protocol ethernet-flow-control encrypt"),
    "restrictions": (SECURITY, "fips restrictions"),
}
HEADERS = {f"forwarding profile {k}" for k in RULES}
BINDINGS = {f"l2-protocol {h}" for h in HEADERS}
ACTIONS = {cmd for group in RULES.values() for cmd in group}


def signature():
    return hashlib.sha256(json.dumps([PLAN, QUERY], separators=(",", ":")).encode()).hexdigest()


def select(text):
    """Extract the tested global stanza and explicit bindings, never unrelated data."""
    scope = None
    result = []
    seen = set()
    indent = 0
    for line in text.splitlines():
        cmd = line.strip()
        if not cmd or cmd.startswith("!"):
            continue
        if line == "end":
            return "".join(x + "\n" for x in result)
        if cmd == line:
            scope = cmd
            indent = 0
            if cmd == ROOT:
                if cmd in seen:
                    raise CampaignError("Repeated L2 protocol scope")
                seen.add(cmd)
                result.append(cmd)
        elif scope == ROOT:
            depth = len(line) - len(line.lstrip())
            if cmd in HEADERS and (not indent or indent == depth) and cmd not in seen:
                seen.add(cmd)
                indent = depth
                result.append("   " + cmd)
            elif indent and depth > indent and cmd in ACTIONS:
                result.append("      " + cmd)
            else:
                raise CampaignError("Unrecognized L2 protocol setting")
        elif cmd.startswith("l2-protocol forwarding"):
            if (
                scope not in {f"interface {p}" for p in PORTS}
                or scope in seen
                or cmd not in BINDINGS
            ):
                raise CampaignError("Unexpected forwarding profile attachment")
            seen.add(scope)
            result.extend([scope, "   " + cmd])
    raise CampaignError("Incomplete running configuration")


def detail(cli):
    try:
        raw = cli.command(QUERY, "exec", retries=0)
    except StepError as error:
        if error.category != "cli_rejected":
            raise
        return {"status": "rejected"}
    # Restrict retained fields to the known legend, protocol names, ports,
    # synthetic profiles and action symbols. Drop unrecognized text.
    rows = []
    unknown = False
    for line in raw.splitlines():
        row = " ".join(line.split())
        if not row or row == QUERY or row.endswith("#" + QUERY):
            continue
        if re.fullmatch(r"[- ]+", row):
            continue
        if not re.fullmatch(
            r"(?:Tagging Types: T: tagged U: untagged|Actions: [FDT]: (?:forward|drop|trap)(?:[, ]+"
            r"[FDT]: (?:forward|drop|trap))*|(?:BFD RFC-7130|E-LMI|ISIS|LACP|LLDP|MACSEC|PAUSE|STP|PVST)"
            r"(?: (?:BFD RFC-7130|E-LMI|ISIS|LACP|LLDP|MACSEC|PAUSE|STP|PVST))*|"
            r"Interface Profile(?: T U){1,10}|(?:Et|Ethernet)[1-4] LAB[TUFD](?: [FDT-]){2,20})",
            row,
        ):
            unknown = True
            continue
        rows.append(row)
    return {"status": "partial" if unknown else ("rows" if rows else "empty"), "rows": rows}


def security(text, *, record_unknown=False):
    """Retain only fixed, keyless settings under their observed parent."""
    lines = []
    active = False
    allowed = {cmd for block in WAN.values() for cmd in block}
    allowed.update(
        {
            "eapol mac destination tx 0100.5e7f.1234 rx physical only",
            "eapol mac destination 0100.5e7f.1234 rx physical only",
            "eapol mac destination 02:00:00:00:00:12",
        }
    )
    for line in text.splitlines():
        cmd = line.strip()
        if not cmd or cmd.startswith("!"):
            continue
        if line == "end":
            return "".join(line + "\n" for line in lines)
        if cmd == line:
            active = cmd == SECURITY
            if active and lines:
                raise CampaignError("Duplicate MAC security section")
        if active:
            if cmd in allowed and re.fullmatch(r" {0,12}[^ \t].*", line):
                lines.append(line)
            elif record_unknown and cmd.lower().startswith("eapol "):
                # Only the two synthetic test addresses can leave the guest.
                # Keep changed punctuation and casing so a canonical spelling
                # is never guessed from the request.
                words = cmd.split()
                known = {
                    "eapol",
                    "destination",
                    "mac",
                    "address",
                    "tx",
                    "rx",
                    "physical",
                    "only",
                    "mac-address",
                    "multicast",
                    "unicast",
                }
                if len(words) > 12 or any(
                    w.lower() not in known
                    and not (
                        re.fullmatch(r"[0-9A-Fa-f.:-]{12,17}", w)
                        and re.sub("[.:-]", "", w).lower() in {"01005e7f1234", "020000000012"}
                    )
                    for w in words
                ):
                    raise CampaignError("Unrecognized EAPoL setting")
                lines.append(" " * min(12, len(line) - len(line.lstrip())) + " ".join(words))
            else:
                raise CampaignError("Unexpected MAC security setting")
    raise CampaignError("Incomplete MAC security readback")


def change(cli, block):
    if block != (ROOT,) and block not in PLAN.values() and block not in WAN.values():
        raise ValueError("Only fixed L2 forwarding trials are supported")
    cli.command("configure", "global", retries=0)
    prev = cli.hostname + "(config)#"
    outcomes = []
    security_prompt = None
    try:
        for cmd in block:
            if time.monotonic() >= cli.deadline:
                raise CampaignError("L2 forwarding change deadline exceeded")
            os.write(cli.pty.master, cmd.encode("ascii") + b"\n")
            prompt, output = cli.pty.wait_prompt(timeout=18)
            reason = cli_error_reason(output)
            if reason or any(line.lstrip().startswith("%") for line in output.splitlines()):
                outcomes.append(reason or "diagnostic")
                break
            if cmd in (ROOT, SECURITY, PROFILE) or cmd in HEADERS or cmd.startswith("interface "):
                if prompt == prev or not re.fullmatch(
                    re.escape(cli.hostname) + r"\(config-(?:l2|if|mac)[a-zA-Z0-9/-]*\)#", prompt
                ):
                    raise CampaignError("Unexpected L2 forwarding submode")
            elif prompt != prev:
                if block[:2] == (SECURITY, PROFILE) and prompt == security_prompt:
                    # Some commands entered at a profile prompt actually affect
                    # every interface. Record this separately and end the block.
                    outcomes.append("returned-to-parent")
                    break
                raise CampaignError("Unexpected L2 forwarding command scope")
            if cmd == SECURITY:
                security_prompt = prompt
            prev = prompt
            outcomes.append("prompt")
    finally:
        cli.command("end", "exec", retries=0)
    return outcomes


def run(cid, out):
    if not re.fullmatch("[0-9a-f]{64}", cid) or out.exists():
        raise ValueError("Expected a new isolated guest")
    verify_owned_container(cid)
    report = {
        "plan_sha256": signature(),
        "wan_sha256": hashlib.sha256(json.dumps(WAN, separators=(",", ":")).encode()).hexdigest(),
        "complete": False,
        "phases": {},
    }
    cli = CampaignCli(cid, time.monotonic() + 350)
    try:
        cli.command("terminal length 0", "exec", retries=0)

        def read():
            return select(cli.command("show running-config", "exec", retries=0))

        report["before"] = read()
        if report["before"]:
            raise CampaignError("Preexisting forwarding rules")
        for name, block in PLAN.items():
            item = report["phases"][name] = {"commands": block}
            item["outcomes"] = change(cli, block)
            for sample in ("first", "repeat"):
                time.sleep(1)
                item[sample] = {"config": read(), "detail": detail(cli)}
            if block[0] == ROOT and item["outcomes"][0] != "prompt":
                report["stopped_at_parent"] = True
                break
        # Retry only the unavailable parent after the switch has also
        # processed independent endpoint settings. Never guess the submode.
        report["wan"] = {}

        def read_security():
            try:
                return security(
                    cli.command("show running-config", "exec", retries=0), record_unknown=True
                )
            except CampaignError as exc:
                if str(exc) in {"Unrecognized EAPoL setting", "Unexpected MAC security setting"}:
                    return {
                        "unrecognized": True,
                        "section": "eapol" if "EAPoL" in str(exc) else "mac-security",
                    }
                raise

        if read_security():
            raise CampaignError("Preexisting MAC security configuration")
        for name, block in WAN.items():
            item = report["wan"][name] = {"commands": block}
            item["outcomes"] = change(cli, block)
            for sample in ("first", "repeat"):
                time.sleep(1)
                item[sample] = read_security()
        if report["phases"]["LABT"]["outcomes"] == ["unavailable_command"]:
            report["parent_retry"] = change(cli, (ROOT,))
            report["detail_retry"] = detail(cli)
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
