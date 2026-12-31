"""Restart one isolated SONiC VS guest using only its packaged service startup."""

import argparse
import hashlib
import json
import os
import re
import signal
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path

from lab.sonic.acl_redirect import run as switch
from lab.sonic.frr_lab import owned
from lab.sonic.rip.probe import IMAGE, NAME, PIN, ROOT, docker, require
from opennv_rosetta import parse, sonic_frr_rip, translate

BASE = Path(__file__).resolve().parent
INPUT = ROOT / "docs/examples/extranet-sonic"
BOOT = switch.BASE / "boot.sh"
LABEL = "opennv.rosetta.sonic.rip-startup"
METADATA = "split-unified.json"
METADATA_SHA = "b76d318af6e357aaffb041f1d13b28e87550f3960fb01caadadae620f9546093"
HASHES = {
    "config_db.json": "9d08cdb9e1942bcf067b377a90fd2ddc6b87f408fcc31fa8a32384022b2969b7",
    "config_db-tagged.json": "99f15549120f453ba4e83084056fcbd1c61f8ae7ae81ba69104fed53a1e00128",
    "frr.conf": "34c8caa77dd633e5b80f51e6da10f2b80c67d0215b8fb2e79aec9ba5332cdb7c",
    "frr-tagged.conf": "d2599dcc8f381d4621334efa718eeb87f125479b8721a04dd45269bee8ce6fb5",
}


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def inputs(split_unified=False):
    require(IMAGE == "sha256:dd6f7b5f5c96daf6bf7c4ad39420b291f21a09178dff1e4865166fe00a180934")
    require(digest(BOOT) == "36dab10873e865b1a04bb8bb3306697d55ab16ddf08ce5578d4319fd865ac664")
    require(all(digest(INPUT / k) == v for k, v in HASHES.items()))
    metadata = {}
    if split_unified:
        require(digest(INPUT / METADATA) == METADATA_SHA)
        metadata = json.loads((INPUT / METADATA).read_text())
    result = {}
    for name, suffix in (("plain", ""), ("tagged", "-tagged")):
        config = (INPUT / ("config_db" + suffix + ".json")).read_text()
        config = json.dumps({**json.loads(config), **metadata})
        frr = (INPUT / ("frr" + suffix + ".conf")).read_text()
        require(json.loads(translate("sonic", parse("sonic", config))) == json.loads(config))
        require(sonic_frr_rip.render(sonic_frr_rip.parse(frr)) == frr)
        result[name] = {"db": json.loads(config), "frr": frr}
    return result


def runners():
    paths = (
        BOOT,
        switch.BASE / "run.py",
        BASE / "run.py",
        BASE / "guest.py",
        ROOT / "lab/sonic/frr_lab.py",
        ROOT / "lab/sonic/rip/probe.py",
        ROOT / "lab/sonic/campaign-wan-6.json",
    )
    return {str(path.relative_to(ROOT)): digest(path) for path in paths}


def run(target, *, split_unified=False):
    plan = inputs(split_unified)
    require(not docker("ps", "--all", "--filter", "name=^/" + NAME + "$", "--format", "{{.ID}}"))
    target.mkdir(mode=0o700, parents=True, exist_ok=False)
    token = uuid.uuid4().hex
    boot = BOOT.read_text()
    worker = (BASE / "guest.py").read_text()
    report = {
        "build": PIN["build_label"],
        "image_config_id": IMAGE,
        "archive_sha256": PIN["artifact_sha256"],
        "runner_sha256": runners(),
        "input_sha256": {**HASHES, **({METADATA: METADATA_SHA} if split_unified else {})},
        "network": "none",
        "started": datetime.now(timezone.utc).isoformat(),
        "removed": False,
        "complete": False,
        "phases": {},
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
    require(re.fullmatch("[0-9a-f]{64}", cid))

    def checked():
        row = owned(cid, token, LABEL)
        require(row["State"]["Running"] and row["Image"] == IMAGE)
        require(row["HostConfig"]["NetworkMode"] == "none")
        return row["State"]["StartedAt"]

    try:
        switch.verify(owned(cid, token, LABEL), boot, True)
        docker("start", cid)
        before = checked()
        for stage, following in (("", "plain"), ("plain", "tagged"), ("tagged", "")):
            if stage:
                require(checked() == before)
                docker("restart", "--time", "15", cid, timeout=60)
                after = checked()
                require(after != before)
                before = after
            require(checked() == before)
            result = subprocess.run(
                [
                    "docker",
                    "exec",
                    cid,
                    "python3",
                    "-I",
                    "-c",
                    worker,
                    json.dumps(plan),
                    stage,
                    following,
                ],
                timeout=215,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
            )
            if result.returncode:
                raise RuntimeError("Startup worker did not return observations")
            require(checked() == before)
            label = stage or "baseline"
            data = json.loads(result.stdout)
            report["phases"][label] = data
            if "failed" in data:
                raise RuntimeError("Could not complete startup trial")
            require(data.get("staged", "") == following)
            print(label + " observed", flush=True)
        report["complete"] = True
    finally:
        owned(cid, token, LABEL)
        docker("rm", "--force", cid, timeout=40)
        require(not docker("ps", "--all", "--filter", "id=" + cid, "--format", "{{.ID}}"))
        report["removed"] = True
        report["finished"] = datetime.now(timezone.utc).isoformat()
        (target / "observations.json").write_text(json.dumps(report, indent=2) + "\n")


def interrupted(*_):
    raise SystemExit("Interrupted startup trial")


if __name__ == "__main__":
    os.umask(0o077)
    signal.signal(signal.SIGTERM, interrupted)
    root = Path(os.environ.get("ROSETTA_CACHE_DIR", Path.home() / "Library/Caches/opennv-rosetta"))
    target = root / ("sonic-rip-startup-" + uuid.uuid4().hex)
    print(target, flush=True)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split-unified", action="store_true")
    run(target, split_unified=parser.parse_args().split_unified)
