"""One pathspace per routing endpoint in an isolated SONiC VS process lab."""

from __future__ import annotations

import grp
import json
import os
import pwd
import re
import subprocess
import sys
import time
from pathlib import Path

SIDES = ("red", "blue")
NUMBERS = {"red": 1, "blue": 2}
DAEMON = {"ospf6": "ospf6d", "isis": "isisd"}
FAMILIES = {"ospf6": (6,), "isis": (4, 6)}
STEPS = (
    "isolation",
    "namespace",
    "interfaces",
    "daemons",
    "load",
    "readback",
    "initial",
    "drop",
    "withdrawal",
    "restore",
    "recovery",
    "final",
)
GEN = " lsp-gen-interval 2\n"
TIMERS = " lsp-timers gen-interval 2 refresh-interval 900 max-lifetime 1200\n"
ROOT = Path("/run/frr")


def require(ok):
    if not ok:
        raise ValueError("unexpected isolated routing state")


def peer_id(side):
    require(side in SIDES)
    return 3 - NUMBERS[side]


def target(n, af):
    require(n in (1, 2) and af in (4, 6))
    return f"192.0.2.{n}" if af == 4 else f"2001:db8:{n}::1"


def gateway(n, af):
    return f"203.0.113.{n}" if af == 4 else f"fe80::{n}"


def neighbor(proto, data, side):
    remote = peer_id(side)
    require(type(data) is dict and proto in DAEMON)
    if proto == "ospf6":
        rows = data.get("neighbors")
        require(type(rows) is list and len(rows) <= 1)
        if not rows:
            return False
        row = rows[0]
        require(type(row) is dict and row.get("neighborId") == target(remote, 4))
        require(row.get("interfaceName") == "Ethernet0")
        if row.get("state") != "Full":
            return False
        require(row.get("ifState") == row.get("interfaceState") == "PointToPoint")
        return True
    areas = data.get("areas")
    require(type(areas) is list and len(areas) == 1)
    area = areas[0]
    require(type(area) is dict and area.get("area") == "LAB")
    circuits = area.get("circuits")
    require(type(circuits) is list and all(type(c) is dict for c in circuits))
    peers = [c for c in circuits if c.keys() != {"circuit"}]
    require(len(peers) <= 1)
    if not peers:
        return False
    row = peers[0]
    require(row.get("interface") == "Ethernet0" and row.get("level") == 2 and bool(row.get("adj")))
    return row.get("state") == "Up"


def zebra(proto, data, side, af):
    require(proto in FAMILIES and af in FAMILIES[proto] and type(data) is dict)
    remote = peer_id(side)
    prefix = target(remote, af) + ("/32" if af == 4 else "/128")
    if not data:
        return False
    require(set(data) == {prefix} and type(data[prefix]) is list and len(data[prefix]) == 1)
    route = data[prefix][0]
    require(
        type(route) is dict and route.get("prefix") == prefix and route.get("protocol") == proto
    )
    require(all(route.get(key) is True for key in ("selected", "destSelected", "installed")))
    require(route.get("distance") == (110 if proto == "ospf6" else 115))
    require(route.get("metric") == 40 and route.get("table") == 254)
    hops = route.get("nexthops")
    require(type(hops) is list and len(hops) == 1 and type(hops[0]) is dict)
    hop = hops[0]
    require(hop.get("fib") is True and hop.get("active") is True)
    require(hop.get("ip") == gateway(remote, af) and hop.get("afi") == "ipv" + str(af))
    require(hop.get("interfaceName") == "Ethernet0")
    return True


def kernel(proto, data, side, af):
    require(proto in FAMILIES and af in FAMILIES[proto] and type(data) is list)
    remote = peer_id(side)
    seen = set()
    for route in data:
        require(type(route) is dict and route.get("dst") not in (None, "default"))
        if route.get("protocol") == "kernel":
            require("gateway" not in route and route["dst"] != target(remote, af))
            continue
        require(route.get("protocol") == ("ospf" if proto == "ospf6" else "isis"))
        require(route.get("gateway") == gateway(remote, af) and route.get("dev") == "Ethernet0")
        dst = route["dst"]
        require(dst not in seen)
        require(
            dst == target(remote, af) or (proto == "ospf6" and dst == f"2001:db8:100::{remote}")
        )
        seen.add(dst)
    return target(remote, af) in seen


def project(text, source):
    """Keep only reviewed sections, with command ownership and duplicates checked."""

    def sections(raw, strict):
        result = []
        current = ""
        for line in raw.splitlines():
            if line in ("!", "exit", "end", ""):
                current = ""
                continue
            if not line.startswith(" "):
                current = ""
                if line in (
                    "interface Ethernet0",
                    "interface Loopback0",
                    "router ospf6",
                    "router isis LAB",
                ):
                    current = line
                else:
                    require(not strict and not line.startswith(("router ", "interface ")))
                    continue
            if current:
                result.append((current, line))
            else:
                require(not strict)
        return result

    require(source.count(GEN) == int("router isis LAB" in source))
    wanted = sections(source.replace(GEN, TIMERS), True)
    actual = sections(text, False)
    require(wanted and len(set(wanted)) == len(wanted) and sorted(actual) == sorted(wanted))
    return "".join(line + "\n" for _, line in actual)


