"""Observe cEOS first boot with fixed local inputs, no external DHCP or file server."""

import json
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign.run import CampaignError
from lab.eos.vlan_path.probe import verify
from lab.eos.vlan_restart.probe import restart, started
from lab.eos.ztp import files


def run_guest(cid, *args):
    return subprocess.run(
        ["docker", "exec", cid, *args], capture_output=True, text=True, timeout=25, check=True
    ).stdout


def check_files(cid, current, following):
    verify(cid)
    run_guest(cid, "python3", "-c", Path(files.__file__).read_text(), current, following)


def observe(cid, state):
    check_files(cid, state, state)
    flag, startup = files.STATES[state]
    now = started(cid).decode("ascii")
    # The CLI can precede both DHCP and the saved configuration.
    time.sleep(12)
    status = run_guest(cid, "Cli", "-p", "15", "-c", "show zerotouch")
    print(state, status[:512], flush=True)  # private log only
    running = run_guest(cid, "Cli", "-p", "15", "-c", "show running-config")
    logs = run_guest(cid, "cat", "/mnt/flash/.rosetta-ztp.log")
    observer = run_guest(cid, "cat", "/mnt/flash/.rosetta-ztp.pid").strip()
    if not observer.isdecimal():
        raise CampaignError("Invalid DHCP observer")
    live = run_guest(cid, "ps", "-e", "-o", "pid=,comm=")
    listening = (observer, "tcpdump") in {
        tuple(line.split()) for line in live.splitlines()
    } and "listening on labmgmt0" in logs
    complete = "8 packets captured" in logs and "listening on labmgmt0" in logs
    if not listening and not complete:
        print("Observer incomplete", logs[:160], flush=True)
    count = len(re.findall(r"DHCP-Message .*?: Discover\b", logs))
    saved = "hostname ROSETTA-ZTP-SAVED" in running.splitlines()
    if saved != (startup is not None):
        raise CampaignError("Unexpected startup hostname")
    check_files(cid, state, state)
    return {
        "state": state,
        "boot": now,
        "observed": datetime.now(timezone.utc).isoformat(),
        "zerotouch-config": flag.decode("ascii") if flag else None,
        "startup-config": startup.decode("ascii") if startup else None,
        "saved_hostname_loaded": saved,
        "observer": "listening" if listening else "complete" if complete else "incomplete",
        "discover_count": count if listening or complete else None,
        "script_timeout_seconds": int(m[1])
        if (m := re.search(r"Script Exec Timeout: (\d+)", status))
        else None,
        "disabled_status": bool(re.search(r"\bdisabled\b", status, re.I)),
        "active_status": bool(re.search(r"\b(active|in progress)\b", status, re.I)),
    }


def run(cid, directory):
    if not re.fullmatch("[0-9a-f]{64}", cid):
        raise CampaignError("Expected a single new guest")
    out = directory / "boots.json"
    if out.exists():
        raise CampaignError("Use a fresh lab directory")
    results = []
    for current in files.STATES:
        if results:
            check_files(cid, results[-1]["state"], current)
            restart(cid)
        results.append(observe(cid, current))
        out.write_text(json.dumps(results, indent=2) + "\n")
    verify(cid)


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]))
