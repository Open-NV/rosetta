"""Measure errdisable recovery on one translated access port with two control ports."""

from __future__ import annotations

import hashlib
import json
import re
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.apis.probe import signature
from lab.eos.campaign.run import CampaignCli, CampaignError, StepError, verify_owned_container
from lab.eos.stp_live import probe

CAUSE = "errdisable recovery cause bpduguard"
INTERVAL = "errdisable recovery interval"
OVERRIDE = CAUSE + " interval"
FILTERING = "spanning-tree bpdufilter"
PER_PORT = FILTERING + " enable"
TIMER = INTERVAL + " 30"
SLOW = INTERVAL + " 90"
FAST = OVERRIDE + " 30"
BOUNDARIES = (29, 30, 86400, 86401)
PHASES = {
    "timer-only": ((SLOW,), (FAST,)),
    "cause-specific": ((CAUSE,),),
    "shared": (("no " + OVERRIDE,), (TIMER,)),
    "interface-filter": (
        ("no " + CAUSE,),
        ("no " + INTERVAL,),
        (probe.PORT, PER_PORT),
    ),
    "edge-filter": ((probe.PORT, "no " + FILTERING), (probe.FILTER,)),
    "filter-removed": (("no " + probe.FILTER,),),
}
GLOBAL_LINES = {SLOW, TIMER, FAST, CAUSE, *(OVERRIDE + " " + str(i) for i in BOUNDARIES)}
PLAN = signature([probe.SETUP, BOUNDARIES, PHASES, probe.RESET])
PEER_HASH = hashlib.sha256(probe.WORKER.read_bytes()).hexdigest()
AUTO = {"cause-specific", "shared"}
BLOCKED = ("errdisabled", [0, 4, 0])
OPEN = ("connected", [4, 4, 0])


def saved(text):
    return probe.settings(text, globals_allowed=GLOBAL_LINES, port_allowed={PER_PORT})


def recovery(text):
    matches = re.findall(
        r"(?im)^[ \t]*bpduguard[ \t]+(enabled|disabled)(?:[ \t]+([0-9]{1,5}))?[ \t]*$", text
    )
    if len(matches) != 1:
        return None
    state, seconds = matches[0]
    return {"enabled": state.lower() == "enabled", "seconds": int(seconds) if seconds else None}


def configure(cli, path):
    mode = (
        "interface"
        if path[0].startswith("interface ")
        else "vlan"
        if path[0].startswith("vlan ")
        else "global"
    )
    cli.command("configure", "global", retries=0)
    try:
        for line in path:
            cli.command(line, mode, retries=0)
    except StepError as exc:
        if exc.category != "cli_rejected" or len(path) != 1 or mode != "global":
            raise
        return False
    finally:
        cli.command("end", "exec", retries=0)
    return True


def trial(cli, cid, name, changes):
    def show(command):
        return cli.command("show " + command, "exec", retries=0)

    def status():
        return probe.port_status(show("interfaces Ethernet2 status"))

    def delivery():
        return {"status": status(), "received": probe.peer(cid, "test")}

    print(name, flush=True)
    row = {"accepted": [configure(cli, path) for path in changes]}
    time.sleep(3)
    row["before"] = saved(show("running-config"))
    raw = show("errdisable recovery")
    print(raw, flush=True)
    row["policy"] = recovery(raw)
    row["baseline"] = delivery()
    if row["baseline"]["status"] != "connected":
        raise CampaignError("Expected a working port before connecting the bridge")
    start = time.monotonic()
    row["sent"] = probe.peer(cid, "on")
    try:
        row["during"] = delivery()
    finally:
        row["removed"] = probe.peer(cid, "off")
    # Time is relative to the start of peer creation. The first BPDU is later.
    samples = []
    if name in AUTO or name == "timer-only":
        deadline = 43 if name == "timer-only" else 62
        while True:
            state = status()
            elapsed = round(time.monotonic() - start, 1)
            samples.append([elapsed, state])
            if elapsed >= deadline or (name in AUTO and state == "connected"):
                break
            time.sleep(2)
        time.sleep(2)
    row["samples"] = samples
    row["after"] = delivery()
    row["repeat"] = saved(show("running-config"))
    row["manual"] = row["after"]["status"] == "errdisabled"
    if row["manual"]:
        for path in probe.RESET:
            configure(cli, path)
            time.sleep(3)
    row["ready"] = delivery()
    print(row, flush=True)
    return row


