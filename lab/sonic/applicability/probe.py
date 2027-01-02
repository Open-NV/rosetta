"""Syntax-check fixed HSRP and IOS XR RPL fragments in pinned SONiC VS FRR."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PIN = json.loads((ROOT / "lab/sonic/campaign-wan-6.json").read_text())
IMAGE = PIN["image_config_id"]
CASES = Path(__file__).with_name("cases.json")
CASES_SHA = "07d058d88005979722ab8013de2abd7d14bffe3124fd7dba6c9f0d2321c30f5f"
NAME = "opennv-rosetta-lab"
OWNER = "opennv.rosetta.sonic.applicability"
LIMITATION = (
    "Pinned SONiC VS packaged FRR parser only; this says nothing about other distributions, "
    "SONiC integration, CONFIG_DB, daemon operation, neighbors, or forwarding."
)

GUEST = r"""
import json,subprocess,sys,tempfile
results=[]
for config in json.loads(sys.argv[1]):
    with tempfile.NamedTemporaryFile(mode='w',suffix='.conf') as tmp:
        tmp.write(config)
        tmp.flush()
        proc=subprocess.run(['/usr/bin/vtysh','-C','-f',tmp.name],timeout=9,
                            capture_output=True,stdin=subprocess.DEVNULL)
        out=(proc.stdout+proc.stderr).lower()
        results.append({'exit':proc.returncode,
                        'unknown_command':b'unknown command' in out,
                        'diagnostic':bool(out.strip())})
print(json.dumps({'results':results}))
"""


def docker(*args, timeout=15):
    result = subprocess.run(
        ["docker", *args],
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
        stdin=subprocess.DEVNULL,
    )
    if result.returncode:
        raise RuntimeError("Docker operation failed: " + args[0])
    return result.stdout.strip()


def require(ok):
    if not ok:
        raise ValueError("Unexpected probe boundary or report")


def verify_container(container, run):
    (row,) = json.loads(docker("inspect", container))
    host = row["HostConfig"]
    require(row["Name"] == "/" + NAME and row["Id"] == container and row["Image"] == IMAGE)
    require(row["Config"]["Labels"].get(OWNER) == run)
    require(row["Config"]["User"] == "frr" and row["Config"]["Entrypoint"] == ["/usr/bin/python3"])
    require(host["PidsLimit"] == 32 and not host["CapAdd"] and not host["Devices"])
    require("no-new-privileges" in host["SecurityOpt"])
    require(host["NetworkMode"] == "none" and not host["Privileged"] and host["ReadonlyRootfs"])
    require(host["NanoCpus"] == 500000000 and host["Memory"] == host["MemorySwap"] == 512 * 1024**2)
    require(not host["PortBindings"] and not host["Binds"] and not row["Mounts"])
    require(set(host["Tmpfs"]) == {"/tmp"} and host["CapDrop"] == ["ALL"])


def check_report(report, size):
    require(set(report) == {"results"})
    require(isinstance(report["results"], list) and len(report["results"]) == size)
    for row in report["results"]:
        require(set(row) == {"exit", "diagnostic", "unknown_command"})
        require(type(row["exit"]) is int and 0 <= row["exit"] <= 255)
        require(type(row["diagnostic"]) is bool and type(row["unknown_command"]) is bool)


def accepted(case, result):
    if case["expect_syntax"] is True:
        return result == {"exit": 0, "diagnostic": False, "unknown_command": False}
    return result == {"exit": 2, "diagnostic": True, "unknown_command": True}


def probe():
    raw = CASES.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    require(digest == CASES_SHA)
    cases = json.loads(raw)
    require(len(cases) == 6 and len({case["id"] for case in cases}) == len(cases))
    require(all(set(case) == {"id", "feature", "native", "expect_syntax"} for case in cases))
    require(
        all(
            isinstance(case["native"], str) and type(case["expect_syntax"]) is bool
            for case in cases
        )
    )
    require(IMAGE == "sha256:dd6f7b5f5c96daf6bf7c4ad39420b291f21a09178dff1e4865166fe00a180934")
    require(not docker("ps", "--all", "--filter", "name=^/" + NAME + "$", "--format", "{{.ID}}"))
    run = uuid.uuid4().hex
    cid = docker(
        "create",
        "--pull",
        "never",
        "--platform",
        "linux/amd64",
        "--name",
        NAME,
        "--label",
        OWNER + "=" + run,
        "--network",
        "none",
        "--cpus",
        "0.5",
        "--memory",
        "512m",
        "--memory-swap",
        "512m",
        "--user",
        "frr",
        "--group-add",
        "frrvty",
        "--read-only",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges",
        "--pids-limit",
        "32",
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,nodev,size=8m",
        "--entrypoint",
        "/usr/bin/python3",
        IMAGE,
        "-I",
        "-c",
        GUEST,
        json.dumps([case["native"] for case in cases]),
    )
    require(re.fullmatch(r"[a-f0-9]{64}", cid) is not None)
    report = None
    try:
        verify_container(cid, run)
        report = json.loads(docker("start", "--attach", cid, timeout=100))
        check_report(report, len(cases))
    finally:
        (row,) = json.loads(docker("inspect", cid))
        require(row["Id"] == cid and row["Config"]["Labels"].get(OWNER) == run)
        docker("rm", "--force", cid)
    results = report["results"]
    return {
        "captured_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "results": {case["id"]: result for case, result in zip(cases, results, strict=True)},
        "matched": all(accepted(case, result) for case, result in zip(cases, results, strict=True)),
        "build": PIN["build_label"],
        "image_config_id": IMAGE,
        "archive_sha256": PIN["artifact_sha256"],
        "cases_sha256": digest,
        "network": "none",
        "cpu_limit": 0.5,
        "memory_mib": 512,
        "read_only_root": True,
        "image_user": "frr",
        "entrypoint": "python3 isolated mode",
        "command": "vtysh -C -f",
        "config_db_applied": False,
        "routing_daemons_started": False,
        "traffic_generated": False,
        "scope_limit": LIMITATION,
    }


if __name__ == "__main__":
    try:
        result = probe()
    except (ValueError, KeyError, TypeError, OSError, RuntimeError, subprocess.SubprocessError):
        sys.exit(
            "SONiC VS FRR applicability syntax probe failed. Check the pinned image, lab slot, and isolation."
        )
    target = (
        Path(os.environ.get("ROSETTA_CACHE_DIR", Path.home() / "Library/Caches/opennv-rosetta"))
        / "sonic-applicability"
    )
    target.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (target / ("sonic-applicability-" + uuid.uuid4().hex + ".json")).open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
        path = stream.name
    print(path)
    if not result["matched"]:
        sys.exit("One or more FRR syntax results differed from the fixed expectation.")
