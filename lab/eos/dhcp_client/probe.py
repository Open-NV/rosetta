"""Verify two DHCP leases on an isolated cEOS port using the translated example."""

from __future__ import annotations

import json
import re
import select
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if not __package__:
    sys.path.insert(0, str(ROOT))

from lab.eos.campaign.run import CampaignCli, CampaignError, verify_owned_container  # noqa: E402

PORT = "interface Ethernet2"
CLIENT = (PORT, "no switchport", "ip address dhcp")
LEASES = ("192.0.2.10/24", "192.0.2.20/24")
WITHDRAW = (PORT, "no ip address")
SETUP = ("ip routing", PORT, "no switchport", "no shutdown")


def client_example():
    raw = (ROOT / "examples/eos-dhcp.cfg").read_text()
    if raw.splitlines() != [PORT, " no switchport", " ip address dhcp", "!"]:
        raise CampaignError("unexpected translated example")
    return CLIENT


def project(raw):
    active = False
    result = []
    for line in raw.splitlines():
        if not line.startswith(" "):
            active = line.strip() == PORT
            if active:
                result.append(PORT)
        elif active and line.strip().startswith(("ip address", "no switchport", "switchport")):
            if line.strip() not in CLIENT[1:]:
                raise CampaignError("unexpected port setting")
            result.append(line.strip())
    return result


def address(raw):
    values = []
    for line in raw.splitlines():
        fields = line.split()
        if fields and fields[0] in ("Ethernet2", "Et2"):
            if len(fields) < 2 or fields[1] not in (*LEASES, "unassigned"):
                raise CampaignError("unrecognized port address")
            values.append(None if fields[1] == "unassigned" else fields[1])
    if len(values) != 1:
        raise CampaignError("missing or ambiguous address readback")
    return values[0]


def connected(cid):
    reply = subprocess.run(
        ["docker", "exec", cid, "Cli", "-p", "15", "-c", "show ip route | json"],
        capture_output=True,
        check=True,
        timeout=12,
    )
    routes = json.loads(reply.stdout)["vrfs"]["default"]["routes"]
    route = routes.get("192.0.2.0/24")
    if route is None:
        return False
    if route["routeType"].lower() != "connected" or [p.get("interface") for p in route["vias"]] != [
        "Ethernet2"
    ]:
        raise CampaignError("unexpected path for test network")
    return True


def validate_counts(counts):
    keys = {"discover", "offer", "request", "ack", "decline"}
    if (
        not isinstance(counts, dict)
        or set(counts) != keys
        or any(type(n) is not int or not 0 <= n <= 64 for n in counts.values())
        or counts["offer"] != counts["discover"]
        or counts["ack"] > counts["request"]
        or (counts["ack"] and not counts["offer"])
    ):
        raise CampaignError("invalid DHCP totals")
    return counts


def configure(cli, entry, commands):
    cli.command("configure", "global")
    for cmd in commands:
        cli.command(cmd, "global" if cmd == "ip routing" else "interface", retries=5)
        entry["accepted"].append(cmd)
    cli.command("end", "exec")


def acquire(cid, cli, entry, index):
    verify_owned_container(cid)
    worker = Path(__file__).with_name("worker.py")
    with subprocess.Popen(
        ["docker", "exec", "-i", cid, "python3", "-", str(index)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ) as proc:
        try:
            proc.stdin.write(worker.read_bytes())
            proc.stdin.close()
            proc.stdin = None
            if (
                not select.select([proc.stdout], [], [], 12)[0]
                or proc.stdout.readline(16) != b"READY\n"
            ):
                raise CampaignError("DHCP server did not start")
            configure(cli, entry, client_example())
            raw, _ = proc.communicate(timeout=60)
            if proc.returncode or len(raw) > 256:
                raise CampaignError("DHCP server failed")
            entry["exchange"] = validate_counts(json.loads(raw))
        finally:
            if proc.poll() is None:
                proc.kill()


def observe(cid, cli):
    return {
        "config": project(cli.command("show running-config", "exec")),
        "address": address(cli.command("show ip interface brief", "exec")),
        "connected": connected(cid),
    }


def run(cid, output):
    if not re.fullmatch("[a-f0-9]{64}", cid) or output.exists():
        raise ValueError("expected immutable guest ID and fresh report")
    verify_owned_container(cid)
    client_example()
    report = {"started": datetime.now(timezone.utc).isoformat(), "stages": [], "complete": False}
    cli = CampaignCli(cid, time.monotonic() + 360)
    try:
        cli.command("terminal length 0", "exec")
        if project(cli.command("show running-config", "exec")) not in ([], [PORT]):
            raise CampaignError("expected a clean port")
        for stage, index in (
            ("baseline", None),
            ("first", 0),
            ("clear", None),
            ("second", 1),
            ("reset", None),
        ):
            entry = {"stage": stage, "accepted": []}
            report["stages"].append(entry)
            if index is None:
                configure(cli, entry, SETUP if stage == "baseline" else WITHDRAW)
                time.sleep(5 if stage == "baseline" else 2)
            else:
                acquire(cid, cli, entry, index)
            expected = {
                "config": list(CLIENT if index is not None else CLIENT[:2]),
                "address": LEASES[index] if index is not None else None,
                "connected": index is not None,
            }
            for _ in range(6):
                entry["readback"] = observe(cid, cli)
                if entry["readback"] == expected:
                    break
                time.sleep(1)
            time.sleep(1)
            entry["repeat"] = observe(cid, cli)
            if entry["readback"] != expected or entry["repeat"] != expected:
                raise CampaignError("unexpected or unstable lease state")
            if index is not None and (not entry["exchange"]["ack"] or entry["exchange"]["decline"]):
                raise CampaignError("incomplete exchange")
        report["complete"] = True
    finally:
        cli.close()
        report["finished"] = datetime.now(timezone.utc).isoformat()
        with output.open("x") as f:
            json.dump(report, f, indent=2)
            f.write("\n")


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]))
