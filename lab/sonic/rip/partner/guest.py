"""Isolated SONiC VS package test. No normal switch boot or CONFIG_DB access."""

from __future__ import annotations

import grp
import json
import os
import pwd
import re
import select
import subprocess
import sys
import time
from pathlib import Path

NETS = ("192.0.2.0/24", "198.18.0.0/24", "2001:db8:1::/64", "2001:db8:11::/64")
LAN = ("198.51.100.0/24", "198.19.0.0/24", "2001:db8:2::/64", "2001:db8:22::/64")
DAEMONS = ("zebra", "mgmtd", "ripd", "ripngd")
STEPS = (
    "isolation",
    "namespace",
    "ethernet",
    "daemons",
    "load",
    "readback",
    "filters",
    "initial",
    "announce",
    "learned",
    "withdraw",
    "removed",
    "stop",
)
SOCKETS = Path("/run/frr")


def require(test):
    if not test:
        raise ValueError("Unexpected lab state")


def run(*argv):
    r = subprocess.run(
        argv, stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True, timeout=6
    )
    require(
        not re.search(
            r"(?im)^\s*(?:%|error|failed|unknown command|invalid input)", r.stdout + "\n" + r.stderr
        )
    )
    return r.stdout


def ip(*args):
    return run("ip", *args)


def preflight():
    require(os.getpid() == 1 and os.geteuid() == 0 and Path("/.dockerenv").is_file())
    require(os.statvfs("/").f_flag & os.ST_RDONLY)
    mounts = {
        f[1]: f[2] for line in Path("/proc/mounts").read_text().splitlines() if (f := line.split())
    }
    require(all(mounts.get(k) == "tmpfs" for k in ("/run", "/tmp", "/var/tmp")))
    require(not SOCKETS.exists())
    require(
        {r["ifname"] for r in json.loads(ip("-j", "link", "show")) if "UP" in r["flags"]} == {"lo"}
    )
    for af in ("-4", "-6"):
        require(not json.loads(ip(af, "-j", "route", "show", "default")))
    require(
        all(
            run("/usr/lib/frr/" + n, "--version").startswith(n + " version 10.7.1\n")
            for n in DAEMONS
        )
    )
    flags = Path("/etc/frr/daemons").read_text().splitlines()
    for n in ("ripd", "ripngd"):
        require([x for x in flags if x.startswith(n + "=")] == [n + "=no"])


def event(peer, command):
    peer.stdin.write(command + "\n")
    peer.stdin.flush()
    require(select.select([peer.stdout], [], [], 22)[0])
    message = peer.stdout.readline(48).rstrip("\n")
    if command == "initialize":
        require(message == "ready")
        return None
    match = re.fullmatch(command + r" ([0-9]|1[0-5])", message)
    require(match)
    return int(match[1])


def provision(peer):
    for _ in range(30):
        if os.readlink(f"/proc/{peer.pid}/ns/net") != os.readlink("/proc/self/ns/net"):
            break
        time.sleep(0.05)
    else:
        require(False)
    for number in ("0", "4"):
        port = "Ethernet" + number
        ip("link", "add", port, "type", "veth", "peer", "name", "peer" + number)
        ip("link", "set", port, "addrgenmode", "none")
        ip("link", "set", port, "up")
        if number == "0":
            ip("link", "set", "peer0", "netns", str(peer.pid))
        else:
            ip("link", "set", "peer4", "up")
        ip("addr", "add", "203.0.113.1/30" if number == "0" else "198.51.100.1/24", "dev", port)
        ip(
            "-6",
            "addr",
            "add",
            "fe80::1/64" if number == "0" else "fe80::4/64",
            "dev",
            port,
            "nodad",
        )
        ip(
            "-6",
            "addr",
            "add",
            "2001:db8:3::1/64" if number == "0" else "2001:db8:2::1/64",
            "dev",
            port,
            "nodad",
        )
    ip("addr", "add", "198.19.0.1/24", "dev", "Ethernet4")
    ip("-6", "addr", "add", "2001:db8:22::1/64", "dev", "Ethernet4", "nodad")
    event(peer, "initialize")


