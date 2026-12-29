"""Exercise fixed EOS login and MOTD editor sessions inside one disposable guest."""

from __future__ import annotations

import hashlib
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
from lab.eos.cli_session import LICENSE_RE, PROMPT_RE, clean_text

KINDS = ("login", "motd")
LINES = {
    "login-a": ("ROSETTA LAB ACCESS", "", "  Approved sessions only.", "End of notice."),
    "login-b": ("Laboratory notice.", "An inline EOF is text.", "Laboratory notice."),
    "motd-a": ("ROSETTA LAB MESSAGE", "!", "hostname BANNER-ONLY", "end", "Return to lab."),
    "motd-b": ("Ethernet lab online.",),
}
PHASES = {
    "initial": ("login-a", "motd-a"),
    "replace-login": ("login-b",),
    "replace-motd": ("motd-b",),
    "restore": ("login-a", "motd-a"),
    "clear-login": ("login-off",),
    "clear-motd": ("motd-off",),
}


def commands(key):
    if key not in LINES and key not in {"login-off", "motd-off"}:
        raise ValueError("Unknown banner plan")
    header = "banner " + key.partition("-")[0]
    return (header, *LINES[key], "EOF") if key in LINES else ("no " + header,)


def signature():
    plan = {p: [commands(k) for k in steps] for p, steps in PHASES.items()}
    return hashlib.sha256(json.dumps(plan, separators=(",", ":")).encode()).hexdigest()


def project(text):
    """Keep only exact matches from the plan. Unfamiliar banner content stays private."""
    active = None
    body = []
    result = {}
    for raw in text.splitlines():
        if active is not None:
            if raw != "EOF":
                body.append(raw)
                continue
            result[active] = next(
                (
                    key
                    for key, value in LINES.items()
                    if key.startswith(active + "-") and tuple(body) == value
                ),
                "different",
            )
            active = None
        elif raw.startswith("banner "):
            active = raw[7:]
            if active not in KINDS or active in result:
                raise ValueError("Unexpected or repeated banner header")
            body = []
    if active is not None:
        raise ValueError("Truncated banner readback")
    return {kind: result.get(kind, "absent") for kind in KINDS}


def expected_states():
    """Return the expected sanitized state after each fixed phase."""
    state = {kind: "absent" for kind in KINDS}
    expected = {}
    for name, steps in PHASES.items():
        for key in steps:
            kind = key.partition("-")[0]
            state[kind] = key if key in LINES else "absent"
        expected[name] = dict(state)
    return expected


def verified(report):
    """Verify the complete fixed plan and both reads per phase, without raw text."""
    if not isinstance(report, dict) or set(report) - {"verified"} != {
        "plan_sha256",
        "preflight",
        "phases",
        "complete",
    }:
        return False
    if report.get("plan_sha256") != signature():
        return False
    if report.get("preflight") is not True or report.get("complete") is not True:
        return False
    phases = report.get("phases")
    if not isinstance(phases, dict) or list(phases) != list(PHASES):
        return False
    expected_by_phase = expected_states()
    for name, steps in PHASES.items():
        phase = phases[name]
        if not isinstance(phase, dict) or set(phase) != {"entered", "immediate", "repeat"}:
            return False
        if phase["entered"] != list(steps):
            return False
        expected = expected_by_phase[name]
        if phase["immediate"] != expected or phase["repeat"] != expected:
            return False
    return True


def wait_editor(master):
    deadline = time.monotonic() + 15
    data = bytearray()
    while time.monotonic() < deadline and len(data) < 4096:
        if not select.select([master], [], [], 0.5)[0]:
            continue
        chunk = os.read(master, 4096)
        if not chunk:
            break
        data.extend(chunk)
        text = clean_text(bytes(data))
        if LICENSE_RE.search(text) or PROMPT_RE.search(text) or re.search(r"(?m)^\s*%", text):
            break
        if re.search(r"Enter TEXT message\. Type 'EOF' on its (?:own )?line to end\.\s*$", text):
            return
    raise CampaignError("Expected the EOS banner editor")


def apply(cli, key):
    lines = commands(key)
    if len(lines) == 1:
        cli.command(lines[0], "global", retries=0)
        return
    fd = cli.pty.master
    os.write(fd, (lines[0] + "\n").encode("ascii"))
    wait_editor(fd)
    payload = ("\n".join(lines[1:]) + "\n").encode("ascii")
    if os.write(fd, payload) != len(payload):
        raise CampaignError("Incomplete banner input")
    prompt, response = cli.pty.wait_prompt(timeout=25)
    if prompt != cli.hostname + "(config)#" or re.search(r"(?m)^\s*%", response):
        raise CampaignError("Editor did not return cleanly to global configuration")


def run(cid, out):
    if not re.fullmatch(r"[0-9a-f]{64}", cid) or out.exists():
        raise ValueError("Expected immutable guest ID and new output file")
    verify_owned_container(cid)
    result = {
        "plan_sha256": signature(),
        "preflight": False,
        "phases": {},
        "complete": False,
        "verified": False,
    }
    cli = CampaignCli(cid, time.monotonic() + 360)
    try:
        cli.command("terminal length 0", "exec", retries=0)
        if set(project(cli.command("show running-config", "exec", retries=0)).values()) != {
            "absent"
        }:
            raise CampaignError("Expected a fresh guest with neither banner set")
        result["preflight"] = True
        for name, steps in PHASES.items():
            phase = {"entered": []}
            result["phases"][name] = phase
            cli.command("configure", "global", retries=0)
            for key in steps:
                apply(cli, key)
                phase["entered"].append(key)
            cli.command("end", "exec", retries=0)
            for when in ("immediate", "repeat"):
                time.sleep(3)
                phase[when] = project(cli.command("show running-config", "exec", retries=0))
        result["complete"] = True
    finally:
        cli.close()
        result["verified"] = verified(result)
        with out.open("x", encoding="ascii") as stream:
            json.dump(result, stream, indent=2)
            stream.write("\n")
    if not result["verified"]:
        raise CampaignError("EOS banner probe completed with mismatched sanitized readback")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(2)
    run(sys.argv[1], Path(sys.argv[2]))
