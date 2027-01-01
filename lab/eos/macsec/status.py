"""Check a detached keyless MACsec profile against switch-level status in cEOS."""

import json
import re
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign.run import CampaignCli, CampaignError, StepError, verify_owned_container
from lab.eos.macsec import probe

FIELDS = {
    "Active Profiles": r"0|[1-9][0-9]{0,5}",
    "Secured Interfaces": r"0|[1-9][0-9]{0,5}",
    "Data Delay Protection": "Yes|No|Enabled|Disabled",
    "FIPS Mode": "Yes|No|Enabled|Disabled",
    "License": "Enabled|Disabled|Not Required|Not Applicable|Unlicensed|Licensed",
}
STAGES = ("initial", "detached", "removed")
EXPECTED = "mac security\n profile LAB\n  mka key-server priority 32\n"


def select(text):
    """Extract fixed labels only. Omit unrecognized values, even in ambiguous output."""
    rows = {}
    for line in text.splitlines():
        key, sep, value = line.strip().partition(":")
        key = key.strip()
        if not sep or key not in FIELDS:
            continue
        if key in rows:
            raise ValueError("Duplicate MACsec field")
        value = value.strip()
        rows[key] = value if re.fullmatch(FIELDS[key], value, re.I | re.ASCII) else "unknown"
    return rows


def sample(cli):
    config = probe.select(cli.command("show running-config", "exec"))
    try:
        status = select(cli.command("show mac security status", "exec", retries=0))
    except StepError as exc:
        if exc.category != "cli_rejected":
            raise
        status = {}
    return {"configuration": config, "status": status}


def counts(report):
    rows = report["observations"]
    if report.get("complete") is not True or set(rows) != set(STAGES):
        raise ValueError("Missing status observation")
    if "startup" in report:
        elapsed = 0
        if len(report["startup"]) != 7:
            raise ValueError("Missing startup samples")
        for row in report["startup"]:
            if row["configuration"] != "" or not row["seconds"] > elapsed:
                raise ValueError("Unexpected startup state")
            elapsed = row["seconds"]
    passed = 0
    for stage, pair in rows.items():
        first, second = pair
        expected = EXPECTED if stage == "detached" else ""
        passed += int(first["configuration"] == second["configuration"] == expected)
        state = first["status"]
        # No port was attached. The number of active profiles is an observation.
        passed += int(
            state == second["status"]
            and state.get("Secured Interfaces") == "0"
            and set(FIELDS) == set(state)
            and all(re.fullmatch(FIELDS[k], state[k], re.I | re.ASCII) for k in FIELDS)
        )
    return passed, 2 * len(STAGES)


def collect(cli, report):
    cli.command("terminal length 0", "exec")
    start = time.monotonic()
    time.sleep(12)
    # Sample the untouched guest before making the first profile change.
    report["startup"] = []
    for index in range(7):
        if index:
            time.sleep(5)
        row = sample(cli)
        if row["configuration"]:
            raise CampaignError("Expected unused guest")
        report["startup"].append({"seconds": round(time.monotonic() - start, 2), **row})
    for stage in STAGES:
        if stage != "initial":
            plan = probe.PLAN["base" if stage == "detached" else "remove"]
            if probe.configure(cli, plan) != ["prompt"] * len(plan):
                raise CampaignError("MACsec profile change failed")
        pair = report["observations"][stage] = []
        for _ in range(2):
            time.sleep(1)
            pair.append(sample(cli))
        if stage == "initial" and any(row["configuration"] for row in pair):
            raise CampaignError("Expected unused guest")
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
    print("Config and status comparisons", run(sys.argv[1], Path(sys.argv[2])))
