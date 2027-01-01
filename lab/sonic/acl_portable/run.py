"""Install and read back one fixed ACL fixture in a disposable SONiC VS guest."""

import hashlib
import json
import re
import signal
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from lab.sonic.acl_redirect.run import verify
from lab.sonic.frr_lab import container_name, owned
from lab.sonic.rip.probe import IMAGE, PIN, docker, require

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
PLAN = ROOT / "fixtures/devices/acl/sonic.json"
BOOT = BASE.parent / "acl_redirect/boot.sh"
LABEL = "opennv.rosetta.sonic.acl-portable"
NAME = container_name(LABEL)
PLAN_SHA = "f4800424482ca3b09e402d92cd00058c2c239c4ba2af7a9fac71935d8085f642"


def inputs():
    require(IMAGE == "sha256:dd6f7b5f5c96daf6bf7c4ad39420b291f21a09178dff1e4865166fe00a180934")
    raw = PLAN.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == PLAN_SHA)
    plan = json.loads(raw)
    require(set(plan) == {"ACL_TABLE", "ACL_RULE", "PORT"})
    require(set(plan["ACL_TABLE"]) == {"WEB4", "WEB6"} and len(plan["ACL_RULE"]) == 6)
    from opennv_rosetta import parse, translate
    from opennv_rosetta.openconfig import from_openconfig, to_openconfig

    text = (PLAN.parent / "ios.cfg").read_text()
    data = to_openconfig(parse("ios", text), platform="ios")
    target = from_openconfig(
        data, platform="sonic", interface_map={"GigabitEthernet0/1": "Ethernet0"}
    )
    require(json.loads(translate("sonic", target)) == plan)
    return plan


def digests():
    return {
        "boot.sh": hashlib.sha256(BOOT.read_bytes()).hexdigest(),
        "guest.py": hashlib.sha256((BASE / "guest.py").read_bytes()).hexdigest(),
        "run.py": hashlib.sha256((BASE / "run.py").read_bytes()).hexdigest(),
        "sonic.json": PLAN_SHA,
    }


def trial(plan, linked):
    require(not docker("ps", "--all", "--filter", "name=^/" + NAME + "$", "--format", "{{.ID}}"))
    token = uuid.uuid4().hex
    boot = BOOT.read_text()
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
        result = subprocess.run(
            ["docker", "exec", cid, "python3", "-I", "-c", worker, json.dumps(plan)],
            timeout=325,
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
        )
        if result.returncode:
            reason = result.stderr.strip().splitlines()[-1:]
            raise RuntimeError("Guest probe failed " + str(reason))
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
    print("CONFIG_DB: 2 ACL_TABLE rows, 6 ACL_RULE rows read back exactly.")
    print(
        "STATE_DB table statuses:",
        {k: v.get("status") for k, v in result["state_db"]["tables"].items()},
    )
    print(
        "STATE_DB rule statuses:",
        {k: v.get("status") for k, v in result["state_db"]["rules"].items()},
    )
    print("ASIC object counts:", result["asic_counts"])
    print("Forwarding tested: no.")
    print("Record:", directory / "trial.json")


if __name__ == "__main__":

    def stop(*_):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    require(len(sys.argv) == 2 or (len(sys.argv) == 3 and sys.argv[2] == "--linked"))
    run(Path(sys.argv[1]), linked=len(sys.argv) == 3)
