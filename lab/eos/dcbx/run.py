"""Compare cEOS DCBX settings with the announcements on an isolated link."""

import datetime as dt
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign.run import CampaignCli, CampaignError, StepError, verify_owned_container
from lab.eos.lldp import run as lldp

WORKER = Path(__file__).with_name("frames.py")
DIGEST = "f0c4277568955c1010e53f7cc1c1105eb3c92643de886419e8562acaa178f1c7"
PORT = lldp.INTERFACE
IEEE = "dcbx mode ieee"
ISCSI = "dcbx application iscsi priority 5"
PORTS = ("dcbx application tcp-sctp 860 priority 5", "dcbx application tcp-sctp 3260 priority 5")
SPLIT = ("dcbx application tcp-sctp 860 priority 3", "dcbx application tcp-sctp 3260 priority 4")
OTHER = (
    "dcbx application ether 35078 priority 3",
    "dcbx application ether 35092 priority 3",
    "dcbx application udp 4791 priority 3",
    "dcbx application tcp-sctp-udp 443 priority 6",
)
PFC = ("priority-flow-control on", "priority-flow-control priority 3 no-drop")
PHASES = {
    "baseline": (*lldp.GLOBAL, PORT, "no shutdown", "lldp transmit", "lldp receive"),
    "iscsi": (ISCSI, PORT, IEEE),
    "split": (*SPLIT, *OTHER),
    "pfc": (PORT, *PFC),
    "cee": (PORT, "dcbx mode cee"),
    "disabled": (PORT, "dcbx mode none"),
    "cleared": ("no dcbx application", PORT, IEEE),
}
ALLOWED = set(PORTS) | {cmd for case in PHASES.values() for cmd in case}


def selected(text):
    """Return only the test's global selectors and the physical test port."""
    globals_, children = [], []
    port = False
    unknown = 0
    for raw in text.splitlines():
        line = raw.strip()
        if not raw or not line:
            continue
        if not raw[0].isspace():
            port = line == PORT
            if line.startswith("dcbx "):
                if line in ALLOWED and line.startswith("dcbx application "):
                    globals_.append(line)
                else:
                    unknown += 1
        elif port and line.startswith(("dcbx ", "priority-flow-control ")):
            if line in ALLOWED and line.startswith(("dcbx mode ", "priority-flow-control ")):
                children.append(" " + line)
            else:
                unknown += 1
    lines = globals_ + ([PORT, *children, "!"] if children else [])
    return "".join(line + "\n" for line in lines), unknown


def observe(cid):
    verify_owned_container(cid)
    code = WORKER.read_bytes()
    if hashlib.sha256(code).hexdigest() != DIGEST:
        raise CampaignError("Changed observer")
    result = subprocess.run(
        ["docker", "exec", "-i", cid, "python3", "-"],
        input=code,
        capture_output=True,
        timeout=21,
        check=True,
    )
    frames = json.loads(result.stdout)
    if not isinstance(frames, list) or len(frames) > 100:
        raise CampaignError("Unexpected LLDP result")
    return frames


def run(cid, folder):
    verify_owned_container(cid)
    output = folder / "observations.json"
    if output.exists():
        raise ValueError("Use a fresh output directory")
    report = {
        "started_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "worker_sha256": DIGEST,
        "complete": False,
        "network": "none",
        "phases": {},
    }
    cli = CampaignCli(cid, time.monotonic() + 350)
    try:
        cli.command("terminal length 0", "exec")
        if selected(cli.command("show running-config", "exec")) != ("", 0):
            raise CampaignError("Nonempty initial settings")
        for name, commands in PHASES.items():
            stage = report["phases"][name] = {"commands": list(commands), "rejections": []}
            cli.command("configure", "global")
            mode = "global"
            for index, command in enumerate(commands):
                if command == PORT:
                    mode = "interface"
                try:
                    cli.command(command, mode)
                except StepError as exc:
                    if exc.category != "cli_rejected" or command == PORT:
                        raise
                    stage["rejections"].append(index)
            cli.command("end", "exec")
            time.sleep(7)
            text = cli.command("show running-config", "exec")
            stage["lldp"] = lldp.project_config(text)
            stage["selected"], stage["unrecognized"] = selected(text)
            stage["frames"] = observe(cid)
        report["complete"] = True
    except Exception as exc:
        report["failure"] = type(exc).__name__
    finally:
        cli.close()
        report["finished_utc"] = dt.datetime.now(dt.timezone.utc).isoformat()
        with output.open("x") as out:
            json.dump(report, out, indent=2)
            out.write("\n")
    if not report["complete"]:
        return 2
    from lab.eos.dcbx.review import issues

    failures = issues(report)
    print(", ".join(failures) if failures else "All announced settings matched")
    return int(bool(failures))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(2)
    raise SystemExit(run(sys.argv[1], Path(sys.argv[2])))
