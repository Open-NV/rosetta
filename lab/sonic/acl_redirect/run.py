"""Run one fixed, isolated SONiC ACL installation trial, then remove its guest."""

import hashlib
import json
import re
import signal
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from lab.sonic.frr_lab import owned
from lab.sonic.rip.probe import IMAGE, NAME, PIN, docker, require
from opennv_rosetta import parse, translate

BASE = Path(__file__).resolve().parent
LABEL = "opennv.rosetta.sonic.acl-redirect"
PLAN = BASE / "cases.json"


def inputs():
    require(IMAGE == "sha256:dd6f7b5f5c96daf6bf7c4ad39420b291f21a09178dff1e4865166fe00a180934")
    plan = json.loads(PLAN.read_text())
    for fragment in [plan["interfaces"], *plan["policies"].values()]:
        require(json.loads(translate("sonic", parse("sonic", json.dumps(fragment)))) == fragment)
    return plan


def digests():
    return {
        name: hashlib.sha256((BASE / name).read_bytes()).hexdigest()
        for name in ("boot.sh", "guest.py", "run.py", "cases.json")
    }


def verify(row, boot, linked):
    host = row["HostConfig"]
    require(row["Image"] == IMAGE and row["State"]["Status"] == "created")
    require(row["Config"]["Entrypoint"] == ["/bin/bash"] and row["Config"]["Cmd"] == ["-ec", boot])
    require(host["NetworkMode"] == "none" and not host["Privileged"])
    require(not (row["Mounts"] or host["Binds"] or host["PortBindings"]))
    tun = {
        "PathOnHost": "/dev/net/tun",
        "PathInContainer": "/dev/net/tun",
        "CgroupPermissions": "rw",
    }
    require((host["Devices"] or []) == ([tun] if linked else []))
    require(host["SecurityOpt"] == ["no-new-privileges"])
    require([v.removeprefix("CAP_") for v in host["CapAdd"]] == ["NET_ADMIN"])
    require(host["NanoCpus"] == 1_000_000_000 and host["PidsLimit"] == 400)
    require(host["Memory"] == host["MemorySwap"] == 3 * 1024**3)


def trial(plan, linked):
    require(not docker("ps", "--all", "--filter", "name=^/" + NAME + "$", "--format", "{{.ID}}"))
    token = uuid.uuid4().hex
    boot = (BASE / "boot.sh").read_text()
    worker = (BASE / "guest.py").read_text()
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
        *(["--device", "/dev/net/tun:/dev/net/tun:rw"] if linked else []),
        "--entrypoint",
        "/bin/bash",
        IMAGE,
        "-ec",
        boot,
    )
    require(re.fullmatch("[0-9a-f]{64}", cid))
    try:
        verify(owned(cid, token, LABEL), boot, linked)
        docker("start", cid)
        cmd = ["docker", "exec", cid, "python3", "-I", "-c", worker, json.dumps(plan)]
        result = subprocess.run(
            cmd, timeout=325, capture_output=True, text=True, stdin=subprocess.DEVNULL
        )
        if result.returncode:
            diagnostic = result.stderr.strip().splitlines()[-1:]
            raise RuntimeError("Guest probe failed " + str(diagnostic))
        require(owned(cid, token, LABEL)["State"]["Running"])
        return json.loads(result.stdout)
    finally:
        owned(cid, token, LABEL)
        docker("rm", "--force", cid, timeout=40)
        require(not docker("ps", "--all", "--filter", "id=" + cid, "--format", "{{.ID}}"))


def run(directory, *, linked=False):
    plan = inputs()
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    start = datetime.now(timezone.utc)
    result = trial(plan, linked)
    record = {
        "started": start.isoformat(),
        "finished": datetime.now(timezone.utc).isoformat(),
        "build": PIN["build_label"],
        "archive_sha256": PIN["artifact_sha256"],
        "image_config_id": IMAGE,
        "source_revision": PIN["source_revision"],
        "inputs_sha256": digests(),
        "network": "none",
        "tap": linked,
        "removed": True,
        "forwarding_tested": False,
        "observation": result,
    }
    (directory / "trial.json").write_text(json.dumps(record, sort_keys=True, indent=2) + "\n")
    print("Removed isolated SONiC guest.")
    for step in result["steps"]:
        print(step["step"], list(step["rule_status"].values()), len(step["entries"]))


if __name__ == "__main__":

    def stop(*_):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    require(len(sys.argv) == 2 or (len(sys.argv) == 3 and sys.argv[2] == "--linked"))
    run(Path(sys.argv[1]), linked=len(sys.argv) == 3)
