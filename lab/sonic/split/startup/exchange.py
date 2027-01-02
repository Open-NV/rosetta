"""Isolated traffic check in a SONiC guest after packaged FRR startup."""

import json
import os
import select
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from contextlib import ExitStack
from pathlib import Path

PORTS = (
    ("Ethernet0", "192.0.2.2", "2001:db8:12::2", "192.0.2.1/30", "2001:db8:12::1/64"),
    ("Ethernet4", "203.0.113.1", "2001:db8:34::1", "203.0.113.2/24", "2001:db8:34::2/64"),
)


def require(ok):
    if not ok:
        raise RuntimeError("Unexpected guest state")


def run(*cmd):
    return subprocess.run(
        cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10, check=True
    ).stdout.strip()


def spawn(stack, *cmd):
    child = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    stack.callback(child.wait, 5)
    stack.callback(child.kill)
    return child


def namespace(stack, index):
    port, gw4, gw6, addr4, addr6 = PORTS[index - 1]
    peer = f"peer{index}"
    host = f"eth{index}"
    net = Path("/sys/class/net")
    for first, other in ((host, peer), (peer, host)):
        require((net / first / "iflink").read_text() == (net / other / "ifindex").read_text())
        require((net / first / "carrier").read_text().strip() == "1")
    local = {
        r["local"]
        for row in json.loads(run("ip", "-j", "addr", "show", "dev", port))
        for r in row["addr_info"]
    }
    require({gw4, gw6} <= local)
    mac = (net / peer / "address").read_text().strip()
    router = (net / port / "address").read_text().strip()
    child = spawn(stack, "unshare", "--net", "sleep", "210")
    pid = str(child.pid)
    for _ in range(50):
        if os.readlink(f"/proc/{pid}/ns/net") != os.readlink("/proc/self/ns/net"):
            break
        time.sleep(0.05)
    else:
        raise TimeoutError()
    ns = ["nsenter", "-t", pid, "-n"]
    run("ip", "link", "set", peer, "netns", pid)
    for name in ("lo", peer):
        run(*ns, "ip", "link", "set", name, "up")
    if shutil.which("ethtool"):
        run(*ns, "ethtool", "-K", peer, "tx", "off")
    for address, gateway, flag in ((addr4, gw4, "-4"), (addr6, gw6, "-6")):
        run(
            *ns,
            "ip",
            flag,
            "address",
            "add",
            address,
            "dev",
            peer,
            *(["nodad"] if flag == "-6" else []),
        )
        # Supply L2 addresses only. Never install a route on the switch.
        run(
            *ns,
            "ip",
            flag,
            "neigh",
            "replace",
            gateway,
            "lladdr",
            router,
            "nud",
            "permanent",
            "dev",
            peer,
        )
        run(
            "ip",
            flag,
            "neigh",
            "replace",
            address.split("/")[0],
            "lladdr",
            mac,
            "nud",
            "permanent",
            "dev",
            port,
        )
        run(*ns, "ip", flag, "route", "add", "default", "via", gateway)
    if index == 1:
        for address in (
            "198.51.100.7/32",
            "198.51.100.135/32",
            "2001:db8:56::7/128",
            "2001:db8:57::7/128",
        ):
            run(*ns, "ip", "address", "add", address, "dev", "lo")
    return ns


def read(child, expected=None, timeout=10):
    require(select.select([child.stdout], [], [], timeout)[0])
    line = child.stdout.readline().strip()
    require(line and (expected is None or expected == line))
    return line


def issue(child, command):
    child.stdin.write(command + "\n")
    child.stdin.flush()


