"""Observe only the fixed split-file inputs inside the isolated SONiC VS guest."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

CONFIG = Path("/etc/sonic/config_db.json")
FRR = Path("/etc/frr")
FILES = ("bgpd", "eigrpd", "isisd", "ospfd", "ospf6d", "ripd", "ripngd")
DAEMONS = (*FILES, "zebra", "mgmtd", "staticd")
PROCESS = {
    "bgpd": "bgp",
    "eigrpd": "eigrp",
    "isisd": "isis",
    "ospfd": "ospf",
    "ospf6d": "ospf6",
    "ripd": "rip",
    "ripngd": "ripng",
}


def require(ok):
    if not ok:
        raise ValueError("Unexpected isolated switch state")


def command(*args):
    return subprocess.run(
        args, text=True, stdin=subprocess.DEVNULL, capture_output=True, timeout=15
    )


def wait_ready():
    import redis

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
                return dbs[0]
        except redis.RedisError:
            pass
        time.sleep(1)
    raise TimeoutError("Switch initialization")


def files_at_rest(plan):
    result = {}
    for daemon in FILES:
        path = FRR / (daemon + ".conf")
        require(not path.is_symlink())
        if not path.exists():
            result[daemon] = "absent"
        else:
            require(path.is_file())
            result[daemon] = "matched" if path.read_bytes() == plan[path.name].encode() else "other"
    return result


def stage(plan, previous):
    require(CONFIG.is_file() and not CONFIG.is_symlink())
    require(not Path("/var/sonic/config_db.json").exists())
    require(not (FRR / "frr.conf").exists())
    database = json.loads(CONFIG.read_text())
    for table, rows in json.loads(plan["config_db.json"]).items():
        require(table in ("PORT", "DEVICE_METADATA", "INTERFACE"))
        for name, fields in rows.items():
            if table == "INTERFACE":
                if previous:
                    require(database[table][name] == fields)
                else:
                    require(name not in database.setdefault(table, {}))
                database[table][name] = fields
            else:
                database[table][name].update(fields)
    CONFIG.write_text(json.dumps(database, indent=2) + "\n")
    require(json.loads(CONFIG.read_text()) == database)
    for daemon in FILES:
        path = FRR / (daemon + ".conf")
        require(not path.is_symlink())
        if previous:
            require(path.read_bytes() == previous[path.name].encode())
        else:
            require(not path.exists())
        path.write_text(plan[path.name])
    require(set(files_at_rest(plan).values()) == {"matched"})


def selected_bgp(raw, allowed):
    """Keep only reviewed BGP commands. Unknown commands are counted, never saved."""
    active = False
    result = []
    other = 0
    for line in raw.splitlines():
        value = line.strip()
        if line.startswith("router bgp "):
            active = True
        if not active or not value or value == "!":
            continue
        if not line.startswith((" ", "router bgp ")) and value != "exit":
            break
        if value in allowed:
            result.append(line)
        else:
            other += 1
        if value == "exit":
            break
    return result, other


def selected_rip(raw, plans):
    """Accept only the known test lines in the correct IPv4 or IPv6 context."""
    result = {}
    for daemon in ("ripd", "ripngd"):
        header = "router " + PROCESS[daemon]
        prefix = "ip prefix-list " if daemon == "ripd" else "ipv6 prefix-list "
        allowed = {
            line.strip() for plan in plans.values() for line in plan[daemon + ".conf"].splitlines()
        }
        active = False
        lines = []
        other = 0
        for line in raw.splitlines():
            text = line.strip()
            if text == header:
                active = True
            elif not text or text == "!":
                continue
            elif not line.startswith(" ") or text == "exit":
                active = False
            if not active and not text.startswith(prefix):
                continue
            if text in allowed:
                lines.append((" " if active and text != header else "") + text)
            else:
                other += 1
        result[daemon] = {"selected": lines, "other": other}
    return result


def actual_processes():
    processes = set()
    for path in Path("/proc").glob("[0-9]*/comm"):
        try:
            processes.add(path.read_text().strip())
        except (FileNotFoundError, ProcessLookupError):
            pass
    return sorted(processes.intersection(DAEMONS))


def bound(family, port):
    """Check the active network namespace for the standard local UDP port."""
    rows = Path("/proc/net/" + family).read_text().splitlines()[1:]
    return any(int(row.split()[1].split(":")[-1], 16) == port for row in rows)


def bgp_status():
    report = {}
    for family, peer, route in (
        ("ipv4", "192.0.2.1", "203.0.113.0/24"),
        ("ipv6", "2001:db8:12::1", "2001:db8:34::/64"),
    ):
        summary = command("vtysh", "-c", "show bgp neighbors " + peer + " json")
        table = command("vtysh", "-c", f"show bgp {family} unicast json")
        state = {}
        try:
            if summary.returncode == 0:
                data = json.loads(summary.stdout).get(peer, {})
                state["configured"] = bool(data)
                state["established"] = data.get("bgpState") == "Established"
                state["remote_as"] = (
                    data.get("remoteAs") if data.get("remoteAs") in (64513, 64514) else None
                )
            if table.returncode == 0:
                rows = json.loads(table.stdout)["routes"]
                state["in_bgp_table"] = route in rows
        except (ValueError, KeyError, AttributeError, TypeError):
            state["unavailable"] = True
        report[family] = state
    return report


def sample(db, plan, allowed, plans):
    wanted = json.loads(plan["config_db.json"])
    checks = {}
    for table, rows in wanted.items():
        checks[table] = all(
            db.exists(table + "|" + name)
            and all(db.hget(table + "|" + name, field) == value for field, value in fields.items())
            for name, fields in rows.items()
        )
    saved = json.loads(CONFIG.read_text())
    saved_match = all(
        name in saved.get(table, {})
        and all(saved[table][name].get(k) == v for k, v in fields.items())
        for table, rows in wanted.items()
        for name, fields in rows.items()
    )
    response = command("vtysh", "-c", "show daemons")
    names = response.stdout.split()
    require(response.returncode == 0 and "zebra" in names and "bgpd" in names)
    running = command("vtysh", "-c", "show running-config")
    require(
        running.returncode == 0
        and "Current configuration:" in running.stdout
        and "end" in running.stdout.splitlines()
        and not any(line.startswith("%") for line in running.stdout.splitlines())
    )
    config = running.stdout
    active, others = selected_bgp(config, allowed)
    headers = [
        line.split()[1]
        for line in config.splitlines()
        if line.startswith("router ") and len(line.split()) >= 2
    ]
    return {
        "saved_database_matches": saved_match,
        "active_tables": checks,
        "saved_files": files_at_rest(plan),
        "responding": sorted(set(names) & set(DAEMONS)),
        "router_sections": sorted(d for d, process in PROCESS.items() if process in headers),
        "selected_bgp": active,
        "processes": actual_processes(),
        "udp_bound": {"ripd": bound("udp", 520), "ripngd": bound("udp6", 521)},
        "rip": selected_rip(config, plans),
        "bgp": bgp_status() if "bgp" in headers else {},
        "other_bgp_lines": others,
    }


def observe(phase, plans, report):
    require(Path("/.dockerenv").is_file() and Path("/dev/net/tun").is_char_device())
    routes = command("ip", "route", "show", "default")
    require(routes.returncode == 0 and not routes.stdout.strip())
    require(phase in ("baseline", "installed", "changed"))
    report["step"] = "startup"
    db = wait_ready()
    plan = plans["changed" if phase == "changed" else "installed"]
    allowed = {line.strip() for item in plans.values() for line in item["bgpd.conf"].splitlines()}
    registered = Path("/etc/supervisor/conf.d/supervisord.conf").read_text().splitlines()
    report["registered"] = sorted(d for d in DAEMONS if f"[program:{d}]" in registered)
    report["step"] = "samples"
    report["samples"] = []
    for _ in range(2):
        time.sleep(12)
        report["samples"].append(sample(db, plan, allowed, plans))
    if phase != "baseline":
        report["syntax"] = {}
        for name in FILES:
            path = FRR / (name + ".conf")
            if not path.is_file():
                report["syntax"][name] = "missing"
                continue
            answer = command("vtysh", "-C", "-f", str(path))
            report["syntax"][name] = {
                "exit": answer.returncode,
                "diagnostics": bool(answer.stdout.strip() or answer.stderr.strip()),
                "executable": os.access("/usr/lib/frr/" + name, os.X_OK),
            }
    if phase != "changed":
        report["step"] = "stage"
        stage(
            plans["installed" if phase == "baseline" else "changed"],
            None if phase == "baseline" else plan,
        )
    report["step"] = "observed"


if __name__ == "__main__":
    result = {}
    try:
        observe(sys.argv[1], json.loads(sys.argv[2]), result)
    except Exception as exc:
        result["error"] = type(exc).__name__
    print(json.dumps(result))
