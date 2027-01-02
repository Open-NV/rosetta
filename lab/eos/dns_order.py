"""Replay ordered DNS lookups and host overrides on a disposable, isolated cEOS."""

from __future__ import annotations

import hashlib
import json
import re
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from lab.eos.campaign.run import CampaignCli, CampaignError, StepError, verify_owned_container

FIRST = "ip domain-list z.lab.invalid"
SECOND = "ip domain-list a.lab.invalid"
SRC = "ip domain lookup source-interface Loopback51"
V4 = "ip host resolver.lab.invalid 192.0.2.52 192.0.2.51"
V6 = "ipv6 host resolver6.lab.invalid 2001:db8::52 2001:db8::51"
PHASES = {
    "ordered": (FIRST, SECOND),
    "selected": (SRC, V4, V6),
    "withdraw-first": ("no " + FIRST,),
    "append-first": (FIRST,),
    "clear": (
        "no " + SECOND,
        "no " + FIRST,
        "no ip domain lookup source-interface",
        "no ip host resolver.lab.invalid",
        "no ipv6 host resolver6.lab.invalid",
    ),
}
EXPECTED = {
    "ordered": [FIRST, SECOND],
    "selected": [FIRST, SECOND, SRC, V4, V6],
    "withdraw-first": [SECOND, SRC, V4, V6],
    "append-first": [SECOND, FIRST, SRC, V4, V6],
    "clear": [],
}
ALLOWED = {
    FIRST,
    SECOND,
    SRC,
    V4,
    V6,
    "ip domain lookup vrf default source-interface Loopback51",
    "ip host resolver.lab.invalid 192.0.2.51 192.0.2.52",
    "ipv6 host resolver6.lab.invalid 2001:db8::51 2001:db8::52",
    *(f"ip host resolver.lab.invalid 192.0.2.{n}" for n in (51, 52)),
    *(f"ipv6 host resolver6.lab.invalid 2001:db8::{n}" for n in (51, 52)),
}
PLAN = hashlib.sha256(json.dumps(PHASES).encode()).hexdigest()


def select(text):
    """Return only selected global lines and a count of unrecognized DNS settings."""
    selected = []
    unknown = 0
    ended = banner = False
    for raw in text.splitlines():
        if banner:
            banner = raw != "EOF"
        elif ended and raw.strip():
            raise CampaignError("Data after configuration")
        elif raw.startswith("banner "):
            banner = True
        elif raw == "end":
            ended = True
        elif raw in ALLOWED:
            selected.append(raw)
        elif raw.startswith(("ip domain-list", "ip domain lookup", "ip host ", "ipv6 host ")):
            unknown += 1
    if not ended or banner or len(set(selected)) != len(selected):
        raise CampaignError("Incomplete DNS snapshot or duplicate settings")
    return {"selected": selected, "unknown": unknown}


def counts(report):
    if (
        set(report) != {"plan", "baseline", "phases"}
        or report["plan"] != PLAN
        or report["baseline"] != {"selected": [], "unknown": 0}
        or list(report["phases"]) != list(PHASES)
    ):
        raise ValueError("Invalid DNS experiment")
    passed = 0
    for key, cmds in PHASES.items():
        row = report["phases"][key]
        if set(row) != {"commands", "first", "repeat"} or len(row["commands"]) != len(cmds):
            raise ValueError("Incomplete DNS phase")
        if not isinstance(row["commands"], list) or not set(row["commands"]) <= {
            "accepted",
            "rejected",
        }:
            raise ValueError("Invalid DNS command response")
        ok = "rejected" not in row["commands"]
        for name in ("first", "repeat"):
            snap = row[name]
            if (
                set(snap) != {"selected", "unknown"}
                or type(snap["unknown"]) is not int
                or snap["unknown"] < 0
                or not isinstance(snap["selected"], list)
            ):
                raise ValueError("Unrecognized DNS data")
            values = snap["selected"]
            if set(values) - ALLOWED or len(values) != len(set(values)):
                raise ValueError("Unexpected DNS setting")
            want = EXPECTED[key]
            ok &= (
                not snap["unknown"]
                and set(values) == set(want)
                and [v for v in values if v in {FIRST, SECOND}]
                == [v for v in want if v in {FIRST, SECOND}]
            )
        passed += int(ok)
    return passed, len(PHASES)


def run(cid, out):
    if not re.fullmatch(r"[0-9a-f]{64}", cid) or out.exists():
        raise ValueError("Expected an owned guest and fresh output")
    verify_owned_container(cid)
    cli = CampaignCli(cid, time.monotonic() + 330)
    try:
        cli.command("terminal length 0", "exec", retries=0)

        def read():
            return select(cli.command("show running-config", "exec", retries=0))

        report = {"plan": PLAN, "baseline": read(), "phases": {}}
        if report["baseline"] != {"selected": [], "unknown": 0}:
            raise CampaignError("DNS test requires a clean guest")
        for name, commands in PHASES.items():
            row = {"commands": []}
            cli.command("configure", "global", retries=0)
            for command in commands:
                try:
                    cli.command(command, "global", retries=0)
                except StepError as exc:
                    if exc.category != "cli_rejected":
                        raise
                    row["commands"].append("rejected")
                else:
                    row["commands"].append("accepted")
            cli.command("end", "exec", retries=0)
            for key in ("first", "repeat"):
                time.sleep(1)
                row[key] = read()
            report["phases"][name] = row
        counts(report)
        with out.open("x", encoding="ascii") as stream:
            stream.write(json.dumps(report, indent=2) + "\n")
    finally:
        cli.close()


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]))