def start_daemons(children):
    SOCKETS.mkdir(mode=0o755)
    os.chown(SOCKETS, pwd.getpwnam("frr").pw_uid, grp.getgrnam("frr").gr_gid)
    for name in DAEMONS:
        options = ["-f", "/dev/null"] if name == "zebra" else []
        child = subprocess.Popen(
            ["/usr/lib/frr/" + name, *options, "-P", "0", "-i", str(SOCKETS / (name + ".pid"))],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        children.append(child)
        for _ in range(60):
            require(child.poll() is None)
            if (SOCKETS / (name + ".vty")).is_socket():
                break
            time.sleep(0.1)
        else:
            require(False)
    time.sleep(1.5)
    require(sorted(run("vtysh", "-c", "show daemons").split()) == sorted(DAEMONS))


def project(text, candidate):
    """Return only exact candidate rows, checking ownership of every RIP child."""

    def scoped(lines, strict):
        owner = ""
        result = []
        for raw in lines.splitlines():
            line = raw.strip()
            if not line or line in {"!", "exit", "end"}:
                if line:
                    owner = ""
                continue
            if raw[0].isspace():
                if owner:
                    result.append((owner, line))
                elif strict:
                    require(False)
                continue
            owner = ""
            if line in ("router rip", "router ripng"):
                owner = line
            elif not line.startswith(("ip prefix-list ", "ipv6 prefix-list ")):
                require(not strict and not line.startswith("router rip"))
                continue
            result.append(("", line))
        return result

    expected = scoped(candidate, True)
    actual = scoped(text, False)
    require(len(set(expected)) == len(expected) and sorted(expected) == sorted(actual))
    return "".join((" " if parent else "") + line + "\n" for parent, line in actual)


def filters():
    for command in ("show ip rip status", "show ipv6 ripng status"):
        data = run("vtysh", "-c", command)
        direction = None
        bindings = []
        for raw in data.splitlines():
            line = raw.strip()
            if line.startswith("Outgoing update filter list "):
                direction = "OUT"
            elif line.startswith("Incoming update filter list "):
                direction = "IN"
            elif "filtered by" in line:
                bindings.append((direction, line))
        require(
            bindings
            == [(d, "Ethernet0 filtered by (prefix-list) PARTNER-" + d) for d in ("OUT", "IN")]
        )


def routes():
    seen = set()
    for family, neighbor in (("-4", "203.0.113.2"), ("-6", "fe80::2")):
        entries = json.loads(ip(family, "-j", "route", "show"))
        require(not any(row.get("dst") == "default" for row in entries))
        for row in entries:
            dst = row.get("dst")
            if dst in NETS:
                require((":" in dst) == (family == "-6"))
                require(row.get("protocol") == ("rip" if family == "-4" else "ripng"))
                require(row.get("dev") == "Ethernet0" and row.get("gateway") == neighbor)
            elif dst in LAN:
                require((":" in dst) == (family == "-6") and row.get("protocol") == "kernel")
                require(row.get("dev") == "Ethernet4" and "gateway" not in row)
            else:
                require(dst in ("203.0.113.0/30", "2001:db8:3::/64", "fe80::/64", "fe80::/10"))
                require(row.get("protocol") == "kernel" and "gateway" not in row)
                continue
            require(dst not in seen)
            seen.add(dst)
    require(set(LAN) <= seen)
    return sum(1 << i for i, net in enumerate(NETS) if net in seen)


def main():
    children = []
    step = "isolation"
    try:
        candidate, peer_code = sys.argv[1:]
        preflight()
        step = "namespace"
        peer = subprocess.Popen(
            ["unshare", "--net", "/usr/bin/python3", "-I", "-c", peer_code],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        children.append(peer)
        step = "ethernet"
        provision(peer)
        step = "daemons"
        start_daemons(children)
        step = "load"
        with Path("/tmp/partner.cfg").open("x", encoding="ascii") as f:
            f.write(candidate)
        run("vtysh", "-f", "/tmp/partner.cfg")
        time.sleep(2)
        step = "readback"
        captured = project(run("vtysh", "-c", "show running-config"), candidate)
        step = "filters"
        filters()
        step = "initial"
        initial = routes()
        step = "announce"
        received = event(peer, "announce")
        step = "learned"
        installed = routes()
        step = "withdraw"
        after = event(peer, "withdraw")
        step = "removed"
        removed = routes()
        step = "stop"
        peer.stdin.write("stop\n")
        peer.stdin.flush()
        require(peer.wait(timeout=5) == 0 and all(p.poll() is None for p in children[1:]))
        require(captured == project(run("vtysh", "-c", "show running-config"), candidate))
        filters()
        return {
            "phase": "complete",
            "scoped_config": captured,
            "before": initial,
            "installed": installed,
            "exported": received,
            "during_withdrawal": after,
            "remaining": removed,
        }
    except Exception:
        return {"phase": step}
    finally:
        for child in reversed(children):
            if child.poll() is None:
                try:
                    child.terminate()
                    child.wait(timeout=1)
                except (OSError, subprocess.TimeoutExpired):
                    pass


if __name__ == "__main__":
    print(json.dumps(main()))
