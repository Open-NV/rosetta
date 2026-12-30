"""A fixed cEOS Ethernet MTU change, packet check and rollback in an isolated guest."""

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

from lab.eos.campaign.run import CampaignCli, CampaignError, StepError, verify_owned_container
from lab.eos.mtu.worker import SAMPLES, SIZES

HERE = Path(__file__).resolve().parent
PHASES = (("initial", 9216), ("reduced", 1492), ("jumbo", 9000), ("restored", 9216))
PORTS = {"interface Ethernet2": "192.0.2.2/24", "interface Ethernet3": "203.0.113.1/24"}
TIMER = "link-debounce time 10000"
LIMITS = (1492, 9000, 9216)
START = (
    ("global", "ip routing"),
    ("interface", "interface Ethernet1"),
    ("interface", TIMER),
    ("global", "exit"),
    *(
        (mode, line)
        for port, address in PORTS.items()
        for mode, line in (
            ("interface", port),
            ("interface", "no switchport"),
            ("interface", "mtu 9216"),
            ("interface", "ip address " + address),
            ("interface", "no shutdown"),
            ("global", "exit"),
        )
    ),
)


def worker_source():
    helpers = (HERE.parents[1] / "c8000v/rip_peer.py").read_text()
    worker = (HERE / "worker.py").read_text()
    return (
        "import types,sys\n"
        "m=types.ModuleType('lab.c8000v.rip_peer')\n"
        "sys.modules[m.__name__]=m\n"
        f"exec({helpers!r},m.__dict__)\n" + worker
    ).encode()


def select_config(raw):
    # Never save arbitrary interface settings, learned MACs or unrelated global lines.
    selected = []
    port = None
    for line in raw.splitlines():
        cmd = line.strip()
        if not line.startswith(" "):
            port = cmd if cmd in (*PORTS, "interface Ethernet1") else None
            if port or cmd == "ip routing":
                selected.append(cmd)
        elif port == "interface Ethernet1":
            if cmd in (TIMER, TIMER + " 10000", TIMER + " 0", "link-debounce time 0 10000"):
                selected.append(" " + cmd)
        elif port in PORTS and (
            cmd in {"no switchport", "ip address " + PORTS[port]}
            or cmd in {f"mtu {value}" for value in LIMITS}
        ):
            selected.append(" " + cmd)
    return selected


def operational(raw):
    matches = re.findall(r"\bIP MTU +([0-9]{2,5}) bytes\b", raw, re.I)
    return int(matches[0]) if len(matches) == 1 else None


def counters(row):
    def require(expr):
        if not expr:
            raise ValueError("invalid private measurements")

    require(isinstance(row, dict))
    if row.get("status") == "arp-incomplete":
        require(
            set(row) == {"status", "arp"}
            and row["arp"] in ([True, False], [False, True], [False, False])
        )
        return row
    require(set(row) == {"status", "sizes", "errors"} and row["status"] == "measured")
    require(set(row["errors"]) <= {"duplicate", "contradictory", "send-failed"})
    for record, size in zip(row["sizes"], SIZES, strict=True):
        require(set(record) == {"bytes", "sent", "forwarded", "mtu_feedback"})
        require(
            record["bytes"] == size and type(record["sent"]) is type(record["forwarded"]) is int
        )
        require(0 <= record["forwarded"] <= record["sent"] <= SAMPLES)
        values = record["mtu_feedback"]
        require(isinstance(values, list) and len(values) <= record["sent"])
        require(all(type(value) is int and 0 <= value <= 65535 for value in values))
    return row


def measure(cid, source):
    verify_owned_container(cid)
    child = subprocess.run(
        ["docker", "exec", "-i", cid, "python3", "-"],
        input=source,
        capture_output=True,
        timeout=19,
    )
    if child.returncode or len(child.stdout) > 8192:
        raise CampaignError("MTU worker unavailable")
    return counters(json.loads(child.stdout))


def run(cid, output):
    if not re.fullmatch(r"[a-f0-9]{64}", cid) or output.exists():
        raise ValueError("expected immutable guest ID and fresh cache")
    verify_owned_container(cid)
    source = worker_source()
    report = {"worker_sha256": hashlib.sha256(source).hexdigest(), "stages": [], "complete": False}
    cli = CampaignCli(cid, time.monotonic() + 390)
    try:
        cli.command("terminal length 0", "exec")
        initial = cli.command("show running-config", "exec")
        if any(not text.startswith("interface ") for text in select_config(initial)):
            raise CampaignError("pre-existing interface settings")
        for stage, limit in PHASES:
            state = {"phase": stage, "accepted": []}
            report["stages"].append(state)
            cli.command("configure", "global")
            plan = (
                START
                if stage == "initial"
                else (
                    ("interface", "interface Ethernet3"),
                    ("interface", f"mtu {limit}"),
                    ("global", "exit"),
                )
            )
            try:
                for mode, cmd in plan:
                    cli.command(cmd, mode, retries=6, retry_delay=5)
                    state["accepted"].append(cmd)
            finally:
                cli.command("end", "exec")
            time.sleep(6 if stage == "initial" else 3)
            state["readback"] = select_config(cli.command("show running-config", "exec"))
            state["operational_mtu"] = [
                operational(cli.command("show interfaces Ethernet" + n, "exec")) for n in ("2", "3")
            ]
            state["traffic"] = measure(cid, source)
        report["complete"] = True
    except StepError as error:
        report["cli_failure"] = error.category
        raise
    finally:
        cli.close()
        with output.open("x", encoding="ascii") as f:
            json.dump(report, f, indent=2)
            f.write("\n")


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]))
