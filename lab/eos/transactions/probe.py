"""Bounded, sanitized cEOS probe for EOS named configuration sessions."""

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

from lab.eos.campaign.run import (  # noqa: E402
    CLI_ERROR_RE,
    CampaignCli,
    CampaignError,
    cli_error_reason,
    verify_owned_container,
)
from lab.eos.cli_session import LICENSE_RE  # noqa: E402

DESCRIPTIONS = {
    "Ethernet6": "LAB-SESSION-STAGED",
    "Ethernet7": "LAB-SESSION-NORMAL",
    "Ethernet6-commit": "LAB-SESSION-COMMITTED",
    "Ethernet6-stale": "LAB-SESSION-SNAPSHOT",
}
PLAN = {
    "session_command": "configure session LAB-CHECK description documentation-only",
    "abort": "configure session LAB-CHECK abort",
    "commit": "configure session LAB-COMMIT commit",
    "commit_stale": "configure session LAB-STALE commit",
}
COMMANDS = set(PLAN.values()) | {
    "configure session LAB-COMMIT",
    "configure session LAB-STALE",
    "terminal length 0",
    "show running-config interfaces Ethernet6",
    "show running-config interfaces Ethernet7",
    "end",
    "configure terminal",
    "interface Ethernet6",
    "interface Ethernet7",
    "description " + DESCRIPTIONS["Ethernet6"],
    "description " + DESCRIPTIONS["Ethernet7"],
    "description " + DESCRIPTIONS["Ethernet6-commit"],
    "description " + DESCRIPTIONS["Ethernet6-stale"],
    "no description",
}


def project(text: str) -> dict[str, str | None]:
    """Return only exact selected interface description states; discard all else."""
    result: dict[str, str | None] = {"Ethernet6": None, "Ethernet7": None}
    current: str | None = None
    for raw in text.splitlines():
        line = raw.strip()
        if raw in ("interface Ethernet6", "interface Ethernet7"):
            current = line.removeprefix("interface ")
            continue
        if not raw[:1].isspace():
            current = None
        if current and line.startswith("description "):
            if result[current] is not None:
                result[current] = "other"
                continue
            value = line.removeprefix("description ")
            result[current] = next(
                (name for name, description in DESCRIPTIONS.items() if description == value),
                "other",
            )
    return result


def signature() -> str:
    payload = json.dumps(
        {"plan": PLAN, "descriptions": DESCRIPTIONS, "allowed": sorted(COMMANDS)},
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode()).hexdigest()


def _send(cli: CampaignCli, command: str, prompt_kind: str = "exec") -> tuple[str, str, str]:
    """Keep raw responses in memory for the narrow interface selector only."""
    if command not in COMMANDS:
        raise ValueError("command is outside fixed probe plan")
    return _exchange(cli, command, prompt_kind)


def _exchange(cli: CampaignCli, command: str, prompt_kind: str) -> tuple[str, str, str]:
    """Send a command already checked against the calling experiment's fixed plan."""
    if prompt_kind not in {"exec", "config", "session"}:
        raise ValueError("unknown transaction prompt")
    if time.monotonic() >= cli.deadline:
        return "deadline_expired", "", ""
    os.write(cli.pty.master, command.encode("ascii") + b"\n")
    try:
        prompt, output = cli.pty.wait_prompt(
            timeout=min(25, max(1, int(cli.deadline - time.monotonic())))
        )
    except TimeoutError:
        return "prompt_timeout", "", ""
    digest = hashlib.sha256(output.encode("utf-8", "replace")).hexdigest()
    if LICENSE_RE.search(output):
        return "license_prompt", "", ""
    if CLI_ERROR_RE.search(output):
        return "cli_rejected_" + cli_error_reason(output), digest, output
    if prompt_kind == "exec":
        if prompt != cli.hostname + "#":
            return "unexpected_prompt", digest, output
    elif prompt_kind == "config":
        if not re.fullmatch(
            re.escape(cli.hostname) + r"\(config(?:-if-[A-Za-z0-9_.:-]+)?\)#", prompt
        ):
            return "unexpected_prompt", digest, output
    elif prompt_kind == "session":
        if not re.fullmatch(re.escape(cli.hostname) + r"\(config-s-[A-Za-z0-9_.:-]+\)#", prompt):
            return "unexpected_prompt", digest, output
    return "ok", digest, output


