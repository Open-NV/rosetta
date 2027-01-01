"""Read cooling policy transitions on a disposable cEOS guest without physical sensors."""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from lab.eos.campaign.run import (
    CLI_REASONS,
    CampaignCli,
    CampaignError,
    StepError,
    verify_owned_container,
)

# No user commands, physical connections, fan hardware or alarm injection.
# Check each reset immediately after setting a nondefault value.
CONTROLS = {
    "overheat": ("environment overheat action", "ignore", "shutdown"),
    "insufficient-fans": ("environment insufficient-fans action", "ignore", "shutdown"),
    "fan-speed": ("environment fan-speed", "override 100", "auto"),
}


def plan():
    for key, (prefix, override, normal) in CONTROLS.items():
        for label, reset in (
            ("explicit", prefix + " " + normal),
            ("no", "no " + prefix),
            ("default", "default " + prefix),
        ):
            yield key + "-" + label + "-set", prefix + " " + override, True
            yield key + "-" + label + "-restore", reset, False


def select(text):
    """Return only exact nondefault commands. A truncated read cannot prove absence."""
    lines = text.strip().splitlines()
    if not lines or lines[-1] != "end" or lines.count("end") != 1 or "!" not in lines:
        raise CampaignError("Incomplete EOS configuration")
    selected = []
    for line in lines:
        if line.startswith(("banner ", "!! banner ", "!!banner ")):
            raise CampaignError("Unexpected banner in isolated guest")
        if line.startswith(("environment ", "no environment ", "default environment ")):
            if (
                line not in {command for _, command, enabled in plan() if enabled}
                or line in selected
            ):
                raise CampaignError("Unexpected environment readback")
            selected.append(line)
    return sorted(selected)


def read_pair(cli):
    return [select(cli.command("show running-config", "exec")) for _ in range(2)]


def collect(cli, result):
    cli.command("terminal length 0", "exec")
    time.sleep(10)
    result["before"] = read_pair(cli)
    if result["before"] != [[], []]:
        raise CampaignError("Expected default cooling settings")
    for case, command, _ in plan():
        cli.command("configure terminal", "global")
        try:
            response = cli.command(command, "global", retries=0)
            status = "diagnostic" if re.search(r"(?m)^\s*%", response) else "prompt"
        except StepError as exc:
            if exc.category != "cli_rejected":
                raise
            status = exc.reason or "error"
        cli.command("end", "exec")
        result["steps"].append({"id": case, "status": status, "reads": read_pair(cli)})
    result["complete"] = True


def outcomes(report):
    if (
        not isinstance(report, dict)
        or set(report) != {"before", "steps", "complete"}
        or report["complete"] is not True
        or report["before"] != [[], []]
        or not isinstance(report["steps"], list)
        or len(report["steps"]) != len(list(plan()))
    ):
        raise ValueError("Incomplete cEOS cooling probe")
    allowed = {command for _, command, enabled in plan() if enabled}
    labels = {}
    previous = report["before"]
    for (case, command, enabled), row in zip(plan(), report["steps"], strict=True):
        if (
            not isinstance(row, dict)
            or set(row) != {"id", "status", "reads"}
            or row["id"] != case
            or row["status"] not in ("prompt", "diagnostic", *CLI_REASONS.values())
        ):
            raise ValueError("Invalid cooling probe step")
        reads = row["reads"]
        if (
            not isinstance(reads, list)
            or len(reads) != 2
            or any(
                not isinstance(sample, list)
                or any(not isinstance(line, str) or line not in allowed for line in sample)
                or sorted(set(sample)) != sample
                for sample in reads
            )
        ):
            raise ValueError("Unexpected cooling selection")
        if row["status"] != "prompt":
            label = row["status"]
        elif reads[0] != reads[1]:
            label = "unstable"
        elif reads[0] != ([command] if enabled else []):
            label = "mismatch"
        elif enabled:
            label = "set" if previous == [[], []] else "baseline-changed"
        else:
            paired = case.removesuffix("-restore") + "-set"
            label = "restored" if labels[paired] == "set" else "unproven-reset"
        labels[case] = label
        previous = reads
    return labels


def counts(report):
    labels = outcomes(report)
    return sum(value in {"set", "restored"} for value in labels.values()), len(labels)


def run(cid, out):
    if not re.fullmatch("[0-9a-f]{64}", cid) or out.exists():
        raise ValueError("Expected one owned guest and a new report")
    verify_owned_container(cid)
    report = {"complete": False, "steps": []}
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
    print("Cooling transitions", run(sys.argv[1], Path(sys.argv[2])))
