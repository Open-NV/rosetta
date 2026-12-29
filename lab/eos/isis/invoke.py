"""Cross-check EOS point-to-point neighbor state with the private hello peer."""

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

NAME = "eos-isis-peer-v1"
SYSTEM = "0000.0000.0102"


def project(output):
    """Require the fixed VRF, process and neighbor. An empty table is distinct from a missing one."""
    try:
        instances = json.loads(output)["vrfs"]["default"]["isisInstances"]
        rows = instances["EOS-ISIS-LAB"]["neighbors"]
    except (ValueError, KeyError, TypeError) as exc:
        if isinstance(exc, KeyError) and str(exc) in {
            "'vrfs'",
            "'isisInstances'",
            "'default'",
            "'EOS-ISIS-LAB'",
            "'neighbors'",
        }:
            raise peer.CheckError("missing IS-IS field " + str(exc)) from None
        raise peer.CheckError("unexpected neighbor response") from None
    if rows == {}:
        return False
    if not isinstance(rows, dict) or set(rows) != {SYSTEM}:
        raise peer.CheckError("unexpected IS-IS identity")
    try:
        (adj,) = rows[SYSTEM]["adjacencies"]
        if adj["interfaceName"] != "Ethernet1" or adj["state"] != "up":
            raise peer.CheckError("unexpected neighbor link or state")
    except (KeyError, TypeError, ValueError):
        raise peer.CheckError("unexpected IS-IS adjacency") from None
    return True


def query(cid):
    result = peer.docker(
        "exec",
        cid,
        "Cli",
        "-p",
        "15",
        "-c",
        "show isis neighbors vrf all | json",
        capture_output=True,
        text=True,
        timeout=10,
    )
    if result.returncode:
        raise peer.CheckError("neighbor query failed")
    return project(result.stdout)


def expect(reader, wanted, timeout):
    msg = reader.line(timeout)
    if msg != "EVENT " + wanted:
        suffix = (
            msg
            if msg
            in {
                "ERROR " + name
                for name in "namespace carrier interfaces address endpoint header length field handshake neighbor ethernet sequence initial change send deadline".split()
            }
            else "missing milestone"
        )
        raise peer.CheckError(f"before {wanted} - {suffix}")


def run(cid, root):
    code, config = campaign.run_campaign(cid, NAME)
    if code or config is None:
        raise peer.CheckError("IS-IS configuration readback failed")
    prepare.prepare(cid)
    peer.verify_container(cid)
    time.sleep(3)
    if query(cid):
        raise peer.CheckError("neighbor already present")
    worker = Path(__file__).with_name("peer_worker.py").read_text()
    with subprocess.Popen(
        peer.peer_command(cid, worker),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        bufsize=0,
    ) as proc:
        try:
            reader = peer.EventReader(proc)
            expect(reader, "ready", 10)
            expect(reader, "down", 22)
            expect(reader, "up", 22)
            time.sleep(2)
            if not query(cid):
                raise peer.CheckError("EOS neighbor not up")
            peer.control(proc, "STOP")
            expect(reader, "silent", 5)
            # The hold time is nine seconds. Look for an early drop as well as expiry.
            time.sleep(2)
            if not query(cid):
                raise peer.CheckError("neighbor lost before hold timer")
            time.sleep(9)
            if query(cid):
                raise peer.CheckError("neighbor still up after hold time")
            peer.control(proc, "EXIT")
            expect(reader, "carrier_up", 5)
            if proc.wait(timeout=6):
                raise peer.CheckError("IS-IS worker exit failed")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)
    report = {
        "captured_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "case_set_id": NAME,
        "config_sha256": hashlib.sha256(config.read_bytes()).hexdigest(),
        "worker_sha256": hashlib.sha256(worker.encode()).hexdigest(),
        "network_mode": "none",
        "peer_namespace": "rosetta-peer",
        "checks": {
            "level": 2,
            "interface": "Ethernet1",
            "peer_system_id": SYSTEM,
            "peer_hold_seconds": 9,
            "eos_three_way": ["down", "up"],
            "eos_neighbor_up": [False, True, True, False],
            "carrier_up_at_silence_and_after_expiry": True,
        },
        "raw_cli_retained": False,
        "data_forwarding_asserted": False,
    }
    with (root / (config.stem + "-isis.json")).open("x", encoding="utf8") as dest:
        json.dump(report, dest, indent=2)
        dest.write("\n")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(2)
    os.umask(0o077)
    try:
        sys.exit(run(sys.argv[1], Path(sys.argv[2])))
    except (peer.CheckError, prepare.SetupError, campaign.CampaignError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