def _record(result: dict, stage: str, outcome: str, digest: str = "") -> bool:
    result["stages"][stage] = {"outcome": outcome, "output_sha256": digest or None}
    return outcome == "ok"


def _read(cli: CampaignCli, result: dict, stage: str) -> dict[str, str | None] | None:
    repetitions = []
    for repeat in ("first", "repeat"):
        state: dict[str, str | None] = {}
        for port in ("Ethernet6", "Ethernet7"):
            key = f"{stage}_{repeat}_{port}"
            code, digest, output = _send(cli, f"show running-config interfaces {port}", "exec")
            _record(result, key, code, digest)
            if code in {"unexpected_prompt", "prompt_timeout", "deadline_expired"}:
                raise CampaignError("EOS transaction probe lost its bounded CLI state")
            if code != "ok":
                return None
            projected = project(output)
            state[port] = projected[port]
            if output.splitlines().count(f"interface {port}") != 1:
                result["stages"][key]["outcome"] = "interface_missing"
                return None
        repetitions.append(state)
    stable = repetitions[0] == repetitions[1]
    result["observations"][stage] = {
        "first": repetitions[0],
        "repeat": repetitions[1],
        "stable": stable,
    }
    return repetitions[0] if stable else None


def run(cid: str, out: Path) -> None:
    if not re.fullmatch(r"[0-9a-f]{64}", cid) or out.exists():
        raise ValueError("Expected immutable owned guest ID and a new output file")
    verify_owned_container(cid)
    result = {
        "plan_sha256": signature(),
        "preflight": False,
        "stages": {},
        "observations": {},
        "complete": False,
    }
    cli = CampaignCli(cid, time.monotonic() + 300)
    try:
        # Preflight is a bounded selected read from a known fresh lab guest.
        code, digest, _ = _send(cli, "terminal length 0", "exec")
        if not _record(result, "paging_off", code, digest):
            return
        initial = _read(cli, result, "initial")
        if initial != {"Ethernet6": None, "Ethernet7": None}:
            result["stages"]["preflight_state"] = {"outcome": "not_clean", "output_sha256": None}
            return
        result["preflight"] = True

        def do(stage: str, command: str, kind: str = "exec") -> None:
            outcome, digest, _ = _send(cli, command, kind)
            if not _record(result, stage, outcome, digest):
                raise CampaignError("EOS transaction command failed")

        def observe(stage: str) -> None:
            if _read(cli, result, stage) is None:
                raise CampaignError("Missing or inconsistent session readback")

        def stage(name: str, opener: str, value: str) -> None:
            do(name + "_session_enter", opener, "session")
            do(name + "_stage_interface", "interface Ethernet6", "session")
            do(name + "_stage_description", "description " + DESCRIPTIONS[value], "session")
            do(name + "_leave", "end")

        stage("abort", PLAN["session_command"], "Ethernet6")
        observe("abort_before_abort")
        do("abort_named", PLAN["abort"])
        observe("after_abort")

        stage("commit", "configure session LAB-COMMIT", "Ethernet6-commit")
        observe("before_commit")
        do("commit_named", PLAN["commit"])
        observe("after_commit")

        # Only in this disposable guest, edit the second port after taking
        # the snapshot. Both the before and after states are observations.
        stage("stale", "configure session LAB-STALE", "Ethernet6-stale")
        do("normal_configure", "configure terminal", "config")
        do("normal_interface", "interface Ethernet7", "config")
        do("normal_description", "description " + DESCRIPTIONS["Ethernet7"], "config")
        do("normal_leave", "end")
        observe("stale_before_commit")
        do("stale_commit", PLAN["commit_stale"])
        observe("stale_after_commit")

        do("cleanup_configure", "configure terminal", "config")
        for port in ("Ethernet6", "Ethernet7"):
            do("cleanup_interface_" + port, "interface " + port, "config")
            do("cleanup_description_" + port, "no description", "config")
        do("cleanup_leave", "end")
        observe("cleanup_readback")
        result["complete"] = result["observations"]["cleanup_readback"]["first"] == initial
    finally:
        cli.close()
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("x", encoding="ascii") as stream:
            json.dump(result, stream, indent=2)
            stream.write("\n")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(2)
    path = Path(sys.argv[2])
    run(sys.argv[1], path)
    if not json.loads(path.read_text())["complete"]:
        raise SystemExit(1)
