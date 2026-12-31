"""Run only in the fresh, disconnected SONiC VS guest. Return counts and fixed fields."""

import json
import select
import socket
import subprocess
import sys
import time
from contextlib import ExitStack
from pathlib import Path


def require(ok):
    if not ok:
        raise RuntimeError("Unexpected lab state")


def actor(frame):
    """Only the activity and timeout bits of a received LACP actor TLV are relevant."""
    if (
        len(frame) < 124
        or frame[:6] != bytes.fromhex("0180c2000002")
        or frame[12:18] != bytes.fromhex("880901010114")
        or frame[36:38] != bytes.fromhex("0214")
    ):
        return None
    return ("active" if frame[32] & 1 else "passive") + ("-fast" if frame[32] & 2 else "-slow")


def command(*args):
    return subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=6)


def runner(name):
    proc = command("teamdctl", name, "config", "dump")
    if proc.returncode:
        return None
    cfg = json.loads(proc.stdout).get("runner", {})
    return {
        "name": cfg.get("name")
        if cfg.get("name") in ("lacp", "loadbalance", "roundrobin")
        else "other",
        **{
            k: cfg[k]
            for k in ("active", "fast_rate", "min_ports")
            if type(cfg.get(k)) in (bool, int)
        },
    }


def snapshot(db, plan):
    config, app, state = db
    names = plan["PORTCHANNEL"]
    programs = command("supervisorctl", "status").stdout.splitlines()
    return {
        "running": sorted(
            row.split()[0]
            for row in programs
            if len(row.split()) >= 2
            and row.split()[0] in ("teamsyncd", "teammgrd", "orchagent", "syncd", "portsyncd")
            and row.split()[1] == "RUNNING"
        ),
        "carrier": sum(app.hget("PORT_TABLE:" + k, "oper_status") == "up" for k in plan["PORT"]),
        "config": {
            key: config.exists("PORTCHANNEL|" + key) == 1
            and all(config.hget("PORTCHANNEL|" + key, k) == v for k, v in expected.items())
            for key, expected in names.items()
        },
        "members": sum(
            config.exists("PORTCHANNEL_MEMBER|" + k) for k in plan["PORTCHANNEL_MEMBER"]
        ),
        "linux": sorted(k for k in names if (Path("/sys/class/net") / k).is_dir()),
        "state": sorted(k for k in names if state.hget("LAG_TABLE|" + k, "state") == "ok"),
        "application": sorted(k for k in names if app.exists("LAG_TABLE:" + k)),
        "runner": {k: runner(k) for k in names},
    }


def listen(sockets, seconds):
    counts = {k: {} for k in sockets.values()}
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        ready, _, _ = select.select(list(sockets), [], [], max(0, end - time.monotonic()))
        for stream in ready:
            status = actor(stream.recv(2048))
            if status:
                current = counts[sockets[stream]]
                current[status] = 1 + current.get(status, 0)
    return counts


def run(plan):
    import redis

    require(Path("/.dockerenv").exists() and Path("/dev/net/tun").is_char_device())
    routes = command("ip", "route", "show", "default")
    require(not routes.returncode and not routes.stdout)
    sock = "/var/run/redis/redis.sock"
    config, app, state, counters = [
        redis.Redis(unix_socket_path=sock, db=i, decode_responses=True, socket_timeout=5)
        for i in (4, 0, 6, 2)
    ]
    deadline = time.monotonic() + 115
    while time.monotonic() < deadline:
        try:
            if (
                config.get("CONFIG_DB_INITIALIZED") == "1"
                and counters.hlen("COUNTERS_PORT_NAME_MAP") == 32
                and app.exists("PORT_TABLE:PortInitDone")
            ):
                break
        except redis.RedisError:
            pass
        time.sleep(1)
    else:
        return {"failed": "switch startup"}
    require(not config.keys("PORTCHANNEL*|*"))
    db = (config, app, state)
    result = {"before": snapshot(db, plan)}
    with ExitStack() as stack:
        streams = {}
        for n, port in enumerate(plan["PORT"], 1):
            require(port == f"Ethernet{(n - 1) * 4}")
            peer = f"peer{n}"
            base = Path("/sys/class/net")
            require(
                (base / peer / "iflink").read_text() == (base / f"eth{n}" / "ifindex").read_text()
            )
            stream = stack.enter_context(
                socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(0x8809))
            )
            stream.bind((peer, 0x8809))
            streams[stream] = port
        path = Path("/tmp/rosetta-lag.json")
        with path.open("x") as f:
            json.dump(plan, f)
        require(command("sonic-cfggen", "-j", str(path), "--write-to-db").returncode == 0)
        result["initial_frames"] = listen(streams, 15)
        result["first"] = snapshot(db, plan)
        result["later_frames"] = listen(streams, 35)
        result["later"] = snapshot(db, plan)
    for table in ("PORTCHANNEL_MEMBER", "PORTCHANNEL"):
        config.delete(*(table + "|" + k for k in plan[table]))
        time.sleep(4)
    result["removed_groups"] = snapshot(db, plan)
    return result


if __name__ == "__main__":
    print(json.dumps(run(json.loads(sys.argv[1]))))
