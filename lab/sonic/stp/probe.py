"""Measure STP services before and after a fixed CONFIG_DB write in a disposable VS guest."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import time
import uuid
from pathlib import Path

IMAGE = "sha256:dd6f7b5f5c96daf6bf7c4ad39420b291f21a09178dff1e4865166fe00a180934"
SAMPLE = Path(__file__).resolve().parents[3] / "fixtures/devices/stp/sonic-pvst.json"
DIGEST = "350b4bc75f55abd4a69f10f7ae3977c5a399439b9fb1de96f7f42b524671a69f"
NAMES = {"stpmgrd", "stpd", "stpsyncd", "mstpd"}
SERVICES = NAMES | {"start.sh", "orchagent", "redis-server", "lldpd"}
CONFIGURE = """
set -eu
umask 077
payload=$(mktemp /tmp/rosetta-stp-XXXXXXXX.json)
trap 'rm -f "$payload"' EXIT
cat > "$payload"
timeout 30s sonic-cfggen -j "$payload" --write-to-db >/dev/null
"""
SOCKET = "/var/run/redis/redis.sock"


def docker(*args, payload=None):
    return subprocess.run(
        ["docker", *args], input=payload, capture_output=True, timeout=60, check=True
    ).stdout.decode()


def inspect(cid):
    info = json.loads(docker("inspect", cid))[0]
    cfg = info["HostConfig"]
    if (
        info["Id"] != cid
        or info["Image"] != IMAGE
        or cfg["NetworkMode"] != "none"
        or cfg["Privileged"]
        or info["Mounts"]
        or cfg["Memory"] != 3 * 1024**3
        or cfg["NanoCpus"] != 10**9
    ):
        raise RuntimeError("Unexpected image, ownership or isolation settings")
    return info


def snapshot(cid):
    inspect(cid)
    # supervisorctl returns nonzero when a configured program has exited.
    full = docker("exec", cid, "sh", "-c", "supervisorctl status || true")
    states = {}
    for line in full.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0] in SERVICES:
            if parts[1] not in {
                "STOPPED",
                "STARTING",
                "RUNNING",
                "BACKOFF",
                "STOPPING",
                "EXITED",
                "FATAL",
                "UNKNOWN",
            }:
                raise ValueError("Unexpected supervisor state")
            states[parts[0]] = parts[1]
    if states.get("redis-server") != "RUNNING":
        raise RuntimeError("This experiment requires Redis")
    processes = docker("exec", cid, "ps", "-eo", "comm=").split()
    if "redis-server" not in processes:
        raise RuntimeError("Process listing did not include Redis")
    executables = docker(
        "exec",
        cid,
        "sh",
        "-c",
        "for x in stpmgrd stpd stpsyncd mstpd; do if command -v $x >/dev/null; then echo $x; fi; done",
    ).split()
    db = {}
    for table, number in (("APPL_DB", 0), ("CONFIG_DB", 4), ("STATE_DB", 6)):
        names = docker(
            "exec", cid, "redis-cli", "-s", SOCKET, "-n", str(number), "--scan", "--pattern", "STP*"
        ).splitlines()
        if any(not key.startswith("STP") for key in names):
            raise RuntimeError("Invalid STP key scan")
        db[table] = len(set(names))
    return {
        "supervisor": states,
        "processes": sorted(NAMES.intersection(processes)),
        "executables": sorted(NAMES.intersection(executables)),
        "stp_key_counts": db,
    }


def readback(cid, expected):
    actual = json.loads(docker("exec", cid, "sonic-cfggen", "-d", "--print-data"))
    return {
        table: {
            name: {
                key: actual.get(table, {}).get(name, {}).get(key) == value
                for key, value in row.items()
            }
            for name, row in rows.items()
        }
        for table, rows in expected.items()
    }


def main():
    payload = SAMPLE.read_bytes()
    if hashlib.sha256(payload).hexdigest() != DIGEST:
        raise ValueError("Use the fixed VLAN 53 example")
    label = json.loads(docker("image", "inspect", IMAGE))[0]["Config"]["Labels"]["Tag"]
    if label != "master.1318746-cbd805516":
        raise ValueError("Unexpected VS build")
    name = "opennv-rosetta-sonic-stp-" + uuid.uuid4().hex[:10]
    cid = docker(
        "create",
        "--pull",
        "never",
        "--name",
        name,
        "--platform",
        "linux/amd64",
        "--network",
        "none",
        "--cpus",
        "1",
        "--memory",
        "3g",
        "--memory-swap",
        "3g",
        IMAGE,
    ).strip()
    if not re.fullmatch("[a-f0-9]{64}", cid):
        raise RuntimeError("Invalid Docker identifier")
    try:
        info = inspect(cid)
        if info["Name"] != "/" + name:
            raise RuntimeError("Unexpected guest name")
        docker("start", cid)
        time.sleep(45)
        before = snapshot(cid)
        docker("exec", "-i", cid, "sh", "-c", CONFIGURE, payload=payload)
        time.sleep(15)
        after = snapshot(cid)
        match = readback(cid, json.loads(payload))
    finally:
        docker("rm", "--force", cid)
        if docker("ps", "-aq", "--filter", "id=" + cid).strip():
            raise RuntimeError("Test guest still present")
    result = {
        "schema": "opennv-rosetta-sonic-stp-service/v1",
        "build": label,
        "image": IMAGE,
        "input_sha256": DIGEST,
        "network": "none",
        "removed": True,
        "privileged": False,
        "before": before,
        "after": after,
        "fields_match": match,
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
