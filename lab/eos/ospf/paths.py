"""Check the OSPFv2 path cap at every step in a disposable cEOS guest."""

import json
import re
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign.run import CampaignCli, CampaignError, StepError, verify_owned_container

PROCESSES = ("router ospf 27", "router ospf 28 vrf LAB27")
LIMITS = (2, 1, 4, 12, 16, 32, 64, 128)
VRF = "vrf instance LAB27"


def selected(text):
    """Keep only the two test processes, their IDs and path limits."""
    result = {}
    current = None
    for line in text.splitlines():
        if not line.strip():
            continue
        if not line[0].isspace():
            current = None
            if line in PROCESSES or line == VRF:
                if line in result:
                    raise ValueError("Duplicate OSPF scope")
                current = line
                result[line] = []
            elif line.startswith("router ospf "):
                raise ValueError("Unexpected OSPF process")
        elif current in PROCESSES:
            value = line.strip()
            if not value.startswith(("router-id", "maximum-paths", "no maximum-paths")):
                continue  # Skip unrelated settings added by the image.
            if not re.fullmatch(r"router-id 192\.0\.2\.2[78]|maximum-paths [1-9][0-9]{0,3}", value):
                raise ValueError("Unexpected OSPF setting")
            result[current].append(value)
            result[current].sort(key=lambda item: not item.startswith("router-id"))
    return result


def expected():
    states = {"initial": {}}
    for index, scope in enumerate(PROCESSES):
        fixed = {VRF: []} if index else {}
        for value in (*LIMITS, None):
            lines = [f"router-id 192.0.2.{27 + index}"]
            if value:
                lines.append(f"maximum-paths {value}")
            states[f"{index}-{value or 'reset'}"] = {**fixed, scope: lines}
        states[f"{index}-cleanup"] = {}
    return states


def counts(report):
    states = expected()
    rows = report["observations"]
    if report.get("complete") is not True or set(rows) != set(states):
        raise ValueError("Incomplete cEOS OSPF report")
    good = sum(
        rows[key] == {"outcome": "accepted", "first": value, "repeat": value}
        for key, value in states.items()
    )
    return good, len(states)


def collect(cli, report):
    def record(label, outcome="accepted"):
        row = report["observations"][label] = {"outcome": outcome}
        for key in ("first", "repeat"):
            time.sleep(0.5)
            row[key] = selected(cli.command("show running-config", "exec"))

    send = cli.command
    send("terminal length 0", "exec")
    # The CLI prompt can appear before the initial running configuration is available.
    time.sleep(12)
    record("initial")
    if any(report["observations"]["initial"][k] for k in ("first", "repeat")):
        raise CampaignError("Expected an unused guest")
    for i, scope in enumerate(PROCESSES):
        for limit in (*LIMITS, None):
            label = f"{i}-{limit or 'reset'}"
            report["step"] = label
            send("configure terminal", "global")
            if i and limit == LIMITS[0]:
                send(VRF, "vrf")
                send("exit", "global")
            send(scope, "ospf")
            if limit == LIMITS[0]:
                send(f"router-id 192.0.2.{27 + i}", "ospf")
            outcome = "accepted"
            try:
                send(f"maximum-paths {limit}" if limit else "no maximum-paths", "ospf")
            except StepError as error:
                if error.category != "cli_rejected":
                    raise
                outcome = "rejected"
            send("end", "exec")
            record(label, outcome)
        report["step"] = f"{i}-cleanup"
        send("configure terminal", "global")
        send("no " + scope, "global")
        if i:
            send("no " + VRF, "global")
        send("end", "exec")
        record(report["step"])
    report.pop("step")
    report["complete"] = True


def run(cid, out):
    if not re.fullmatch("[0-9a-f]{64}", cid) or out.exists():
        raise ValueError("Expected immutable guest ID and a new output path")
    verify_owned_container(cid)
    report = {"complete": False, "observations": {}}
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
    verified, total = run(sys.argv[1], Path(sys.argv[2]))
    print(f"OSPF checks {verified}/{total}")
