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
CONTROL = "static-control.json"
CONTROL_SHA = "22c6965799f5b5e5014d366f534b347fb4ac8965569a39dcdfa1e4e59b5c2932"
HASHES = {
    "config_db.json": "9d08cdb9e1942bcf067b377a90fd2ddc6b87f408fcc31fa8a32384022b2969b7",
    "config_db-tagged.json": "99f15549120f453ba4e83084056fcbd1c61f8ae7ae81ba69104fed53a1e00128",
    "frr.conf": "34c8caa77dd633e5b80f51e6da10f2b80c67d0215b8fb2e79aec9ba5332cdb7c",
    "frr-tagged.conf": "d2599dcc8f381d4621334efa718eeb87f125479b8721a04dd45269bee8ce6fb5",
}


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def inputs(split_unified=False, *, routing_control=False):
    require(IMAGE == "sha256:dd6f7b5f5c96daf6bf7c4ad39420b291f21a09178dff1e4865166fe00a180934")
    require(digest(BOOT) == "36dab10873e865b1a04bb8bb3306697d55ab16ddf08ce5578d4319fd865ac664")
    require(all(digest(INPUT / k) == v for k, v in HASHES.items()))
    metadata = {}
    if split_unified:
        require(digest(INPUT / METADATA) == METADATA_SHA)
        metadata = json.loads((INPUT / METADATA).read_text())
    controls = {}
    if routing_control:
        require(split_unified and digest(BASE / CONTROL) == CONTROL_SHA)
        controls = json.loads((BASE / CONTROL).read_text())
    result = {}
    for name in ("plain", "tagged", "withdrawn") if routing_control else ("plain", "tagged"):
        suffix = "" if name == "plain" else "-tagged"
        config = (INPUT / ("config_db" + suffix + ".json")).read_text()
        config = json.dumps({**json.loads(config), **metadata, **controls.get(name, {})})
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


def verify_control(row, boot, *, traffic=False, ipv6=False):
    """Permit the packaged zebra capability only in this isolated, pinned experiment."""
    host = row["HostConfig"]
    require(row["Image"] == IMAGE and row["State"]["Status"] == "created")
    require(row["Config"]["Entrypoint"] == ["/bin/bash"] and row["Config"]["Cmd"] == ["-ec", boot])
    require(host["NetworkMode"] == "none" and not host["Privileged"])
    require(not host["PidMode"] and host["IpcMode"] in ("private", "none"))
    forwarding = {"net.ipv4.ip_forward": "1"} if traffic else {}
    if ipv6:
        require(traffic)
        forwarding["net.ipv6.conf.all.forwarding"] = "1"
    require((host.get("Sysctls") or {}) == forwarding)
    require(not (row["Mounts"] or host["Binds"] or host["PortBindings"]))
    require(
        host["Devices"]
        == [
            {
                "PathOnHost": "/dev/net/tun",
                "PathInContainer": "/dev/net/tun",
                "CgroupPermissions": "rw",
            }
        ]
    )
    require(host["SecurityOpt"] == ["no-new-privileges"])
    require(sorted(c.removeprefix("CAP_") for c in host["CapAdd"]) == ["NET_ADMIN", "SYS_ADMIN"])
    require(host["NanoCpus"] == 1_000_000_000 and host["PidsLimit"] == 400)
    require(host["Memory"] == host["MemorySwap"] == 3 * 1024**3)


def run(
    target, *, split_unified=False, routing_control=False, traffic=False, omit_integrated=False
):
    require(not omit_integrated or traffic)
    require(not traffic or routing_control)
    plan = inputs(split_unified, routing_control=routing_control)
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
    if routing_control:
        report["input_sha256"][CONTROL] = CONTROL_SHA
        report["routing_control"] = {"cap_add": ["NET_ADMIN", "SYS_ADMIN"], "privileged": False}
    if traffic:
        sender = BASE / "traffic.py"
        report["runner_sha256"][str(sender.relative_to(ROOT))] = digest(sender)
        report["traffic"] = {
            "ip_forward": True,
            "phases": {},
            "stage_integrated_file": not omit_integrated,
        }
        probe = sender.read_text()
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
        *(["--cap-add", "SYS_ADMIN"] if routing_control else []),
        *(["--sysctl", "net.ipv4.ip_forward=1"] if traffic else []),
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
        row = owned(cid, token, LABEL)
        if routing_control:
            verify_control(row, boot, traffic=traffic)
        else:
            switch.verify(row, boot, True)
        docker("start", cid)
        before = checked()
        for stage, following in zip(["", *plan], [*plan, ""], strict=True):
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
                    *(["omit"] if omit_integrated else []),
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
            if stage and traffic:
                # Only the live state is tested. Staged files apply at the next restart.
                require(checked() == before)
                observed = json.loads(
                    docker("exec", cid, "python3", "-I", "-c", probe, stage, timeout=75)
                )
                require(checked() == before)
                report["traffic"]["phases"][stage] = observed
                if "failed" in observed:
                    raise RuntimeError("Could not complete the Ethernet probe")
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
    parser.add_argument(
        "--routing-control",
        action="store_true",
        help="Add SYS_ADMIN for packaged zebra, split-unified metadata and a static route control",
    )
    parser.add_argument(
        "--traffic",
        action="store_true",
        help="Also check the static route with fixed test packets on the guest's internal virtual links",
    )
    parser.add_argument(
        "--omit-integrated-file",
        action="store_true",
        help="With --traffic, leave frr.conf absent to test the packaged per-daemon startup path",
    )
    args = parser.parse_args()
    if args.omit_integrated_file and not args.traffic:
        parser.error("--omit-integrated-file requires --traffic")
    run(
        target,
        split_unified=args.split_unified or args.routing_control or args.traffic,
        routing_control=args.routing_control or args.traffic,
        traffic=args.traffic,
        omit_integrated=args.omit_integrated_file,
    )
