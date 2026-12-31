"""Run one fixed, isolated SONiC host port filter trial, then remove its guest."""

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
from lab.sonic.frr_lab import owned
from lab.sonic.rip.probe import IMAGE, NAME, PIN, docker, require
from opennv_rosetta import parse, translate

BASE = Path(__file__).resolve().parent
LABEL = "opennv.rosetta.sonic.first-hop"
BOOT = BASE.parent / "acl_redirect" / "boot.sh"
PLAN = BASE / "plan.json"
CASES = BASE.parents[2] / "fixtures" / "research" / "sonic.json"


def inputs():
    require(IMAGE == "sha256:dd6f7b5f5c96daf6bf7c4ad39420b291f21a09178dff1e4865166fe00a180934")
    plan = json.loads(PLAN.read_text())
    rows = {row["id"]: row["native"] for row in json.loads(CASES.read_text())}
    cases = {}
    for key in plan["cases"]:
        text = rows[key]
        cases[key] = json.loads(text)
        require(set(cases[key]) == {"ACL_TABLE", "ACL_RULE"})
        require(json.loads(translate("sonic", parse("sonic", text))) == cases[key])
    require(len(cases) == len(plan["cases"]))
    return {"ports": plan["ports"], "cases": cases}


def digests():
    sources = {
        str(p.relative_to(BASE.parent)): p.read_bytes()
        for p in (BOOT, BOOT.with_name("run.py"), PLAN, BASE / "guest.py", BASE / "run.py")
    }
    sources["policies"] = json.dumps(inputs()["cases"], sort_keys=True).encode()
    return {k: hashlib.sha256(v).hexdigest() for k, v in sources.items()}


def trial(plan):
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
        "--device",
        "/dev/net/tun:/dev/net/tun:rw",
        "--entrypoint",
        "/bin/bash",
        IMAGE,
        "-ec",
        boot,
    )
    require(re.fullmatch("[0-9a-f]{64}", cid))
    try:
        verify(owned(cid, token, LABEL), boot, True)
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


def run(directory):
    plan = inputs()
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    start = datetime.now(timezone.utc)
    result = trial(plan)
    record = {
        "started": start.isoformat(),
        "finished": datetime.now(timezone.utc).isoformat(),
        "build": PIN["build_label"],
        "archive_sha256": PIN["artifact_sha256"],
        "image_config_id": IMAGE,
        "source_revision": PIN["source_revision"],
        "inputs_sha256": digests(),
        "network": "none",
        "tap": True,
        "removed": True,
        "forwarding_tested": False,
        "observation": result,
    }
    (directory / "trial.json").write_text(json.dumps(record, sort_keys=True, indent=2) + "\n")
    print("Removed isolated SONiC guest.")
    for step in result["steps"]:
        print(step["id"], list(step["rule_status"].values()), len(step["entries"]))


if __name__ == "__main__":

    def stop(*_):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    require(len(sys.argv) == 2)
    run(Path(sys.argv[1]))
