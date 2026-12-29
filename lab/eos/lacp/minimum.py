"""Confirm a two-link threshold with one peer endpoint removed and restored."""

import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.lacp import invoke as lab

PLAN = "eos-lacp-minimum-v1"


def down_details(status, flags):
    # Administrative state on the two bond ports and routed state on EOS are
    # separate observations. Do not predict how the remaining member negotiates.
    try:
        port = status["interfaceStatuses"]["Port-Channel17"]
        lab.require(port["vlanInformation"]["interfaceMode"] == "routed", "port is not routed")
        line = port["lineProtocolStatus"]
        link = port["linkStatus"]
        lab.require(
            line in ("lowerLayerDown", "down") and link == "notconnect", "threshold not down"
        )
        lab.require(len(flags) == 2 and all(isinstance(v, set) for v in flags), "missing peer link")
        lab.require("UP" not in flags[0] and {"UP", "LOWER_UP"} <= flags[1], "peer link mismatch")
        return {"line_protocol": line, "link_status": link, "peer_admin_up": [3]}
    except (KeyError, TypeError) as exc:
        raise lab.peer.CheckError("invalid aggregate status") from exc


def check_down(cid):
    reply = lab.execute(
        cid, "Cli", "-p", "15", "-c", "show interfaces Port-Channel17 status | json"
    )
    values = []
    for port in lab.PORTS:
        line = lab.execute(cid, "ip", "-n", lab.NEAR, "-o", "link", "show", "dev", port)
        match = re.match(r"^\d+: " + port + r"(?:@[^:]+)?: <([^>]+)>", line)
        lab.require(match, "peer state not found")
        values.append(set(match[1].split(",")))
    return down_details(json.loads(reply), values)


def run(cid, root):
    code, config = lab.campaign.run_campaign(cid, PLAN)
    if code or not config:
        raise lab.peer.CheckError("minimum-link readback failed")
    lab.setup(cid)
    results = []
    for phase in ("both", "loss-2", "restored"):
        lab.campaign.verify_owned_container(cid)
        print("phase", phase, flush=True)
        if phase != "both":
            lab.execute(
                cid,
                "ip",
                "-n",
                lab.NEAR,
                "link",
                "set",
                "labsw2",
                "down" if phase == "loss-2" else "up",
            )
        up = phase != "loss-2"
        if up:
            before = lab.wait_for(cid, (2, 3))
        else:
            end = time.monotonic() + 42
            while True:
                try:
                    before = check_down(cid)
                    break
                except lab.peer.CheckError:
                    if time.monotonic() >= end:
                        raise
                    time.sleep(2)
        forward = lab.ping(cid, lab.FAR, "labsw4", "192.0.2.106")
        control = lab.ping(cid, lab.FAR, "labsw4", "198.51.100.1")
        result = dict(before, phase=phase, far_to_bond=forward, far_to_gateway=control)
        print(json.dumps(result, sort_keys=True), flush=True)
        lab.require(forward == (3 if up else 0) and control == 3, "unexpected probe result")
        after = lab.snapshot(cid, (2, 3)) if up else check_down(cid)
        lab.require(before == after, "aggregate changed during probe")
        results.append(result)
    report = {
        "case_set_id": PLAN,
        "config_sha256": hashlib.sha256(config.read_bytes()).hexdigest(),
        "worker_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "base_sha256": hashlib.sha256(Path(lab.__file__).read_bytes()).hexdigest(),
        "captured_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "network_mode": "none",
        "peer_namespaces": [lab.NEAR, lab.FAR],
        "peer_bond": "802.3ad",
        "min_links": 2,
        "review_interval": 0,
        "observations": results,
        "pings_per_phase": 3,
        "raw_cli_retained": False,
    }
    with (root / (config.stem + "-minimum.json")).open("x", encoding="utf8") as f:
        json.dump(report, f, indent=2)
        f.write("\n")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(2)
    os.umask(0o077)
    try:
        sys.exit(run(sys.argv[1], Path(sys.argv[2])))
    except (lab.peer.CheckError, lab.campaign.CampaignError, subprocess.TimeoutExpired) as exc:
        print(
            str(exc) if not isinstance(exc, subprocess.TimeoutExpired) else "guest step timed out",
            file=sys.stderr,
        )
        sys.exit(1)