def snapshot(remote, local):
    import redis

    db = redis.Redis(
        unix_socket_path="/var/run/redis/redis.sock", db=0, decode_responses=True, socket_timeout=3
    )

    def vty(cmd):
        return json.loads(run("vtysh", "-c", cmd + " json"))

    result = {}
    neighbors = vty("show bgp neighbors")
    for version, peer in ((4, "192.0.2.1"), (6, "2001:db8:12::1")):
        summary = neighbors[peer]
        afi = summary["addressFamilyInfo"][f"ipv{version}Unicast"]
        counters = {}
        for key in ("acceptedPrefixCounter", "sentPrefixCounter"):
            value = afi.get(key)
            require(type(value) is int and 0 <= value <= 2)
            counters[key] = value
        for key in ("inboundEbgpRequiresPolicy", "outboundEbgpRequiresPolicy"):
            if key in afi:
                counters[key] = True
        routes = vty(f"show bgp ipv{version} unicast")["routes"]
        kernel = json.loads(run("ip", "-j", f"-{version}", "route", "show"))
        result[str(version)] = {
            "established": summary.get("bgpState") == "Established"
            and summary.get("remoteAs") == 64513,
            "neighbor": counters,
            "local": sorted(set(routes).intersection(local[version])),
            "learned": sorted(set(routes).intersection(remote[version])),
            "kernel": sorted(
                r["dst"]
                for r in kernel
                if r.get("dst") in remote[version]
                and r.get("dev") == "Ethernet0"
                and r.get("gateway") == peer
            ),
            "app_db": sorted(
                p
                for p in remote[version]
                if db.hget("ROUTE_TABLE:" + p, "ifname") == "Ethernet0"
                and db.hget("ROUTE_TABLE:" + p, "nexthop") == peer
            ),
        }
    return result


def observe(stack, root, report, allowed):
    report["step"] = "isolation"
    require(Path("/.dockerenv").is_file() and Path("/dev/net/tun").is_char_device())
    for family, path in (("-4", "ipv4/ip_forward"), ("-6", "ipv6/conf/all/forwarding")):
        require(not run("ip", family, "route", "show", "default"))
        require((Path("/proc/sys/net") / path).read_text().strip() == "1")
    report["step"] = "links"
    peer = namespace(stack, 1)
    sender = namespace(stack, 2)
    report["tx_offload_disabled"] = bool(shutil.which("ethtool"))
    config = run("vtysh", "-c", "show running-config")
    lists = [
        s.strip()
        for s in config.splitlines()
        if s.strip().startswith(("ip prefix-list ", "ipv6 prefix-list "))
    ]
    report["definitions"] = sorted(line for line in lists if line in allowed)
    report["other_definitions"] = len(lists) - len(report["definitions"])
    sys.path.insert(0, str(root))
    from peer import LOCAL, REMOTE, STAGES

    report["step"] = "connect4"
    child = spawn(
        stack,
        *peer,
        "python3",
        "-I",
        "-B",
        "-c",
        "import sys;sys.path.insert(0,sys.argv[1]);import peer;peer.main()",
        str(root),
    )
    read(child, "4", 50)
    report["step"] = "connect6"
    read(child, "6", 50)
    report["rounds"] = {}
    for stage in STAGES:
        report["step"] = stage
        issue(child, stage)
        read(child, stage)
        time.sleep(5)
        row = report["rounds"][stage] = {}
        row["start"] = snapshot(REMOTE, LOCAL)
        issue(child, "sample")
        row["exported"] = json.loads(read(child))
        row["received"] = json.loads(
            run("python3", "-I", "-B", str(root / "delivery.py"), sender[2], peer[2], stage)
        )
        row["end"] = snapshot(REMOTE, LOCAL)
        issue(child, "sample")
        require(json.loads(read(child)) == row["exported"])
    issue(child, "finish")
    require(child.wait(timeout=4) == 0)
    report["step"] = "observed"


if __name__ == "__main__":
    result = {}
    try:
        with tempfile.TemporaryDirectory() as work, ExitStack() as cleanup:
            for filename, source in json.loads(sys.argv[1]).items():
                path = Path(work) / filename
                require(
                    path.is_relative_to(work) and ".." not in path.parts and path.suffix == ".py"
                )
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(source)
            observe(cleanup, Path(work), result, sys.argv[2].splitlines())
    except Exception as exc:
        result["error"] = type(exc).__name__
        result["line"] = [
            r.lineno for r in traceback.extract_tb(exc.__traceback__) if r.filename == "<string>"
        ]
    print(json.dumps(result))
