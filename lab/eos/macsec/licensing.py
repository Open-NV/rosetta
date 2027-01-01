"""Collect only EOS licensing help keywords and a keyless entropy-setting readback."""

import json
import os
import re
import select
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign.run import CampaignCli, CampaignError, verify_owned_container

HELP = {
    "exec": ("license", "show license", "show mac security"),
    "global": ("license", "license import"),
    "mac": ("license", "no", "default"),
    "management": ("entropy", "entropy source"),
}
KEYWORDS = frozenset(
    "license import update files status hardware source profile interface counters sak participants <cr> WORD URL".split()
)
CONTEXTS = {"mac": "mac security", "management": "management security"}
ENTROPY = "entropy source hardware"


def project(text):
    """Never retain free text, device identities, file names, keys or license values."""
    words = set()
    for line in text.replace("\r", "").splitlines():
        if line[:1].isspace() and line.strip():
            word = line.split()[0]
            if word in KEYWORDS:
                words.add(word)
    if words:
        return sorted(words)
    if re.search(r"(?mi)^\s*%", text):
        return ["diagnostic"]
    return []


def options(cli, scope, cmd, prompt):
    if cmd not in HELP[scope]:
        raise ValueError("Unexpected completion")
    fd = cli.pty.master
    # The question mark requests completion. Clear the input before returning.
    os.write(fd, (cmd + " ?").encode("ascii"))
    buf = bytearray()
    end = time.monotonic() + 5
    while time.monotonic() < end and len(buf) < 65536:
        ready, _, _ = select.select([fd], [], [], 0.5 if buf else 2)
        if not ready:
            break
        part = os.read(fd, 8192)
        if not part:
            break
        buf.extend(part)
    os.write(fd, b"\x15\n")
    returned, _ = cli.pty.wait_prompt(12)
    if returned != prompt or not buf or len(buf) >= 65536:
        raise CampaignError("Missing or truncated completion")
    return project(buf.decode("ascii", "replace"))


def entropy_state(text):
    active = False
    found = False
    for line in text.splitlines():
        if line and not line[0].isspace():
            active = line == "management security"
        if active and line.strip().startswith(("entropy ", "no entropy ")):
            if found or line.strip() != ENTROPY:
                raise CampaignError("Unexpected entropy readback")
            found = True
    return found


def scope_command(cli, scope, cmd):
    if cmd != CONTEXTS[scope] and not (scope == "management" and cmd == ENTROPY):
        raise ValueError("Unexpected switch setting")
    os.write(cli.pty.master, cmd.encode("ascii") + b"\n")
    prompt, raw = cli.pty.wait_prompt(20)
    if re.search(r"(?m)^\s*%", raw):
        return None
    stem = "mac" if scope == "mac" else "mgmt"
    if not re.fullmatch(
        re.escape(cli.hostname) + r"\(config-" + stem + r"[a-zA-Z0-9-]*\)#", prompt
    ):
        raise CampaignError("Unexpected security prompt")
    return prompt


def collect(cli, report):
    cli.command("terminal length 0", "exec")
    time.sleep(12)

    def read():
        return entropy_state(cli.command("show running-config", "exec"))

    report["before"] = read()
    if report["before"]:
        raise CampaignError("Expected unused guest")

    def record(scope, prompt):
        report["help"][scope] = {
            cmd: [options(cli, scope, cmd, prompt) for _ in range(2)] for cmd in HELP[scope]
        }

    record("exec", cli.hostname + "#")
    cli.command("configure terminal", "global")
    record("global", cli.hostname + "(config)#")
    cli.command("end", "exec")
    for scope, cmd in CONTEXTS.items():
        cli.command("configure terminal", "global")
        prompt = scope_command(cli, scope, cmd)
        if prompt is None:
            report["help"][scope] = {}
        else:
            record(scope, prompt)
            if scope == "management":
                report["entropy_command"] = (
                    "prompt" if scope_command(cli, scope, ENTROPY) else "diagnostic"
                )
        cli.command("end", "exec")
    for _ in range(2):
        time.sleep(1)
        report["after"].append(read())
    report["complete"] = True


def counts(report):
    if (
        report.get("complete") is not True
        or report["before"] is not False
        or set(report["help"]) != set(HELP)
    ):
        raise ValueError("Incomplete EOS licensing report")
    passed = 0
    for scope, checks in HELP.items():
        rows = report["help"][scope]
        if (rows or scope not in CONTEXTS) and set(rows) != set(checks):
            raise ValueError("Unexpected command list")
        for cmd, pair in rows.items():
            first, second = pair
            if any(
                type(sample) is not list
                or sample != sorted(set(sample))
                or not set(sample) <= KEYWORDS | {"diagnostic"}
                for sample in pair
            ):
                raise ValueError("Unexpected help keywords")
            passed += int(first == second and bool(first) and "diagnostic" not in first)
    after = report["after"]
    if len(after) != 2 or not all(type(v) is bool for v in after):
        raise ValueError("Incomplete entropy comparison")
    passed += int(report.get("entropy_command") == "prompt" and all(after))
    return passed, 1 + sum(map(len, HELP.values()))


def run(cid, out):
    if not re.fullmatch("[0-9a-f]{64}", cid) or out.exists():
        raise ValueError("Expected immutable guest ID and a new output path")
    verify_owned_container(cid)
    report = {"complete": False, "help": {}, "after": []}
    cli = CampaignCli(cid, time.monotonic() + 300)
    try:
        collect(cli, report)
    finally:
        cli.close()
        with out.open("x", encoding="ascii") as handle:
            handle.write(json.dumps(report, indent=2) + "\n")
    return counts(report)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(2)
    print("Repeated nonempty help or matched setting", run(sys.argv[1], Path(sys.argv[2])))