def command(argv, *, check=True):
    return subprocess.run(
        argv, stdin=subprocess.DEVNULL, text=True, capture_output=True, timeout=6, check=check
    )


def text(argv):
    result = command(argv)
    require(
        not re.search(
            r"(?im)(^\s*%|unknown command|processing failure|invalid input|^\s*error)",
            result.stdout + "\n" + result.stderr,
        )
    )
    return result.stdout


def preflight(daemon):
    require(os.getpid() == 1 and os.geteuid() == 0 and Path("/.dockerenv").is_file())
    require(os.statvfs("/").f_flag & os.ST_RDONLY and not ROOT.exists())
    mounts = {
        s[1]: s[2] for line in Path("/proc/mounts").read_text().splitlines() if (s := line.split())
    }
    require(all(mounts.get(k) == "tmpfs" for k in ("/run", "/tmp", "/var/tmp")))
    require(
        {r["ifname"] for r in json.loads(text(["ip", "-j", "link", "show"])) if "UP" in r["flags"]}
        == {"lo"}
    )
    for flag in ("-4", "-6"):
        require(not json.loads(text(["ip", flag, "-j", "route", "show", "default"])))
    require(
        all(
            text(["/usr/lib/frr/" + n, "--version"]).startswith(n + " version 10.7.1\n")
            for n in ("zebra", "mgmtd", daemon)
        )
    )
    require(
        [
            line
            for line in Path("/etc/frr/daemons").read_text().splitlines()
            if line.startswith(daemon + "=")
        ]
        == [daemon + "=no"]
    )


