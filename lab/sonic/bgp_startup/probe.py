"""Collect only reviewed BGP settings from one supervised SONiC VS guest."""

import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

import redis

CONFIG = Path("/etc/sonic/config_db.json")
SUPERVISOR = Path("/etc/supervisor/conf.d/supervisord.conf")
MANAGERS = ("bgpcfgd", "frrcfgd", "vtysh_b")
SERVICES = (*MANAGERS, "start.sh", "zebra", "mgmtd", "bgpd", "staticd", "bfdd", "ospfd", "pimd")
METADATA = {
    "frr_mgmt_framework_config": "true",
    "docker_routing_config_mode": "unified",
    "use_template_render_for_restore": "false",
}


def require(ok):
    if not ok:
        raise ValueError("Unexpected SONiC supervised startup")


def command(*args, check=True):
    return subprocess.run(
        args, capture_output=True, timeout=15, check=check, text=True, stdin=subprocess.DEVNULL
    ).stdout


def wait_ready():
    dbs = [
        redis.Redis(
            unix_socket_path="/var/run/redis/redis.sock",
            db=i,
            decode_responses=True,
            socket_timeout=3,
        )
        for i in (4, 2)
    ]
    deadline = time.monotonic() + 110
    while time.monotonic() < deadline:
        try:
            if (
                dbs[0].get("CONFIG_DB_INITIALIZED") == "1"
                and dbs[1].hlen("COUNTERS_PORT_NAME_MAP") == 32
            ):
                return
        except redis.RedisError:
            pass
        time.sleep(1)
    raise TimeoutError("Switch initialization")


def sample(candidate, expected):
    states = {}
    for line in command("supervisorctl", "status", check=False).splitlines():
        fields = line.split()
        if len(fields) > 1 and fields[0] in SERVICES:
            require(
                fields[1]
                in "STOPPED STARTING RUNNING BACKOFF STOPPING EXITED FATAL UNKNOWN".split()
            )
            states[fields[0]] = fields[1]
    stored = json.loads(command("sonic-cfggen", "-d", "--print-data"))
    config = command("vtysh", "-c", "show running-config")
    require(
        "Current configuration:" in config
        and not any(line.startswith("%") for line in config.splitlines())
    )
    active = [
        line.strip()
        for line in config.splitlines()
        if line.strip().startswith(
            (
                "router bgp ",
                "bgp router-id ",
                "neighbor ",
                "address-family ",
                "exit-address-family",
                "route-map ",
                "match ",
                "ip prefix-list ",
                "ipv6 prefix-list ",
            )
        )
    ]
    metadata = stored["DEVICE_METADATA"]["localhost"]
    return {
        "services": states,
        "matching_tables": sorted(
            key for key, rows in candidate.items() if stored.get(key) == rows
        ),
        "metadata_matches": all(metadata.get(k) == v for k, v in METADATA.items()),
        "active": [line for line in active if line in expected],
        "other_policy_lines": sum(line not in expected for line in active),
        "complete_match": active == expected,
    }


def main(stage, raw, expected, report):
    require(stage in ("initial", "restart"))
    candidate = json.loads(raw)
    report["phase"] = "ready"
    wait_ready()
    report["registered"] = [
        name for name in MANAGERS if "[program:" + name + "]" in SUPERVISOR.read_text().splitlines()
    ]
    report["supervisor_sha256"] = hashlib.sha256(SUPERVISOR.read_bytes()).hexdigest()
    report["phase"] = "sample"
    report["samples"] = []
    for delay in (12, 12):
        time.sleep(delay)
        report["samples"].append(sample(candidate, expected))
    if stage == "initial":
        report["phase"] = "stage"
        require(
            CONFIG.is_file()
            and not CONFIG.is_symlink()
            and not Path("/var/sonic/config_db.json").exists()
        )
        saved = json.loads(CONFIG.read_text())
        require(all(not saved.get(key) for key in candidate))
        require(all(not row["active"] and not row["matching_tables"] for row in report["samples"]))
        saved["DEVICE_METADATA"]["localhost"].update(METADATA)
        saved.update(candidate)
        CONFIG.write_text(json.dumps(saved, indent=2) + "\n")
        require(json.loads(CONFIG.read_text()) == saved)
    report["phase"] = "observed"


if __name__ == "__main__":
    result = {}
    try:
        main(sys.argv[1], sys.argv[2], json.loads(sys.argv[3]), result)
    except Exception as error:
        result["error"] = type(error).__name__
        if isinstance(error, subprocess.CalledProcessError):
            result["program"] = error.cmd[0]
    print(json.dumps(result))
