"""Compare six stored PortChannels with the live services on a single isolated guest."""

import hashlib
import json
import signal
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from lab.sonic.acl_redirect import run as switch
from lab.sonic.frr_lab import owned
from lab.sonic.rip.probe import IMAGE, NAME, PIN, docker, require
from opennv_rosetta import parse, translate

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
BOOT = switch.BASE / "boot.sh"
LABEL = "opennv.rosetta.sonic.lag"
INPUT = BASE / "ports.json"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inputs():
    require(IMAGE == "sha256:dd6f7b5f5c96daf6bf7c4ad39420b291f21a09178dff1e4865166fe00a180934")
    require(digest(BOOT) == "36dab10873e865b1a04bb8bb3306697d55ab16ddf08ce5578d4319fd865ac664")
    require(digest(INPUT) == "7faa47eb81272970a0fe365e64131511a8e8d54aa9645cef389338069fcdfe14")
    plan = json.loads(INPUT.read_bytes())
    require(json.loads(translate("sonic", parse("sonic", json.dumps(plan)))) == plan)
    return plan


def hashes():
    paths = (
        INPUT,
        BOOT,
        BASE / "guest.py",
        BASE / "run.py",
        switch.BASE / "run.py",
        ROOT / "lab/sonic/rip/probe.py",
        ROOT / "lab/sonic/frr_lab.py",
    )
    return {str(path.relative_to(ROOT)): digest(path) for path in paths}


def trial(directory):
    plan = inputs()
    require(not docker("ps", "--all", "--filter", "name=^/" + NAME + "$", "--format", "{{.ID}}"))
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    token = uuid.uuid4().hex
    boot = BOOT.read_text()
    worker = (BASE / "guest.py").read_text()
    record = {
        "started": datetime.now(timezone.utc).isoformat(),
        "build": PIN["build_label"],
        "archive_sha256": PIN["artifact_sha256"],
        "image_config_id": IMAGE,
        "source_revision": PIN["source_revision"],
        "inputs_sha256": hashes(),
        "network": "none",
        "peer_lacp_responses": False,
        "forwarding_tested": False,
        "removed": False,
        "complete": False,
    }
    cid = docker(
        "create",
        "--platform",
        "linux/amd64",
        "--name",
        NAME,
        "--pull",
        "never",
        "--label",
        LABEL + "=" + token,
        "--network",
        "none",
        "--cap-add",
        "NET_ADMIN",
        "--security-opt",
        "no-new-privileges",
        "--cpus",
        "1",
        "--memory",
        "3g",
        "--memory-swap",
        "3g",
        "--pids-limit",
        "400",
        "--device",
        "/dev/net/tun:/dev/net/tun:rw",
        "--entrypoint",
        "/bin/bash",
        IMAGE,
        "-ec",
        boot,
    )
    try:
        switch.verify(owned(cid, token, LABEL), boot, True)
        docker("start", cid)
        out = docker("exec", cid, "python3", "-I", "-c", worker, json.dumps(plan), timeout=300)
        require(owned(cid, token, LABEL)["State"]["Running"])
        record["observation"] = json.loads(out)
        record["complete"] = "removed_groups" in record["observation"]
    finally:
        owned(cid, token, LABEL)
        docker("rm", "--force", cid, timeout=40)
        require(not docker("ps", "--all", "--filter", "id=" + cid, "--format", "{{.ID}}"))
        record["removed"] = True
        record["finished"] = datetime.now(timezone.utc).isoformat()
        (directory / "trial.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
    require(record["complete"])
    print("Sampled the switch and removed the guest.")


if __name__ == "__main__":

    def stop(*_):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    require(len(sys.argv) == 2)
    trial(Path(sys.argv[1]))
