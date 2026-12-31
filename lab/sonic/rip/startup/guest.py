"""Run only inside the disposable SONiC VS test guest. Emit selected observations only."""

import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

CONFIG = Path("/etc/sonic/config_db.json")
ROUTING = Path("/etc/frr/frr.conf")
DAEMONS = ("mgmtd", "zebra", "staticd", "bgpd", "ripd", "ripngd")
SERVICES = ("start.sh", "redis-server", "syncd", "orchagent", "intfmgrd", *DAEMONS)
STATES = ("STOPPED", "STARTING", "RUNNING", "BACKOFF", "STOPPING", "EXITED", "FATAL", "UNKNOWN")
PORTS = ("Ethernet0", "Ethernet4", "Ethernet0.217")
LINKS = {
    "Ethernet0": "192.0.2.2/30",
    "Ethernet4": "203.0.113.1/24",
    "Ethernet0.217": "192.0.2.2/30",
}


def require(test):
    if not test:
        raise ValueError("Unexpected SONiC lab state")


def command(*args):
    proc = subprocess.run(
        args, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=15
    )
    return proc.returncode, proc.stdout


def services():
    _, output = command("supervisorctl", "status")
    states = {}
    for line in output.splitlines():
        fields = line.split()
        if len(fields) > 1 and fields[0] in SERVICES and fields[1] in STATES:
            states[fields[0]] = fields[1]
    return states


def read_file(plans):
    if not ROUTING.exists():
        return "absent"
    return next(
        (key for key, value in plans.items() if ROUTING.read_text() == value["frr"]), "other"
    )


def diagnostics(config):
    """Keep only fixed observations. Never export system logs or arbitrary metadata."""
    values = {}
    for field, options in (
        ("docker_routing_config_mode", ("unified", "split-unified", "split", "separated")),
        ("frr_mgmt_framework_config", ("true", "false")),
    ):
        value = config.hget("DEVICE_METADATA|localhost", field)
        values[field] = value if value in options else ("absent" if value is None else "other")
    result = {"metadata": values}
    log = Path("/var/log/syslog")
    if log.is_file() and not log.is_symlink():
        with log.open("rb") as stream:
            stream.seek(max(0, log.stat().st_size - 2**20))
            lines = [line.lower() for line in stream if b"zebra" in line.lower()]
        result["zebra_log"] = {
            "seen": bool(lines),
            "privs_init": any(b"privs_init" in line for line in lines),
            "operation_not_permitted": any(b"operation not permitted" in line for line in lines),
            "permission_denied": any(b"permission denied" in line for line in lines),
            "cap_sys_admin": any(b"cap_sys_admin" in line for line in lines),
        }
    return result


def sample(db, plans):
    config, app, counters = db
    result = {"services": services(), "frr_file": read_file(plans)}
    result.update(diagnostics(config))
    result["initialized"] = config.get("CONFIG_DB_INITIALIZED") == "1"
    result["mapped_ports"] = counters.hlen("COUNTERS_PORT_NAME_MAP")
    result["config"] = {}
    result["linux_ipv4"] = []
    result["oper_up"] = []
    rc, raw = command("ip", "-j", "-4", "address", "show")
    require(rc == 0)
    live = {
        link["ifname"]: {f"{ip['local']}/{ip['prefixlen']}" for ip in link.get("addr_info", [])}
        for link in json.loads(raw)
    }
    for name in PORTS:
        table = "VLAN_SUB_INTERFACE" if "." in name else "INTERFACE"
        marker = table + "|" + name
        key = marker if "." in name else "PORT|" + name
        status = config.hget(key, "admin_status")
        result["config"][name] = {
            "admin": status if status in ("up", "down") else "unobserved",
            "interface": bool(config.exists(marker)),
            "prefix": bool(config.exists(marker + "|" + LINKS[name])),
        }
        if LINKS[name] in live.get(name, set()):
            result["linux_ipv4"].append(name)
        if app.hget("PORT_TABLE:" + name, "oper_status") == "up":
            result["oper_up"].append(name)
    processes = set()
    for p in Path("/proc").glob("[0-9]*/comm"):
        try:
            processes.add(p.read_text().strip())
        except ProcessLookupError:
            continue
        except FileNotFoundError:
            continue
    result["processes"] = sorted(set(DAEMONS) & processes)
    rc, names = command("vtysh", "-c", "show daemons")
    result["daemon_query_ok"] = rc == 0
    result["responding"] = sorted(set(names.split()) & set(DAEMONS)) if rc == 0 else []
    rc, config_text = command("vtysh", "-c", "show running-config")
    result["running_query_ok"] = rc == 0 and any(
        line.strip() == "end" for line in config_text.splitlines()
    )
    result["rip_sections"] = [
        kind for kind in ("rip", "ripng") if "router " + kind in config_text.splitlines()
    ]
    result["prefix_rules"] = sum(
        line.startswith("ip prefix-list ") and line in config_text.splitlines()
        for line in plans["plain"]["frr"].splitlines()
    )
    return result


