"""Run a fixed cEOS to SONiC FRR extranet in two disposable guests."""

import datetime as dt
import json
import os
import re
import signal
import subprocess
import sys
import time
from hashlib import sha256
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from lab.eos.campaign import run as campaign
from lab.eos.campaign.validate_report import validate_report
from lab.eos.peer import invoke as peer
from lab.eos.peer import prepare
from lab.eos.rip import invoke as rip
from lab.extranet import link, sonic
from lab.sonic.rip.probe import IMAGE, docker, require
from opennv_rosetta import parse, translate
from opennv_rosetta.extranet import check_extranet

PLAN = "eos-rip-partner-a-v1"
PLAN_SHA = "e8691f0205976181a2a078a8168796217ed54f7b142beb7b94eae0fe5fa7d2c0"
GUEST = "sha256:1ff397acb87dbccfa251f9b8806895066fc8193849ae39bcf23f8ae47815a9dd"


def plan():
    data = (sonic.BASE.parent / "eos/campaign/rip-partner-a-v1.json").read_bytes()
    require(sha256(data).hexdigest() == PLAN_SHA)
    config = "".join(line + "\n" for case in json.loads(data)["cases"] for line in case["expected"])
    translate("eos", parse("eos", config))
    return config


def echo(sonic_id):
    source = "203.0.113.1"
    proc = subprocess.run(
        [
            "docker",
            "exec",
            sonic_id,
            "ping",
            "-n",
            "-I",
            source,
            "-W",
            "1",
            "-c",
            "3",
            "198.51.100.1",
        ],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=10,
    )
    match = re.search(r"(?m)^3 packets transmitted, ([0-3]) (?:packets )?received,", proc.stdout)
    require(proc.returncode in {0, 1} and match)
    received = int(match[1])
    require(proc.returncode == int(received == 0))
    return received


def sample(eos, fr):
    a = rip.query(eos, "a")
    b = sonic.query(fr)
    return {"eos": a, "sonic": b}


def wait(eos, fr, up, timeout, cable=None):
    start = time.monotonic()
    while True:
        if cable:
            cable.check()
        snapshot = sample(eos, fr)
        elapsed = round(time.monotonic() - start, 2)
        if ("203.0.113.0/25" in snapshot["eos"]) == up and (
            "198.51.100.1" in snapshot["sonic"]
        ) == up:
            return dict(snapshot, elapsed_seconds=elapsed)
        if elapsed >= timeout:
            print("Route keys", list(snapshot["eos"]), list(snapshot["sonic"]), flush=True)
            if cable:
                print("Frame counts", cable.report(), flush=True)
            raise TimeoutError("Expected route state did not converge")
        time.sleep(1.5)


def exchange(eos, fr, endpoint):
    with link.connect(endpoint, fr) as cable:
        result = wait(eos, fr, True, 40, cable)
        result["echo_replies"] = echo(fr)
        time.sleep(10)
        result["second"] = sample(eos, fr)
    result.update(cable.report())
    return result


def preflight(aligned):
    """Only the fixed policy experiment can proceed with the two known warnings."""
    cfg = sonic.arguments(aligned)[-1]
    folder = (sonic.BASE / sonic.ALIGNED).parent
    agreement, eos, db = [
        (folder / name).read_text() for name in ("agreement.json", "eos.cfg", "config_db.json")
    ]
    # The peer plan uses cEOS interface defaults. The offline intent states them explicitly.
    explicit = plan()
    for address in ("192.0.2.101/30", "198.51.100.1/32", "198.51.100.2/32"):
        line = "   ip address " + address + "\n"
        explicit = explicit.replace(line, line + "   no shutdown\n")
    require(eos == explicit)
    result = check_extranet(agreement, eos, db, right_frr=cfg)
    expected = (
        set() if aligned else {"right-passive-port-filter-missing", "rip-peer-timer-mismatch"}
    )
    require(set(result.issues) == expected and result.passed_agreement_checks is aligned)
    return cfg


def prepare_link(cid):
    prepare.prepare(cid)
    peer.verify_container(cid)
    endpoint = peer.peer_command(cid, sonic.source("wire.py"))
    # The synthetic peer address belongs exclusively to SONiC in this trial.
    docker(
        "exec",
        cid,
        "ip",
        "-n",
        "rosetta-peer",
        "addr",
        "del",
        prepare.PEER_ADDRESS,
        "dev",
        "labdata0",
    )
    require(
        not docker(
            "exec", cid, "ip", "-n", "rosetta-peer", "-4", "-o", "addr", "show", "dev", "labdata0"
        )
    )
    return endpoint


def trial(cid, root, mode):
    require(
        re.fullmatch("[0-9a-f]{64}", cid)
        and root.is_dir()
        and not (root / "observations.json").exists()
    )
    require(docker("inspect", "--format", "{{.Image}}", cid) == GUEST)
    require(mode in {"extranet", "extranet-offset"})
    aligned = mode == "extranet"
    original = preflight(aligned)
    cfg = plan()
    print("Configuring Arista", flush=True)
    code, report = campaign.run_campaign(cid, PLAN)
    require(code == 0 and report and validate_report(report))
    (root / "eos.json").write_bytes(report.read_bytes())
    (root / "eos.cfg").write_text(cfg)
    endpoint = prepare_link(cid)
    print("Starting FRR", flush=True)
    record = {
        "eos_image": GUEST,
        "sonic_image": IMAGE,
        "plan_sha256": PLAN_SHA,
        "network": "none",
        "config_db_applied": False,
    }
    with sonic.routing_stack(aligned) as (fr, ready):
        (root / "frr.cfg").write_text(ready)
        record["before"] = wait(cid, fr, False, 5)
        for phase in ("connected", "recovered"):
            print(phase, flush=True)
            record[phase] = exchange(cid, fr, endpoint)
            print("Replies", record[phase]["echo_replies"], record[phase]["frames"], flush=True)
            if phase == "connected":
                print("Silent link", flush=True)
                record["silent"] = wait(cid, fr, False, 85)
    record["finished_utc"] = dt.datetime.now(dt.timezone.utc).isoformat()
    record["sha256"] = {
        f: sha256((root / f).read_bytes()).hexdigest() for f in ("eos.json", "eos.cfg", "frr.cfg")
    }
    with (root / "observations.json").open("x") as f:
        json.dump(record, f, indent=2)
        f.write("\n")
    from lab.extranet.review import verify

    verify(root, original)


def interrupted(*_):
    raise SystemExit("Interrupted Ethernet trial")


if __name__ == "__main__":
    os.umask(0o077)
    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGALRM, interrupted)
    signal.alarm(590)
    trial(sys.argv[1], Path(sys.argv[2]), sys.argv[3])
