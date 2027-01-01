"""Fixed, isolated IPv4 SONiC VS IS-IS guest."""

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

ROOT = Path("/run/frr")


def require(condition):
    if not condition:
        raise ValueError("Unexpected lab state")


def run(*argv):
    result = subprocess.run(
        argv, stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True, timeout=6
    )
    require(
        not re.search(
            r"(?im)^\s*(?:%|error|failed|unknown command|invalid input)",
            result.stdout + "\n" + result.stderr,
        )
    )
    return result.stdout


def project(text, source):
    """Keep the two interface sections and LAB process, checking exact readback."""
    owned = {"interface Ethernet0", "interface Loopback0", "router isis LAB"}

    def sections(raw, strict):
        current = ""
        result = []
        for line in raw.splitlines():
            if line in ("!", "exit", "end", ""):
                current = ""
                continue
            if not line.startswith(" "):
                current = line if line in owned else ""
                if not current:
                    require(not strict and not line.startswith(("router ", "interface ")))
                    continue
            if current:
                result.append((current, line))
            elif strict:
                require(False)
        return result

    expected = sections(source, True)
    actual = sections(text, False)
    require(expected and len(set(expected)) == len(expected) and sorted(expected) == sorted(actual))
    return "".join(line + "\n" for _, line in actual)


def start_daemons(children):
    ROOT.mkdir(mode=0o755)
    os.chown(ROOT, pwd.getpwnam("frr").pw_uid, grp.getgrnam("frr").gr_gid)
    for name in ("zebra", "mgmtd", "isisd"):
        options = ["-f", "/dev/null"] if name == "zebra" else []
        child = subprocess.Popen(
            ["/usr/lib/frr/" + name, *options, "-P", "0", "-i", str(ROOT / (name + ".pid"))],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        children.append(child)
        for _ in range(60):
            require(child.poll() is None)
            if (ROOT / (name + ".vty")).is_socket():
                break
            time.sleep(0.1)
        else:
            require(False)
    time.sleep(1.5)
    require(sorted(run("vtysh", "-c", "show daemons").split()) == ["isisd", "mgmtd", "zebra"])


def main():
    children = []
    step = "isolation"
    try:
        require(len(sys.argv) == 2)
        candidate = sys.argv[1]
        candidate.encode("ascii")
        require(os.getpid() == 1 and os.geteuid() == 0 and Path("/.dockerenv").is_file())
        require(os.statvfs("/").f_flag & os.ST_RDONLY and not ROOT.exists())
        mounts = {
            row[1]: row[2]
            for line in Path("/proc/mounts").read_text().splitlines()
            if len(row := line.split()) >= 3
        }
        require(all(mounts.get(path) == "tmpfs" for path in ("/run", "/tmp", "/var/tmp")))
        require(
            {
                row["ifname"]
                for row in json.loads(run("ip", "-j", "link", "show"))
                if "UP" in row["flags"]
            }
            == {"lo"}
        )
        for family in ("-4", "-6"):
            require(not json.loads(run("ip", family, "-j", "route", "show", "default")))
        require(
            all(
                run("/usr/lib/frr/" + name, "--version").startswith(name + " version 10.7.1\n")
                for name in ("zebra", "mgmtd", "isisd")
            )
        )
        step = "ethernet"
        run("ip", "link", "add", "Ethernet0", "type", "veth", "peer", "name", "peer0")
        for name in ("Ethernet0", "peer0"):
            run("ip", "link", "set", name, "addrgenmode", "none")
        run("ip", "addr", "add", "192.0.2.102/30", "dev", "Ethernet0")
        run("ip", "link", "set", "Ethernet0", "up")
        run("ip", "link", "set", "peer0", "up")
        run("ip", "link", "add", "Loopback0", "type", "dummy")
        run("ip", "addr", "add", "203.0.113.1/32", "dev", "Loopback0")
        run("ip", "link", "set", "Loopback0", "up")

        step = "daemons"
        start_daemons(children)
        step = "load"
        with Path("/tmp/isis.cfg").open("x", encoding="ascii") as stream:
            stream.write(candidate)
        run("vtysh", "-f", "/tmp/isis.cfg")
        time.sleep(2)

        step = "readback"
        captured = project(run("vtysh", "-c", "show running-config"), candidate)
        with Path("/tmp/ready").open("x", encoding="ascii") as stream:
            stream.write(captured)
        step = "wait"
        deadline = time.monotonic() + 360
        while not Path("/tmp/stop").exists() and time.monotonic() < deadline:
            time.sleep(0.25)
        step = "final_readback"
        require(captured == project(run("vtysh", "-c", "show running-config"), candidate))
        return {"phase": "complete"}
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