def stage(plans, name, previous):
    """Change the two startup files in this guest. Do not touch the live services."""
    require(CONFIG.is_file() and not CONFIG.is_symlink() and not ROUTING.is_symlink())
    require(not Path("/var/sonic/config_db.json").exists())
    saved = json.loads(CONFIG.read_text())
    if previous:
        require(read_file(plans) == previous)
        for table in ("INTERFACE", "VLAN_SUB_INTERFACE"):
            for key in plans[previous]["db"].get(table, {}):
                del saved[table][key]
            if table in saved and not saved[table]:
                del saved[table]
    else:
        require(not ROUTING.exists() or not ROUTING.read_text().strip())
    for table, rows in plans[name]["db"].items():
        for key, values in rows.items():
            if table == "DEVICE_METADATA":
                require(
                    key == "localhost"
                    and values
                    == {
                        "docker_routing_config_mode": "split-unified",
                        "frr_mgmt_framework_config": "false",
                    }
                )
                saved[table][key].update(values)
            elif table == "PORT":
                saved[table][key].update(values)
            else:
                require(key not in saved.setdefault(table, {}))
                saved[table][key] = values
    CONFIG.write_text(json.dumps(saved, indent=2) + "\n")
    ROUTING.write_text(plans[name]["frr"])
    require(read_file(plans) == name and json.loads(CONFIG.read_text()) == saved)


def run(plans, previous, following):
    import redis

    require(Path("/.dockerenv").is_file() and Path("/dev/net/tun").is_char_device())
    require(command("ip", "route", "show", "default") == (0, ""))
    require(set(plans) == {"plain", "tagged"})
    require((previous, following) in (("", "plain"), ("plain", "tagged"), ("tagged", "")))
    db = [
        redis.Redis(
            unix_socket_path="/var/run/redis/redis.sock",
            db=i,
            decode_responses=True,
            socket_timeout=4,
        )
        for i in (4, 0, 2)
    ]
    deadline = time.monotonic() + 110
    while True:
        try:
            if (
                db[0].get("CONFIG_DB_INITIALIZED") == "1"
                and db[2].hlen("COUNTERS_PORT_NAME_MAP") == 32
            ):
                break
        except redis.RedisError:
            pass
        if time.monotonic() > deadline:
            return {"failed": "startup", "services": services(), "frr_file": read_file(plans)}
        time.sleep(1)
    time.sleep(12)
    supervisor = Path("/etc/supervisor/conf.d/supervisord.conf")
    daemons = Path("/etc/frr/daemons")
    files = (supervisor, daemons, Path("/usr/bin/start.sh"), Path("/usr/bin/configdb-load.sh"))
    report = {
        "boot_files": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files},
        "rip_disabled": [
            d for d in ("ripd", "ripngd") if d + "=no" in daemons.read_text().splitlines()
        ],
        "routing_managers": [
            d
            for d in ("frrcfgd", "bgpcfgd", "vtysh_b")
            if "[program:" + d + "]" in supervisor.read_text().splitlines()
        ],
        "registered": [
            d for d in DAEMONS if "[program:" + d + "]" in supervisor.read_text().splitlines()
        ],
    }
    for label in ("first", "repeat"):
        report[label] = sample(db, plans)
        if label == "first":
            time.sleep(5)
    if following:
        try:
            stage(plans, following, previous)
            report["staged"] = following
        except (OSError, KeyError, ValueError):
            report["failed"] = "stage"
    return report


if __name__ == "__main__":
    try:
        print(json.dumps(run(json.loads(sys.argv[1]), *sys.argv[2:])))
    except Exception as error:
        raise SystemExit("worker stopped at line " + str(error.__traceback__.tb_lineno)) from None
