"""Fixed cEOS telemetry trial. Copy no device output, secrets or client payloads."""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import select
import subprocess
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.apis.probe import status
from lab.eos.campaign.run import CampaignCli, CampaignError, verify_owned_container

API = "management api gnmi"
TRANSPORT = "transport grpc LABSTREAM"
PROVIDER = "provider eos-native"
INTF = "interface Loopback110"
FILES = "management file-systems"
PACKAGE = "management package"
INITIAL = "description ROSETTA-INITIAL"
CHANGED = "description ROSETTA-CHANGED"
USER = "rosetta-stream"
CLIENT = "/rosetta-subscribe"
STEPS = {
    "initial": ((INTF, INITIAL), (API, TRANSPORT, "port 16030")),
    "provider": ((API, PROVIDER),),
    "changed": ((INTF, CHANGED),),
    "restored": ((INTF, INITIAL),),
    "files": ((FILES, "nfs crash:"),),
}
PATHS = {block[:i] for phase in STEPS.values() for block in phase for i in range(1, len(block) + 1)}
HELP = {
    FILES: ("nfs", "nfs crash:"),
    PACKAGE: ("repository", "repository LAB-EXT", "repository LAB-EXT type"),
}
WORDS = {
    "<cr>",
    "file:",
    "flash:",
    "crash:",
    "url",
    "yum",
    "description",
    "type",
    "WORD",
    "PATH",
    "DIRECTORY",
    "NAME",
    "URL",
    "repository",
    "location",
    "server",
    "mount",
    "vrf",
    "local",
}
EVENTS = {
    "initial",
    "changed",
    "restored",
    "repeated",
    "invalid-sync",
    "invalid-update",
    "different-value",
    "different-sample",
    "different-path",
    "different-baseline",
    "out-of-order",
    "Unavailable",
    "Unimplemented",
    "InvalidArgument",
    "Unauthenticated",
    "PermissionDenied",
    "DeadlineExceeded",
    "Unknown",
    "FailedPrecondition",
    "NotFound",
    "Internal",
    "Aborted",
    "ResourceExhausted",
    "client-error",
    "input-error",
    "Canceled",
    "DataLoss",
    "OutOfRange",
    "AlreadyExists",
}


def signature():
    return hashlib.sha256(json.dumps(STEPS, separators=(",", ":")).encode("ascii")).hexdigest()


def project(text, paths=PATHS):
    """Accept only complete, properly nested, allowlisted running configuration lines."""
    roots = {p[0] for p in paths}
    seen, chain = [], []
    banner = end = False
    unrecognized = 0
    for raw in text.splitlines():
        line = raw.strip()
        if banner:
            banner = raw != "EOF"
            continue
        if end and line:
            raise ValueError("data after end")
        if raw.startswith("banner "):
            banner = True
            chain.clear()
        elif raw == "end":
            end = True
        elif not line or line.startswith("!"):
            continue
        else:
            depth = len(raw) - len(raw.lstrip(" "))
            while chain and chain[-1][0] >= depth:
                chain.pop()
            if depth and not chain:
                continue
            chain.append((depth, line))
            if chain[0][1] not in roots:
                continue
            path = tuple(c[1] for c in chain)
            if path not in paths or depth != 3 * (len(path) - 1):
                unrecognized += 1
                continue
            if path in seen:
                raise ValueError("duplicate selection")
            seen.append(path)
    if not end or banner:
        raise ValueError("incomplete read")
    return {"paths": [list(p) for p in seen], "other": unrecognized}


def checked_lines(read, paths=PATHS):
    lines, stack = [], []
    seen = set()
    for raw in read["paths"]:
        path = tuple(raw)
        if path not in paths or path in seen or tuple(stack[: len(path) - 1]) != path[:-1]:
            raise ValueError("missing scope, unknown or duplicate selection")
        seen.add(path)
        stack = list(path)
        lines.append("   " * (len(path) - 1) + path[-1] + "\n")
    return "".join(lines)


def snapshot(cli):
    view = project(cli.command("show running-config", "exec", retries=0))
    checked_lines(view)
    view["service"] = status(cli.command("show management api gnmi", "exec", retries=0))
    return view


def send(cli, line):
    if time.monotonic() >= cli.deadline:
        raise CampaignError("deadline")
    os.write(cli.pty.master, line.encode("ascii") + b"\n")
    prompt, response = cli.pty.wait_prompt(timeout=25)
    diag = any(s.lstrip().startswith("%") for s in response.splitlines())
    return prompt, diag


def enter(cli, command, before):
    prompt, diag = send(cli, command)
    if diag:
        return None
    if prompt == before or not re.fullmatch(
        re.escape(cli.hostname) + r"\(config-[A-Za-z0-9_.:-]+\)#", prompt
    ):
        raise CampaignError("unexpected configuration scope")
    return prompt


def apply(cli, block):
    if not any(block in p for p in STEPS.values()):
        raise ValueError("unrecognized step")
    cli.command("configure", "global", retries=0)
    parent = cli.hostname + "(config)#"
    try:
        for index, line in enumerate(block[:-1]):
            parent = enter(cli, line, parent)
            if not parent:
                return ["diagnostic", index]
        prompt, diag = send(cli, block[-1])
        if prompt != parent:
            raise CampaignError("unexpected leaf context")
        return ["diagnostic" if diag else "prompt", len(block) - 1]
    finally:
        cli.command("end", "exec", retries=0)


