"""One fixed RIPv2 Ethernet peer on the private veth of the Rosetta cEOS guest."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign import run as campaign
from lab.eos.peer import invoke as peer
from lab.eos.peer import prepare

TRANSIT = "192.0.2.100/30"
LOCAL = "198.51.100.1/32"
REMOTE = "203.0.113.0/24"
PEER = "192.0.2.102"


def query(cid):
    result = peer.docker(
        "exec",
        cid,
        "Cli",
        "-p",
        "15",
        "-c",
        "show ip route | json",
        capture_output=True,
        text=True,
        timeout=10,
    )
    if result.returncode:
        raise peer.CheckError("route query failed")
    try:
        table = json.loads(result.stdout)["vrfs"]["default"]["routes"]
    except (KeyError, TypeError, ValueError):
        raise peer.CheckError("unexpected IP route response format") from None
    return project(table)


def project(table):
    """Filter all guest data except the three fixed routes and expected attributes."""
    if not isinstance(table, dict):
        raise peer.CheckError("invalid route table")
    rows = {}
    for prefix, device in ((TRANSIT, "Ethernet1"), (LOCAL, "Loopback101"), (REMOTE, "Ethernet1")):
        if prefix == REMOTE and prefix not in table:
            continue
        row = table.get(prefix)
        if not isinstance(row, dict):
            raise peer.CheckError("required route missing")
        protocol = row.get("routeType")
        vias = row.get("vias")
        if not isinstance(vias, list) or len(vias) != 1 or not isinstance(vias[0], dict):
            raise peer.CheckError("route is missing a unique next hop")
        via = vias[0]
        if via.get("interface") != device:
            raise peer.CheckError("route selects an unexpected interface")
        if prefix == REMOTE:
            if protocol != "RIP" or via.get("nexthopAddr") != PEER:
                raise peer.CheckError("partner route has wrong origin or next hop")
            rows[prefix] = {"interface": device, "routeType": protocol, "nexthopAddr": PEER}
        else:
            if protocol != "connected":
                raise peer.CheckError("local route is not connected")
            rows[prefix] = {"interface": device, "routeType": protocol}
    return rows


def expect(reader, event, timeout):
    line = reader.line(timeout)
    reasons = {
        "ERROR " + name
        for name in (
            "invalid_rip_packet",
            "interface_state_mismatch",
            "peer_namespace_mismatch",
            "socket_setup_failed",
            "send_failed",
            "control_timeout",
            "unexpected_control",
            "worker_failure",
            "eos_export_not_seen",
            "address_mismatch",
            "ip_inspection_failed",
        )
    }
    if line in reasons:
        raise peer.CheckError(f"before {event}: {line}")
    if line != "EVENT " + event:
        raise peer.CheckError("unexpected peer milestone")


def observe(cid, learned):
    deadline = time.monotonic() + 18
    while time.monotonic() < deadline:
        rows = query(cid)
        if (REMOTE in rows) == learned:
            return rows
        time.sleep(1)
    raise peer.CheckError("timed out waiting for partner route state")


def run(cid, root):
    code, config = campaign.run_campaign(cid, "eos-rip-peer-v1")
    if code or config is None:
        raise peer.CheckError("RIP configuration readback failed")
    prepare.prepare(cid)
    peer.verify_container(cid)
    time.sleep(3)
    initial = query(cid)
    if REMOTE in initial:
        raise peer.CheckError("partner route already present")
    worker = Path(__file__).with_name("peer_worker.py").read_text()
    checks = {"before": initial}
    with subprocess.Popen(
        peer.peer_command(cid, worker),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        bufsize=0,
    ) as proc:
        try:
            reader = peer.EventReader(proc)
            expect(reader, "peer_listener_ready", 8)
            expect(reader, "peer_prefix_sent", 5)
            checks["learned"] = observe(cid, True)
            expect(reader, "export_verified", 25)
            checks["peer_received"] = LOCAL
            # Verify continued selection immediately before sending the withdrawal.
            checks["before_withdrawal"] = query(cid)
            if REMOTE not in checks["before_withdrawal"]:
                raise peer.CheckError("partner route disappeared prematurely")
            peer.control(proc, "WITHDRAW")
            expect(reader, "withdrawal_sent", 5)
            checks["withdrawn"] = observe(cid, False)
            peer.control(proc, "EXIT")
            expect(reader, "completed", 5)
            if proc.wait(timeout=6):
                raise peer.CheckError("RIP worker did not complete cleanly")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)

    report = {
        "captured_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "config_sha256": hashlib.sha256(config.read_bytes()).hexdigest(),
        "network_mode": "none",
        "peer_namespace": "rosetta-peer",
        "checks": checks,
        "raw_cli_retained": False,
        "data_forwarding_asserted": False,
    }
    output = root / (config.stem + "-rip.json")
    with output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    return 0


def main():
    if len(sys.argv) != 3:
        return 2
    os.umask(0o077)
    try:
        return run(sys.argv[1], Path(sys.argv[2]))
    except (peer.CheckError, prepare.SetupError, campaign.CampaignError) as err:
        print(str(err), file=sys.stderr)
    except (ValueError, OSError, subprocess.SubprocessError) as err:
        print(type(err).__name__, file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
