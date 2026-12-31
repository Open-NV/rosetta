"""Fixed FRR CLI dry runs, with no switch daemons, host mounts or network access."""

from __future__ import annotations

import argparse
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
OWNER = "opennv.rosetta.sonic.rip"
CASES_SHA = "72b26afc7d5c0597e609d2e0a0a15be28123f096dc9fcd08aca35086a93b1fc9"
FPM_CASES = CASES.with_name("fpm-cases.json")
FPM_SHA = "ee562f67bfb45848264de50c6deedc52fc962d87ecde32d274d662ef270d29d4"
GUEST = r"""
import json,os,subprocess,sys,tempfile
from pathlib import Path

defaults=Path('/etc/frr/daemons').read_text().splitlines()
flags={}
for name in ('ripd','ripngd'):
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
                            timeout=7,capture_output=True,stdin=subprocess.DEVNULL)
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
    require(set(report) == {"daemons", "results"} and set(report["daemons"]) == {"ripd", "ripngd"})
    for d in report["daemons"].values():
        require(set(d) == {"executable", "packaged_setting"} and type(d["executable"]) is bool)
        require(d["packaged_setting"] in ("yes", "no", "unknown"))
    require(isinstance(report["results"], list) and len(report["results"]) == size)
    for row in report["results"]:
        require(set(row) == {"exit", "diagnostic", "unknown_command"})
        require(type(row["exit"]) is int and 0 <= row["exit"] <= 255)
        require(type(row["diagnostic"]) is bool and type(row["unknown_command"]) is bool)


def accepted(case, result):
    if case["expect_syntax"] is True:
        return result == {"exit": 0, "diagnostic": False, "unknown_command": False}
    return result == {"exit": 2, "diagnostic": True, "unknown_command": True}


def probe(*, fpm=False):
    path, digest = (FPM_CASES, FPM_SHA) if fpm else (CASES, CASES_SHA)
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == digest)
    cases = json.loads(raw)
    configs = [row["native"] for row in cases]
    require(
        re.fullmatch(r"sha256:[a-f0-9]{64}", IMAGE)
        and IMAGE == "sha256:dd6f7b5f5c96daf6bf7c4ad39420b291f21a09178dff1e4865166fe00a180934"
    )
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
        json.dumps(configs),
    )
    require(re.fullmatch(r"[a-f0-9]{64}", cid))
    try:
        verify_container(cid, run)
        report = json.loads(docker("start", "--attach", cid, timeout=85))
        check_report(report, len(configs))
    finally:
        # The immutable ID and this launch's random label protect other labs.
        (row,) = json.loads(docker("inspect", cid))
        require(row["Id"] == cid and row["Config"]["Labels"].get(OWNER) == run)
        docker("rm", "--force", cid)
    results = report.pop("results")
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
        "daemons_started": False,
        "traffic_generated": False,
        **report,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fpm", action="store_true", help="Check the fixed forwarding manager cases."
    )
    args = parser.parse_args()
    try:
        report = probe(fpm=args.fpm)
    except (ValueError, KeyError, TypeError, OSError, RuntimeError, subprocess.SubprocessError):
        sys.exit("SONiC FRR dry run failed. Check the pinned image, the lab slot and isolation.")
    target = Path(
        os.environ.get("ROSETTA_CACHE_DIR", Path.home() / "Library/Caches/opennv-rosetta")
    )
    target.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (target / ("sonic-rip-" + uuid.uuid4().hex + ".json")).open("x") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print(stream.name)
    if not report["matched"]:
        sys.exit("One or more dry runs differed from the expected CLI result.")