def help_keywords(cli, section):
    cli.command("configure", "global", retries=0)
    try:
        prompt = enter(cli, section, cli.hostname + "(config)#")
        if not prompt:
            return {"mode": "diagnostic"}
        return keywords(cli, prompt, HELP[section], WORDS)
    finally:
        cli.command("end", "exec", retries=0)


def keywords(cli, prompt, prefixes, words):
    result = {}
    for prefix in prefixes:
        fd = cli.pty.master
        os.write(fd, (prefix + " ?" if prefix else "?").encode("ascii"))
        buf = bytearray()
        until = time.monotonic() + 5
        while time.monotonic() < until and len(buf) < 65536:
            if not select.select([fd], [], [], 0.6 if buf else 2)[0]:
                break
            buf.extend(os.read(fd, 8192))
        os.write(fd, b"\x15\n")
        if cli.pty.wait_prompt(10)[0] != prompt:
            raise CampaignError("scope changed while checking options")
        lines = buf.decode("ascii", "replace").replace("\r", "").splitlines()
        result[prefix] = sorted(
            {s.split()[0] for s in lines if s[:1].isspace() and s.split()} & words
        )
    return result


def account(cli, secret=None):
    cli.command("configure", "global", retries=0)
    try:
        line = "no username " + USER
        if secret is not None:
            if not re.fullmatch("[0-9a-f]{48}", secret):
                raise ValueError("invalid ephemeral input")
            line = f"username {USER} privilege 1 role network-operator secret 0 {secret}"
        prompt, diag = send(cli, line)
        if prompt != cli.hostname + "(config)#" or diag:
            raise CampaignError("temporary account failed")
    finally:
        cli.command("end", "exec", retries=0)


def phase(cli, report, key):
    record = {"steps": [apply(cli, p) for p in STEPS[key]]}
    report["phases"][key] = record
    time.sleep(2)
    record["first"] = snapshot(cli)
    time.sleep(2)
    record["second"] = snapshot(cli)
    return all(s[0] == "prompt" for s in record["steps"])


def subscribe(cid, secret, branch, mode, cli, report):
    """Keep the same stream open across both changes. Do not log RPC errors."""
    events = []
    report["streams"].append({"branch": branch, "mode": mode, "events": events})
    with subprocess.Popen(
        ["docker", "exec", "-i", "--user", "65534:65534", cid, CLIENT, branch, mode],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        bufsize=0,
    ) as client:
        try:
            client.stdin.write((secret + "\n").encode("ascii"))
            client.stdin.close()
            while len(events) < 3:
                if not select.select([client.stdout], [], [], 95)[0]:
                    events.append("timeout")
                    break
                text = client.stdout.readline(48).decode("ascii", "replace").strip()
                event = text if text in EVENTS else "unrecognized"
                events.append(event)
                if mode == "change" and event == "initial":
                    if not phase(cli, report, "changed"):
                        break
                elif mode == "change" and event == "changed":
                    if not phase(cli, report, "restored"):
                        break
                elif mode == "sample" and event == "initial":
                    continue
                else:
                    break
            if events[-1] in {"repeated", "restored"} and client.wait(timeout=10) != 0:
                raise CampaignError("subscriber failed after final event")
        finally:
            if client.poll() is None:
                client.kill()
                client.wait(timeout=10)
    return events


def run(cid, out, binary):
    if not re.fullmatch("[a-f0-9]{64}", cid) or out.exists():
        raise ValueError("need an immutable container ID and a fresh result path")
    verify_owned_container(cid)
    report = {"plan_sha256": signature(), "phases": {}, "streams": [], "complete": False}
    cli = CampaignCli(cid, time.monotonic() + 450)
    try:
        cli.command("terminal length 0", "exec", retries=0)
        source = cli.command("show running-config", "exec", retries=0)
        start = project(source)
        if start["paths"] or start["other"] or USER in source or PACKAGE in source:
            raise CampaignError("existing configuration")
        report["baseline"] = start
        report["help"] = {section: help_keywords(cli, section) for section in HELP}
        phase(cli, report, "files")
        if not phase(cli, report, "initial"):
            raise CampaignError("initial telemetry settings rejected")
        phase(cli, report, "provider")
        subprocess.run(
            ["docker", "cp", str(binary), cid + ":" + CLIENT],
            check=True,
            capture_output=True,
            timeout=30,
        )
        secret = secrets.token_hex(24)
        account(cli, secret)
        try:
            time.sleep(5)
            for branch in ("state", "config"):
                events = subscribe(cid, secret, branch, "change", cli, report)
                if "changed" in report["phases"] and "restored" not in report["phases"]:
                    phase(cli, report, "restored")
                if events == ["initial", "changed", "restored"]:
                    subscribe(cid, secret, branch, "sample", cli, report)
                    break
                if "initial" in events or events[0] in {
                    "PermissionDenied",
                    "Unauthenticated",
                    "unrecognized",
                }:
                    break
        finally:
            account(cli)
            report["account_removed"] = USER not in cli.command(
                "show running-config", "exec", retries=0
            )
        report["complete"] = report["account_removed"]
    finally:
        cli.close()
        with out.open("x", encoding="ascii") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(2)
    try:
        run(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]))
    except Exception as exc:
        raise SystemExit("Telemetry trial incomplete: " + type(exc).__name__) from None
