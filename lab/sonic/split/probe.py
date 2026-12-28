"""Syntax-check packaged FRR routing fragments in a disposable SONiC VS image."""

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
NAME = "opennv-rosetta-lab"
PIN = json.loads((ROOT / "lab/sonic/campaign-wan-6.json").read_text())
IMAGE = PIN["image_config_id"]
CASES = Path(__file__).with_name("cases.json")
OWNER = "opennv.rosetta.sonic.split"
CASES_SHA = "fc5848bde0d5530d3eddaa294003687b8688c9e865cf433cb14a3f6fecfe87ce"
FEATURE_DAEMONS = {
    "OSPFv3": "ospf6d",
    "IS-IS": "isisd",
    "Policy-based routing": "pbrd",
}
GUEST = r"""
import json,os,subprocess,sys,tempfile
from pathlib import Path

defaults=Path('/etc/frr/daemons').read_text().splitlines()
flags={}
names=json.loads(sys.argv[2]) if len(sys.argv)>2 else ('ospf6d','isisd','pbrd')
for name in names:
    choices=[s for s in defaults if s in (name+'=yes',name+'=no')]
    flags[name]={
        'executable':os.access('/usr/lib/frr/'+name,os.X_OK),
        'packaged_setting':choices[0].split('=')[1] if len(choices)==1 else 'unknown'
    }
results=[]
for config in json.loads(sys.argv[1]):
    with tempfile.NamedTemporaryFile(mode='w',suffix='.conf') as tmp:
        tmp.write(config)
        tmp.flush()
        proc=subprocess.run(['/usr/bin/vtysh','-C','-f',tmp.name],
                            timeout=9,capture_output=True,stdin=subprocess.DEVNULL)
        out=(proc.stdout+proc.stderr).lower()
        results.append({'exit':proc.returncode, 'unknown_command':b'unknown command' in out,
                        'diagnostic':bool(out.strip())})
print(json.dumps({'daemons':flags,'results':results}))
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


def verify_container(container, run, name=NAME, owner=OWNER):
    (row,) = json.loads(docker("inspect", container))
    host = row["HostConfig"]
    require(row["Name"] == "/" + name and row["Id"] == container and row["Image"] == IMAGE)
    require(row["Config"]["Labels"].get(owner) == run)
    require(row["Config"]["User"] == "frr" and row["Config"]["Entrypoint"] == ["/usr/bin/python3"])
    require(host["PidsLimit"] == 32 and not host["CapAdd"] and not host["Devices"])
    require("no-new-privileges" in host["SecurityOpt"])
    require(host["NetworkMode"] == "none" and not host["Privileged"] and host["ReadonlyRootfs"])
    require(host["NanoCpus"] == 500000000 and host["Memory"] == host["MemorySwap"] == 512 * 1024**2)
    require(not host["PortBindings"] and not host["Binds"] and not row["Mounts"])
    require(set(host["Tmpfs"]) == {"/tmp"} and host["CapDrop"] == ["ALL"])


def check_report(report, size, daemons=FEATURE_DAEMONS):
    require(
        set(report) == {"daemons", "results"} and set(report["daemons"]) == set(daemons.values())
    )
    for daemon in report["daemons"].values():
        require(
            set(daemon) == {"executable", "packaged_setting"} and type(daemon["executable"]) is bool
        )
        require(daemon["packaged_setting"] in ("yes", "no", "unknown"))
    require(isinstance(report["results"], list) and len(report["results"]) == size)
    for row in report["results"]:
        require(set(row) == {"exit", "diagnostic", "unknown_command"})
        require(type(row["exit"]) is int and 0 <= row["exit"] <= 255)
        require(type(row["diagnostic"]) is bool and type(row["unknown_command"]) is bool)


def accepted(case, result):
    if case["expect_syntax"] is True:
        return result == {"exit": 0, "diagnostic": False, "unknown_command": False}
    return result == {"exit": 2, "diagnostic": True, "unknown_command": True}


def run_profile(
    cases_path=CASES,
    cases_sha=CASES_SHA,
    expected_count=9,
    feature_daemons=FEATURE_DAEMONS,
    name=NAME,
    owner=OWNER,
    mode="split-frr-file-syntax-only",
):
    raw = Path(cases_path).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == cases_sha)
    cases = json.loads(raw)
    require(len(cases) == expected_count and len({case["id"] for case in cases}) == len(cases))
    require(
        all(
            case["feature"] in feature_daemons and isinstance(case["native"], str) for case in cases
        )
    )
    require(
        re.fullmatch(r"sha256:[a-f0-9]{64}", IMAGE)
        and IMAGE == "sha256:dd6f7b5f5c96daf6bf7c4ad39420b291f21a09178dff1e4865166fe00a180934"
    )
    require(not docker("ps", "--all", "--filter", "name=^/" + name + "$", "--format", "{{.ID}}"))
    run = uuid.uuid4().hex
    guest_args = [json.dumps([case["native"] for case in cases])]
    if feature_daemons != FEATURE_DAEMONS:
        guest_args.append(json.dumps(sorted(set(feature_daemons.values()))))
    cid = docker(
        "create",
        "--pull",
        "never",
        "--platform",
        "linux/amd64",
        "--name",
        name,
        "--label",
        owner + "=" + run,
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
        *guest_args,
    )
    require(re.fullmatch(r"[a-f0-9]{64}", cid))
    report = None
    try:
        verify_container(cid, run, name, owner)
        report = json.loads(docker("start", "--attach", cid, timeout=100))
        check_report(report, len(cases), feature_daemons)
    finally:
        (row,) = json.loads(docker("inspect", cid))
        require(row["Id"] == cid and row["Config"]["Labels"].get(owner) == run)
        docker("rm", "--force", cid)
    results = report.pop("results")
    matched = all(accepted(case, result) for case, result in zip(cases, results, strict=True))
    return {
        "captured_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "results": {case["id"]: result for case, result in zip(cases, results, strict=True)},
        "matched": matched,
        "build": PIN["build_label"],
        "image_config_id": IMAGE,
        "archive_sha256": PIN["artifact_sha256"],
        "cases_sha256": cases_sha,
        "network": "none",
        "cpu_limit": 0.5,
        "memory_mib": 512,
        "read_only_root": True,
        "image_user": "frr",
        "entrypoint": "python3 isolated mode",
        "command": "vtysh -C -f",
        "mode": mode,
        "config_db_applied": False,
        "routing_daemons_started": False,
        "traffic_generated": False,
        **report,
    }


def probe():
    return run_profile(cases_path=CASES, cases_sha=CASES_SHA)


if __name__ == "__main__":
    try:
        result = probe()
    except (ValueError, KeyError, TypeError, OSError, RuntimeError, subprocess.SubprocessError):
        sys.exit(
            "SONiC split-mode FRR syntax probe failed. Check the pinned image, lab slot and isolation."
        )
    target = (
        Path(os.environ.get("ROSETTA_CACHE_DIR", Path.home() / "Library/Caches/opennv-rosetta"))
        / "sonic-split"
    )
    target.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (target / ("sonic-split-" + uuid.uuid4().hex + ".json")).open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
        path = stream.name
    print(path)
    if not result["matched"]:
        sys.exit("One or more FRR syntax results differed from the expected parser outcomes.")
