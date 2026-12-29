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
from lab.eos.rip.peer_worker import FILTERED_EOS_PREFIXES, FILTERED_PREFIXES

TRANSIT = "192.0.2.100/30"
LOCAL = "198.51.100.1/32"
REMOTE = "203.0.113.0/24"
PEER = "192.0.2.102"


def targets(mode):
    if mode is None:
        return LOCAL, REMOTE
    if mode not in ("a", "b", "c", "d"):
        raise peer.CheckError("invalid RIP trial")
    return FILTERED_EOS_PREFIXES["b" if mode in ("c", "d") else mode], FILTERED_PREFIXES[
        0 if mode == "a" else 1
    ]


def query(cid, mode=None):
    return project(read_table(cid), mode)


def read_table(cid):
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
    return table


def project(table, mode=None):
    """Keep only known route attributes and reject unexpected partner selections."""
    if not isinstance(table, dict):
        raise peer.CheckError("invalid route table")
    rows = {}
    _, remote = targets(mode)
    required = [(TRANSIT, "Ethernet1"), (LOCAL, "Loopback101"), (remote, "Ethernet1")]
    if mode is not None:
        required.append((FILTERED_EOS_PREFIXES["b"], "Loopback102"))
        # Neither a covering /24 nor an unexpected selected RIP route may
        # explain away an apparently successful filter test.
        denied = set(FILTERED_PREFIXES) - {remote}
        if denied.intersection(table) or REMOTE in table:
            mask = "".join("1" if p in table else "0" for p in (*FILTERED_PREFIXES, REMOTE))
            raise peer.CheckError("unapproved partner prefix in route table, mask " + mask)
        if any(
            not isinstance(row, dict) or (row.get("routeType") == "RIP" and prefix != remote)
            for prefix, row in table.items()
        ):
            raise peer.CheckError("unexpected route during RIP policy test")
    for prefix, device in required:
        if prefix == remote and prefix not in table:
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
        if prefix == remote:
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
            "unexpected_eos_export",
            "invalid_worker_mode",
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


def observe(cid, learned, mode=None):
    _, remote = targets(mode)
    deadline = time.monotonic() + 18
    while time.monotonic() < deadline:
        rows = query(cid, mode)
        if (remote in rows) == learned:
            return rows
        time.sleep(1)
    raise peer.CheckError("timed out waiting for partner route state")


def run(cid, root, mode=None):
    local, remote = targets(mode)
    name = "eos-rip-peer-v1" if mode is None else f"eos-rip-partner-{mode}-v1"
    code, config = campaign.run_campaign(cid, name)
    if code or config is None:
        raise peer.CheckError("RIP configuration readback failed")
    prepare.prepare(cid)
    peer.verify_container(cid)
    time.sleep(3)
    initial = query(cid, mode)
    if remote in initial:
        raise peer.CheckError("partner route already present")
    worker = Path(__file__).with_name("peer_worker.py").read_text()
    checks = {"before": initial}
    worker_mode = "b" if mode in ("c", "d") else mode
    with subprocess.Popen(
        peer.peer_command(cid, worker) + ([worker_mode] if worker_mode else []),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        bufsize=0,
    ) as proc:
        try:
            reader = peer.EventReader(proc)
            expect(reader, "peer_listener_ready", 8)
            expect(reader, "peer_prefix_sent", 5)
            checks["learned"] = observe(cid, True, mode)
            expect(reader, "export_verified", 32 if mode else 25)
            checks["peer_received"] = local
            # Verify continued selection immediately before sending the withdrawal.
            checks["before_withdrawal"] = query(cid, mode)
            if remote not in checks["before_withdrawal"]:
                raise peer.CheckError("partner route disappeared prematurely")
            peer.control(proc, "WITHDRAW")
            expect(reader, "withdrawal_sent", 5)
            checks["withdrawn"] = observe(cid, False, mode)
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
    if mode is not None:
        report.update(
            case_set_id=name,
            advertised_to_guest=list(FILTERED_PREFIXES),
            expected_import=remote,
            expected_export=local,
            verified_export_minimum_updates=2,
            minimum_update_separation_seconds=5,
            worker_sha256=hashlib.sha256(worker.encode()).hexdigest(),
        )
    output = root / (config.stem + "-rip.json")
    with output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    return 0


def main():
    if len(sys.argv) not in (3, 4) or (len(sys.argv) == 4 and sys.argv[3] not in ("a", "b", "c", "d")):
        return 2
    os.umask(0o077)
    try:
        return run(sys.argv[1], Path(sys.argv[2]), sys.argv[3] if len(sys.argv) == 4 else None)
    except (peer.CheckError, prepare.SetupError, campaign.CampaignError) as err:
        print(str(err), file=sys.stderr)
    except (ValueError, OSError, subprocess.SubprocessError) as err:
        print(type(err).__name__, file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
