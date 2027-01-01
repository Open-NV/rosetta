"""Observe the packaged SONiC LLDP manager and daemon on one private Ethernet pair."""

import json
import socket
import struct
import subprocess
import sys
import time
from pathlib import Path

import redis

MANAGER = "/usr/bin/lldpmgrd"
KEY = "LLDP|GLOBAL"
META = "DEVICE_METADATA|localhost"
SOCKET = "/run/redis/redis.sock"
SCRIPTS = ("base", "lldp")
DESTINATION = bytes.fromhex("0180c200000e")


def wait_for(predicate, seconds=12):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        if predicate():
            return
        time.sleep(0.2)
    raise TimeoutError("Lab readiness timeout")


def start(processes, *args):
    process = subprocess.Popen(
        args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    processes.append(process)
    return process


def observe(base, decoder, timeout):
    """Open a fresh socket for each check to avoid queued advertisements."""
    with socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(3)) as sock:
        sock.bind(("peer0", 0))
        membership = struct.pack("=IHH8s", socket.if_nametoindex("peer0"), 0, 6, DESTINATION)
        sock.setsockopt(263, 1, membership)
        # Observe periodic frames without asking the sender to transmit.
        until = time.monotonic() + timeout
        for _ in range(256):
            remaining = until - time.monotonic()
            if remaining <= 0:
                return None
            sock.settimeout(remaining)
            try:
                frame, addr = sock.recvfrom(2048)
            except socket.timeout:
                return None
            if (
                addr[2] != socket.PACKET_OUTGOING
                and frame[:14] == DESTINATION + base.MAC + b"\x88\xcc"
            ):
                return decoder.decode(frame)
        raise ValueError("Excess traffic")


def compare(row, baseline, frame, fields):
    row["advertised"] = frame is not None
    if frame is None:
        return
    row.update(
        control_name_retained=frame["name"] == baseline["name"],
        description_unchanged=frame["description"] == baseline["description"],
        capabilities=frame["capabilities"],
        management=frame["management"],
    )
    for key, leaf in (("system_name", "name"), ("system_description", "description")):
        if key in fields:
            row[key + "_matches"] = frame[leaf] == fields[key].encode()


def measure(result, base, decoder, inputs, processes):
    require = base.require
    result["sources"] = base.preflight()
    require(
        result["sources"][MANAGER]
        == "02c5e516a6a417c67c2c9026e419e1aa5cdb339cac8d5f28ca756d6186494b49"
    )
    result["phase"] = "database"
    folder = Path("/run/redis/sonic-db")
    folder.mkdir(parents=True)
    (folder / "database_config.json").write_bytes(
        Path("/etc/default/sonic-db/database_config.json").read_bytes()
    )
    start(
        processes,
        "redis-server",
        "--save",
        "",
        "--appendonly",
        "no",
        "--bind",
        "127.0.0.1",
        "--dir",
        "/tmp",
        "--unixsocket",
        SOCKET,
        "--notify-keyspace-events",
        "Khg",
    )
    wait_for(lambda: Path(SOCKET).is_socket())
    cfg, app = [
        redis.Redis(unix_socket_path=SOCKET, db=i, decode_responses=True, socket_timeout=3)
        for i in (4, 0)
    ]
    require(cfg.dbsize() == app.dbsize() == 0)
    cfg.hset(META, mapping={"hostname": "sonic-lab", "hwsku": "Lab"})
    cfg.set("CONFIG_DB_INITIALIZED", "1")
    result["phase"] = "link"
    base.launch("ip", "link", "add", "Ethernet0", "type", "veth", "peer", "name", "peer0")
    for n, name in enumerate(("Ethernet0", "peer0")):
        base.launch("ip", "link", "set", name, "address", f"02:00:00:00:26:0{n}", "up")
    base.launch("ip", "address", "add", "192.0.2.26/24", "dev", "Ethernet0")
    config = Path("/tmp/lab.conf")
    config.write_text(
        base.render({}) + "\nconfigure lldp tx-interval 2\nconfigure lldp tx-hold 3\n"
    )
    Path("/run/lldpd").mkdir(exist_ok=True)
    result["phase"] = "daemon"
    daemon = start(processes, *base.START.split(), "-d", "-k", "-i", "-O", str(config))
    time.sleep(2)
    require(daemon.poll() is None)
    result["phase"] = "manager"
    manager = start(processes, MANAGER)
    wait_for(lambda: cfg.info("clients").get("connected_clients", 0) >= 6)
    time.sleep(0.8)
    require(manager.poll() is None)
    # Stand in for the port initialization messages a full switch normally supplies.
    for key in ("PortInitDone", "PortConfigDone"):
        app.hset("PORT_TABLE:" + key, "count", "1")
    for i, (case, native) in enumerate(reversed(inputs.items())):
        result["phase"] = "control"
        require(all(p.poll() is None for p in processes))
        cfg.delete(KEY)
        require(not cfg.exists(KEY))
        name = f"control-{i:02d}"
        cfg.hset(META, "hostname", name)
        expected = f"lldp.Ethernet0.chassis.name={name}"
        wait_for(
            lambda: (
                expected
                in base.launch("lldpcli", "-f", "keyvalue", "show", "interfaces").splitlines()
            )
        )
        result["phase"] = "baseline"
        baseline = observe(base, decoder, 4)
        require(baseline is not None and baseline["name"] == name.encode())
        row = result["cases"][case] = {
            "control_name_seen": True,
            "baseline_management": baseline["management"],
            "baseline_capabilities": baseline["capabilities"],
        }
        fields = native["LLDP"]["GLOBAL"]
        result["phase"] = "configuration"
        cfg.hset(KEY, mapping=fields)
        require(cfg.hgetall(KEY) == fields)
        time.sleep(12 if fields.get("enabled") == "false" else 2.2)
        result["phase"] = "observation"
        compare(row, baseline, observe(base, decoder, 4), fields)
        require(cfg.hgetall(KEY) == fields and all(p.poll() is None for p in processes))
        row["database_match"] = True
    cfg.delete(KEY)
    result["phase"] = "final-control"
    cfg.hset(META, "hostname", "control-end")
    time.sleep(2)
    last = observe(base, decoder, 4)
    require(last is not None and last["name"] == b"control-end")
    result["final_control"] = True
    result["sampling"] = "periodic"
    result["phase"] = "complete"


def main():
    result = {"phase": "preflight", "cases": {}}
    processes = []
    try:
        for file, source in zip(SCRIPTS, sys.argv[1:3], strict=True):
            with (Path("/tmp") / (file + ".py")).open("x", encoding="ascii") as f:
                f.write(source)
        sys.path.insert(0, "/tmp")
        import base
        import lldp

        measure(result, base, lldp, json.loads(sys.argv[3]), processes)
    except Exception as exc:
        tb = exc.__traceback__
        while tb.tb_next:
            tb = tb.tb_next
        result["error"] = type(exc).__name__
        result["error_line"] = tb.tb_lineno
        result["function"] = tb.tb_frame.f_code.co_name
        result["exits"] = [p.poll() for p in processes]
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=3)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