class Lab:
    def __init__(self, proto, candidates):
        self.proto = proto
        self.source = dict(zip(SIDES, candidates, strict=True))
        self.children = []
        self.ns = {"red": []}
        self.phase = "isolation"

    def child(self, args):
        child = subprocess.Popen(
            args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        self.children.append(child)
        return child

    def ip(self, s, *args):
        return text([*self.ns[s], "ip", *args])

    def vty(self, s, *args):
        return text(
            [
                *self.ns[s],
                "vtysh",
                "--config_dir",
                "/tmp/" + s,
                "--vty_socket",
                str(ROOT / s),
                *args,
            ]
        )

    def show(self, s, cmd):
        return json.loads(self.vty(s, "-c", cmd))

    def namespace(self):
        child = self.child(["unshare", "--net", "sleep", "150"])
        for _ in range(40):
            require(child.poll() is None)
            if os.readlink(f"/proc/{child.pid}/ns/net") != os.readlink("/proc/self/ns/net"):
                break
            time.sleep(0.05)
        else:
            require(False)
        self.ns["blue"] = ["nsenter", "-t", str(child.pid), "-n"]
        require(
            not any("UP" in r["flags"] for r in json.loads(self.ip("blue", "-j", "link", "show")))
        )
        self.ip("red", "link", "add", "Ethernet0", "type", "veth", "peer", "name", "pair0")
        self.ip("red", "link", "set", "pair0", "netns", str(child.pid))
        self.ip("blue", "link", "set", "pair0", "name", "Ethernet0")

    def interfaces(self):
        for s, n in NUMBERS.items():
            self.ip(s, "link", "set", "lo", "up")
            self.ip(s, "link", "add", "Loopback0", "type", "dummy")
            for name in ("Ethernet0", "Loopback0"):
                link = name == "Ethernet0"
                self.ip(s, "link", "set", name, "addrgenmode", "none")
                self.ip(s, "link", "set", name, "up")
                self.ip(
                    s,
                    "-6",
                    "addr",
                    "add",
                    f"fe80::{n}/64" if link else f"fe80::1{n}/64",
                    "dev",
                    name,
                    "nodad",
                )
                self.ip(
                    s,
                    "-6",
                    "addr",
                    "add",
                    f"2001:db8:100::{n}/64" if link else target(n, 6) + "/128",
                    "dev",
                    name,
                    "nodad",
                )
                self.ip(
                    s,
                    "addr",
                    "add",
                    gateway(n, 4) + "/30" if link else target(n, 4) + "/32",
                    "dev",
                    name,
                )
            for af in FAMILIES[self.proto]:
                require(
                    not kernel(
                        self.proto,
                        json.loads(self.ip(s, "-" + str(af), "-j", "route", "show")),
                        s,
                        af,
                    )
                )

    def daemons(self):
        ROOT.mkdir(mode=0o755)
        for s in SIDES:
            (ROOT / s).mkdir(mode=0o755)
            os.chown(ROOT / s, pwd.getpwnam("frr").pw_uid, grp.getgrnam("frr").gr_gid)
            path = Path("/tmp") / s
            path.mkdir()
            for config in ("vtysh.conf", "frr.conf"):
                (path / config).touch(exist_ok=False)
        for name in ("zebra", "mgmtd", DAEMON[self.proto]):
            for s in SIDES:
                opts = ["-f", "/dev/null"] if name == "zebra" else []
                process = self.child(
                    [
                        *self.ns[s],
                        "/usr/lib/frr/" + name,
                        "-N",
                        s,
                        *opts,
                        "-P",
                        "0",
                        "-i",
                        str(ROOT / s / (name + ".pid")),
                    ]
                )
                for _ in range(60):
                    require(process.poll() is None)
                    if (ROOT / s / (name + ".vty")).is_socket():
                        break
                    time.sleep(0.1)
                else:
                    require(False)
        time.sleep(1.75)

    def load(self):
        for s in SIDES:
            require(
                sorted(self.vty(s, "-c", "show daemons").split())
                == sorted(["zebra", "mgmtd", DAEMON[self.proto]])
            )
            path = Path("/tmp") / (s + ".conf")
            with path.open("x", encoding="ascii") as f:
                f.write(self.source[s])
            self.vty(s, "-f", str(path))
        time.sleep(1)

    def capture(self):
        require(all(p.poll() is None for p in self.children))
        return {s: project(self.vty(s, "-c", "show running-config"), self.source[s]) for s in SIDES}

    def ready(self, s, online):
        cmd = (
            "show ipv6 ospf6 neighbor json" if self.proto == "ospf6" else "show isis neighbor json"
        )
        if neighbor(self.proto, self.show(s, cmd), s) != online:
            return False
        remote = peer_id(s)
        for af in FAMILIES[self.proto]:
            rows = json.loads(self.ip(s, "-" + str(af), "-j", "route", "show"))
            if kernel(self.proto, rows, s, af) != online:
                return False
            cmd = (
                ("show ip route " if af == 4 else "show ipv6 route ")
                + target(remote, af)
                + ("/32" if af == 4 else "/128")
                + " json"
            )
            if zebra(self.proto, self.show(s, cmd), s, af) != online:
                return False
        return True

    def checkpoint(self, online):
        deadline = time.monotonic() + (26 if online else 13)
        while time.monotonic() < deadline:
            if all(self.ready(s, online) for s in SIDES):
                break
            time.sleep(0.6)
        else:
            require(False)
        measurements = {}
        for s, n in NUMBERS.items():
            for af in FAMILIES[self.proto]:
                address = target(peer_id(s), af)
                if online:
                    r = command(
                        [
                            *self.ns[s],
                            "ping",
                            "-" + str(af),
                            "-I",
                            target(n, af),
                            "-n",
                            "-c",
                            "3",
                            "-s",
                            "1400",
                            "-i",
                            "0.25",
                            "-W",
                            "1",
                            address,
                        ]
                    )
                    require(
                        re.search(
                            r"(?m)^3 packets transmitted, 3 received, 0% packet loss,", r.stdout
                        )
                    )
                    result = "3/3"
                else:
                    r = command(
                        [*self.ns[s], "ip", "-" + str(af), "route", "get", address], check=False
                    )
                    require(r.returncode != 0 and "Network is unreachable" in r.stderr)
                    result = "unreachable"
                measurements[f"{s}-ipv{af}"] = result
        require(all(self.ready(s, online) for s in SIDES))
        return measurements

    def restore(self):
        self.ip("red", "link", "set", "Ethernet0", "up")
        restored = []
        for s, n in NUMBERS.items():
            (interface,) = json.loads(self.ip(s, "-j", "addr", "show", "dev", "Ethernet0"))
            assigned = {row["local"] for row in interface["addr_info"]}
            for addr in (f"fe80::{n}", f"2001:db8:100::{n}"):
                if addr not in assigned:
                    self.ip(s, "-6", "addr", "add", addr + "/64", "dev", "Ethernet0", "nodad")
                    restored.append(addr)
        return restored

    def measure(self):
        preflight(DAEMON[self.proto])
        for step in ("namespace", "interfaces", "daemons", "load"):
            self.phase = step
            getattr(self, step)()
        self.phase = "readback"
        captured = self.capture()
        self.phase = "initial"
        up = self.checkpoint(True)
        self.phase = "drop"
        self.ip("red", "link", "set", "Ethernet0", "down")
        self.phase = "withdrawal"
        down = self.checkpoint(False)
        self.phase = "restore"
        restored = self.restore()
        self.phase = "recovery"
        recovered = self.checkpoint(True)
        self.phase = "final"
        require(self.capture() == captured)
        return {
            "phase": "complete",
            "scoped": captured,
            "initial": up,
            "withdrawal": down,
            "ipv6_reapplied": restored,
            "recovery": recovered,
        }

    def close(self):
        for child in reversed(self.children):
            if child.poll() is None:
                try:
                    child.terminate()
                    child.wait(timeout=1)
                except (OSError, subprocess.TimeoutExpired):
                    pass


if __name__ == "__main__":
    lab = Lab(sys.argv[1], sys.argv[2:])
    try:
        result = lab.measure()
    except Exception:
        result = {"phase": lab.phase}
    finally:
        lab.close()
    print(json.dumps(result))
