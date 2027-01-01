"""Measure learning on two independent Ethernet sources in an isolated cEOS guest."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.apis.probe import signature
from lab.eos.campaign.run import CampaignCli, CampaignError, StepError, verify_owned_container
from lab.eos.fdb import probe as fdb
from lab.eos.fdb.frames import COUNT

VLAN = "vlan 314"
PORT = "interface Ethernet2"
SECOND = "interface Ethernet3"
BUNDLE = "interface Port-Channel21"
LEARN = "mac address learning"
SWITCH = "switchport " + LEARN
OFF = "no " + SWITCH
PHASES = {
    "baseline": fdb.SETUP,
    "port": ((PORT, OFF),),
    "both": ((VLAN, "no " + LEARN),),
    "vlan": ((PORT, SWITCH),),
    "reset": ((VLAN, LEARN),),
    "other-port": ((SECOND, OFF),),
    "bundle": ((SECOND, "default " + SWITCH), (BUNDLE, OFF)),
    "restored": ((BUNDLE, "default " + SWITCH),),
}
# Whether a fresh source on Ethernet2 and Ethernet3 should be learned.
EXPECTED = {
    "baseline": (True, True),
    "port": (False, True),
    "both": (False, False),
    "vlan": (False, False),
    "reset": (True, True),
    "other-port": (True, False),
    "bundle": (True, True),
    "restored": (True, True),
}


def worker():
    # Reuse the existing guest's private-link checks without its main routine.
    common = fdb.WORKER.read_bytes().split(b'if __name__ == "__main__":')[0]
    return common + Path(__file__).with_name("frames.py").read_bytes()


def select(raw):
    """Keep only known lab commands. A changed scope or unexpected command is an error."""
    clean = []
    settings = {}
    owner = None
    for line in raw.splitlines():
        if not line.startswith(" "):
            owner = line
        if line.startswith(" ") and LEARN in line:
            expected = "no " + LEARN if owner == VLAN else OFF
            if (
                owner not in (PORT, SECOND, BUNDLE, VLAN)
                or owner in settings
                or line.strip() != expected
            ):
                raise CampaignError("Unexpected learning setting")
            settings[owner] = expected
            continue
        clean.append(line)
    result = fdb.project("\n".join(clean))
    if result["unexpected"]:
        raise CampaignError("Unexpected switching command")
    return [
        value
        for line in result["lines"]
        for value in ([line, "   " + settings[line]] if line in settings else [line])
    ]


def observe(raw, trial):
    found = []
    for port in (2, 3):
        mac = f"0200.aa00.{trial:02x}{port:02x}"
        rows = [line for line in raw.lower().splitlines() if mac in line]
        if not rows:
            found.append(False)
        elif len(rows) == 1 and re.search(
            rf"\b314\s+{re.escape(mac)}\s+dynamic\s+et(?:hernet)?{port}\b", rows[0]
        ):
            found.append(True)
        else:
            raise CampaignError("Unexpected lab MAC table record")
    return found


def measure(cid, code, trial):
    verify_owned_container(cid)
    result = subprocess.run(
        ["docker", "exec", "-i", cid, "python3", "-"],
        input=code + f"\nprint(json.dumps(sample({trial})))\n".encode("ascii"),
        capture_output=True,
        timeout=18,
        check=True,
    )
    data = json.loads(result.stdout)
    if not isinstance(data, dict) or set(data) != {"training", "replies", "unexpected"}:
        raise CampaignError("Invalid frame report")
    for row, size in ((data["training"], 2), (data["replies"][0], 4), (data["replies"][1], 4)):
        if (
            not isinstance(row, list)
            or len(row) != size
            or any(type(x) is not int or not 0 <= x <= COUNT for x in row)
        ):
            raise CampaignError("Invalid frame counter")
    if len(data["replies"]) != 2 or type(data["unexpected"]) is not int or data["unexpected"] < 0:
        raise CampaignError("Invalid frame report")
    return data


def apply(cli, path):
    cli.command("configure", "global", retries=0)
    try:
        mode = "vlan" if path[0] == VLAN else "interface"
        for line in path:
            cli.command(line, mode, retries=0)
        return True
    except StepError as exc:
        if exc.category != "cli_rejected":
            raise
        return False
    finally:
        cli.command("end", "exec", retries=0)


def counts(report):
    if (
        report["complete"] is not True
        or report["plan_sha256"] != signature(PHASES)
        or report["worker_sha256"] != hashlib.sha256(worker()).hexdigest()
        or list(report["phases"]) != list(PHASES)
    ):
        raise ValueError("Incomplete or unrelated learning trial")
    passed = 0
    for name, row in report["phases"].items():
        flags = EXPECTED[name]
        expected = [
            [COUNT if i == j or not learned else 0 for j in range(3)] + [0]
            for i, learned in enumerate(flags)
        ]
        configured = {
            "port": {PORT},
            "both": {PORT, VLAN},
            "vlan": {VLAN},
            "other-port": {SECOND},
            "bundle": {BUNDLE},
        }.get(name, set())
        lines = row["config"]
        actual = {lines[i - 1] for i, line in enumerate(lines) if LEARN in line}
        passed += (
            row["accepted"] == [True] * len(PHASES[name])
            and row["repeat"] is True
            and actual == configured
            and row["learned"] == list(flags)
            and row["frames"] == {"training": [COUNT, COUNT], "replies": expected, "unexpected": 0}
        )
    return passed, len(PHASES)


def run(cid, out):
    if not re.fullmatch("[0-9a-f]{64}", cid) or out.exists():
        raise ValueError("Expected immutable guest ID and fresh output")
    verify_owned_container(cid)
    code = worker()
    report = {
        "plan_sha256": signature(PHASES),
        "worker_sha256": hashlib.sha256(code).hexdigest(),
        "complete": False,
        "phases": {},
    }
    cli = CampaignCli(cid, time.monotonic() + 360)
    try:
        cli.command("terminal length 0", "exec", retries=0)

        def read():
            return select(cli.command("show running-config", "exec", retries=0))

        if read():
            raise CampaignError("Expected fresh guest")
        for trial, (name, changes) in enumerate(PHASES.items(), 1):
            row = {"accepted": []}
            report["phases"][name] = row
            for path in changes:
                if name == "baseline":
                    if fdb.apply(cli, path)[0] != "accepted":
                        raise CampaignError("Incomplete topology")
                    row["accepted"].append(True)
                else:
                    row["accepted"].append(apply(cli, path))
            time.sleep(70 if name == "baseline" else 2)
            row["config"] = read()
            row["frames"] = measure(cid, code, trial)
            row["learned"] = observe(
                cli.command("show mac address-table dynamic", "exec", retries=0), trial
            )
            row["repeat"] = read() == row["config"]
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