def run(cid, dest):
    if not re.fullmatch(r"[a-f0-9]{64}", cid) or dest.exists():
        raise ValueError("Require an owned guest ID and a fresh report")
    verify_owned_container(cid)
    translated = probe.translated()
    cli = CampaignCli(cid, time.monotonic() + 495)
    report = {"plan": PLAN, "peer": PEER_HASH, "range": [], "phases": {}}
    try:
        cli.command("terminal length 0", "exec", retries=0)
        if saved(cli.command("show running-config", "exec", retries=0)):
            raise CampaignError("Expected a fresh port and no recovery overrides")
        for path in probe.SETUP:
            if not configure(cli, translated if path == probe.PROTECTED else path):
                raise CampaignError("Topology setup failed")
        for seconds in BOUNDARIES:
            cmd = OVERRIDE + " " + str(seconds)
            accepted = configure(cli, (cmd,))
            lines = saved(cli.command("show running-config", "exec", retries=0))
            report["range"].append([seconds, accepted, cmd in lines])
        print("timer limits", report["range"], flush=True)
        time.sleep(6)
        for name, changes in PHASES.items():
            report["phases"][name] = trial(cli, cid, name, changes)
        with dest.open("x", encoding="ascii") as stream:
            stream.write(json.dumps(report, indent=2) + "\n")
    finally:
        cli.close()


def delivery_matches(row, expected):
    return (
        isinstance(row, dict)
        and row == {"status": expected[0], "received": expected[1]}
        and all(type(n) is int for n in row["received"])
    )


def counts(report, *, initial_prediction=False):
    """The first trial predicted that local filtering would suppress the guard.

    A clean switch with guard enabled, disabled and re-enabled reported the
    opposite. Preserve the original prediction for audit and replay the measured
    behavior by default on this pinned image.
    """
    if (
        set(report) != {"plan", "peer", "range", "phases"}
        or report["plan"] != PLAN
        or report["peer"] != PEER_HASH
        or list(report["phases"]) != list(PHASES)
    ):
        raise ValueError("Unrecognized BPDU recovery experiment")
    expected_bounds = [[n, 30 <= n <= 86400, 30 <= n <= 86400] for n in BOUNDARIES]
    if report["range"] != expected_bounds or any(
        type(n) is not int or type(accepted) is not bool or type(saved) is not bool
        for n, accepted, saved in report["range"]
    ):
        raise ValueError("Unexpected BPDU recovery timer capability")
    expected = {
        "timer-only": [SLOW, FAST],
        "cause-specific": [SLOW, FAST, CAUSE],
        "shared": [TIMER, CAUSE],
        "interface-filter": [PER_PORT],
        "edge-filter": [probe.FILTER],
        "filter-removed": [],
    }
    passed = 0
    for name, row in report["phases"].items():
        if set(row) != {
            "before",
            "repeat",
            "accepted",
            "baseline",
            "during",
            "after",
            "ready",
            "manual",
            "sent",
            "removed",
            "samples",
            "policy",
        }:
            raise ValueError("Unexpected recovery observation")
        blocked = not (initial_prediction and name == "interface-filter")
        manual = blocked and name not in AUTO
        lines = sorted([probe.ACCESS[2], probe.EDGE, probe.GUARD + "enable", *expected[name]])
        ok = (
            isinstance(row["accepted"], list)
            and len(row["accepted"]) == len(PHASES[name])
            and all(flag is True for flag in row["accepted"])
            and row["before"] == row["repeat"] == lines
            and type(row["sent"]) is int
            and 0 < row["sent"] <= 10
            and row["removed"] is True
            and row["manual"] is manual
            and isinstance(row["policy"], dict)
            and type(row["policy"].get("enabled")) is bool
            and type(row["policy"].get("seconds")) is int
            and row["policy"]
            == {
                "enabled": name in AUTO,
                "seconds": 30 if name in AUTO or name == "timer-only" else 300,
            }
        )
        for key, pair in (
            ("baseline", OPEN),
            ("during", BLOCKED if blocked else OPEN),
            ("after", BLOCKED if manual else OPEN),
            ("ready", OPEN),
        ):
            ok &= delivery_matches(row[key], pair)
        samples = row["samples"]
        last = 0
        for elapsed, state in samples:
            if (
                type(elapsed) not in {float, int}
                or not last < elapsed <= 90
                or state not in {"errdisabled", "connected"}
            ):
                raise ValueError("Invalid recovery observation sequence")
            last = elapsed
        if name == "timer-only":
            ok &= (
                bool(samples)
                and samples[-1][0] >= 43
                and all(s == "errdisabled" for _, s in samples)
            )
        elif name in AUTO:
            ok &= (
                len(samples) > 1
                and all(s == "errdisabled" for _, s in samples[:-1])
                and (samples[-1][1] == "connected" and 25 <= samples[-1][0] <= 48)
            )
        else:
            ok &= not samples
        passed += int(ok)
    return passed, len(PHASES)


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]))
