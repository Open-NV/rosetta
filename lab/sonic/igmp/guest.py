"""Fixed direct-FRR IGMP query and join check inside the isolated SONiC image."""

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

IFACE = "Ethernet8"
PEER = "igmppeer8"
GROUP = "232.64.0.1"
SOURCE = "192.0.2.100"
JOIN_COMMAND = "ip igmp join 232.64.0.1 192.0.2.100"
ADDRESS = "192.0.2.8/24"
PEER_ADDRESS = "192.0.2.9/24"
INSTANCE = "igmp-qual"
SOCKET = Path("/run/frr") / INSTANCE
TMP = Path("/tmp") / INSTANCE
DAEMONS = ("zebra", "mgmtd", "pimd")
CONFIGS = {
    "initial": (
        "ip igmp",
        "ip igmp version 3",
        "ip igmp query-interval 125",
        "ip igmp query-max-response-time 80",
        "ip igmp last-member-query-interval 25",
        "ip igmp last-member-query-count 3",
    ),
    "changed": (
        "ip igmp",
        "ip igmp version 3",
        "ip igmp query-interval 150",
        "ip igmp query-max-response-time 80",
        "ip igmp last-member-query-interval 25",
        "ip igmp last-member-query-count 3",
    ),
    "restored": (
        "ip igmp",
        "ip igmp version 3",
        "ip igmp query-interval 125",
        "ip igmp query-max-response-time 80",
        "ip igmp last-member-query-interval 25",
        "ip igmp last-member-query-count 3",
    ),
}
STEPS = ("preflight", "interface", "daemons", "initial", "join", "changed", "restored", "final")


def require(ok):
    if not ok:
        raise ValueError("unexpected isolated FRR IGMP state")


def command(argv, *, check=True):
    result = subprocess.run(
        argv, stdin=subprocess.DEVNULL, text=True, capture_output=True, timeout=8, check=False
    )
    if check:
        require(result.returncode == 0)
    return result


def safe_text(argv):
    result = command(argv)
    require(
        not re.search(
            r"(?im)(^\s*%|unknown command|processing failure|invalid input|^\s*error)",
            result.stdout + "\n" + result.stderr,
        )
    )
    return result.stdout


def preflight():
    require(os.getpid() == 1 and os.geteuid() == 0 and Path("/.dockerenv").is_file())
    require(os.statvfs("/").f_flag & os.ST_RDONLY and not SOCKET.parent.exists())
    mounts = {
        item[1]: item[2]
        for line in Path("/proc/mounts").read_text().splitlines()
        if (item := line.split())
    }
    require(all(mounts.get(path) == "tmpfs" for path in ("/run", "/tmp", "/var/tmp")))
    links = json.loads(safe_text(["ip", "-j", "link", "show"]))
    require({r["ifname"] for r in links if "UP" in r["flags"]} == {"lo"})
    for family in ("-4", "-6"):
        require(not json.loads(safe_text(["ip", family, "-j", "route", "show", "default"])))
    require(
        all(
            safe_text(["/usr/lib/frr/" + name, "--version"]).startswith(name + " version 10.7.1\n")
            for name in DAEMONS
        )
    )
    rows = [
        line
        for line in Path("/etc/frr/daemons").read_text().splitlines()
        if line.startswith("pimd=")
    ]
    require(rows == ["pimd=no"])


NOTE = "% Configuration applied with notes:\nNo changes found to be committed!\n"
JOIN_SAVED = "ip igmp join-group 232.64.0.1 192.0.2.100"


def vty(*commands):
    argv = [
        "vtysh",
        "--config_dir",
        str(TMP),
        "--vty_socket",
        str(SOCKET),
    ]
    for item in commands:
        argv += ["-c", item]
    if commands[0] == "configure terminal":
        result = command(argv)
        require(result.stdout in ("", NOTE) and result.stderr == "")
        return "no-changes-note" if result.stdout else "quiet"
    return safe_text(argv)


def configure(*lines):
    require(
        lines
        in (
            CONFIGS["initial"],
            (CONFIGS["changed"][2],),
            (CONFIGS["restored"][2],),
            (JOIN_COMMAND,),
            ("no " + JOIN_COMMAND,),
        )
    )
    return vty("configure terminal", "interface " + IFACE, *lines, "exit", "end")


def project_config(raw):
    current = None
    observed = []
    interfaces_seen = 0
    allowed = set().union(*(set(lines) for lines in CONFIGS.values()))
    for line in raw.splitlines():
        if line in ("!", "exit", "end", ""):
            if line in ("!", "exit", "end"):
                current = None
            continue
        if not line.startswith(" "):
            if line == "router pim":
                require(current is None)
            elif line.startswith(("interface ", "router ")):
                require(line == "interface " + IFACE and interfaces_seen == 0)
                interfaces_seen += 1
            current = IFACE if line == "interface " + IFACE else None
            continue
        if current == IFACE:
            item = line.strip()
            require(item in allowed or item == JOIN_SAVED)
            observed.append(item)
    require(len(observed) == len(set(observed)))
    require(interfaces_seen == 1)
    return tuple(observed)


def config_readback(expected, join):
    observed = project_config(vty("show running-config"))
    # FRR suppresses the defaults. Verify both independently via live state.
    wanted = {
        line for line in expected if line not in {"ip igmp version 3", "ip igmp query-interval 125"}
    }
    if join:
        wanted.add(JOIN_SAVED)
    require(set(observed) == wanted)
    return sorted(observed)


def interface_readback():
    raw = json.loads(vty("show ip igmp interface " + IFACE + " json"))
    require(type(raw) is dict and set(raw) == {IFACE})
    row = raw[IFACE]
    require(
        type(row) is dict
        and row.get("version") == 3
        and row.get("querier") == "local"
        and row.get("timerQueryInterval") in (125, 150)
        and row.get("timerQueryResponseIntervalMsec") == 8000
        and row.get("lastMemberQueryCount") == 3
        and row.get("timerLastMemberQueryMsec") == 7500
    )
    return {
        "version": row["version"],
        "local_querier": True,
        "query_interval": row["timerQueryInterval"],
        "query_response_msec": row["timerQueryResponseIntervalMsec"],
        "last_member_count": row["lastMemberQueryCount"],
        "last_member_timeout_msec": row["timerLastMemberQueryMsec"],
    }


def join_readback(present):
    raw = json.loads(vty("show ip igmp join json"))
    require(type(raw) is dict and raw.get("vrf") == "default")
    interfaces = set(raw) - {"vrf"}
    if not present:
        require(not interfaces)
        return False
    require(interfaces == {IFACE})
    row = raw[IFACE]
    require(type(row) is dict and row.get("name") == IFACE)
    groups = row.get("groups")
    require(type(groups) is list and len(groups) == 1 and type(groups[0]) is dict)
    group = groups[0]
    require(group.get("group") == GROUP and group.get("source") == SOURCE)
    require(group["primaryAddr"] == ADDRESS.split("/")[0])
    require(set(group) == {"group", "source", "primaryAddr", "sockFd", "upTime"})
    return True


class Trial:
    def __init__(self):
        self.children = []
        self.phase = "preflight"
        self.observations = {}

    def child(self, argv):
        process = subprocess.Popen(
            argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        self.children.append(process)
        return process

    def setup_interface(self):
        safe_text(["ip", "link", "add", IFACE, "type", "veth", "peer", "name", PEER])
        safe_text(["ip", "addr", "add", ADDRESS, "dev", IFACE])
        safe_text(["ip", "addr", "add", PEER_ADDRESS, "dev", PEER])
        for name in (IFACE, PEER):
            safe_text(["ip", "link", "set", name, "addrgenmode", "none"])
            safe_text(["ip", "link", "set", name, "up"])
        links = json.loads(safe_text(["ip", "-j", "link", "show"]))
        require({r["ifname"] for r in links if r["ifname"] in (IFACE, PEER)} == {IFACE, PEER})
        self.observations["interface"] = "private-veth-ready"

    def start_daemons(self):
        SOCKET.parent.mkdir(mode=0o755)
        SOCKET.mkdir(mode=0o755)
        os.chown(SOCKET, pwd.getpwnam("frr").pw_uid, grp.getgrnam("frr").gr_gid)
        TMP.mkdir(mode=0o700)
        for filename in ("vtysh.conf", "frr.conf"):
            (TMP / filename).touch(exist_ok=False)
        for name in DAEMONS:
            process = self.child(
                [
                    "/usr/lib/frr/" + name,
                    "-N",
                    INSTANCE,
                    *(["-f", "/dev/null"] if name == "zebra" else []),
                    "-P",
                    "0",
                    "-i",
                    str(SOCKET / (name + ".pid")),
                ]
            )
            for _ in range(60):
                require(process.poll() is None)
                if (SOCKET / (name + ".vty")).is_socket():
                    break
                time.sleep(0.1)
            else:
                require(False)
        time.sleep(1.5)
        require(sorted(vty("show daemons").split()) == sorted(DAEMONS))
        self.observations["daemons"] = list(DAEMONS)

    def measure(self):
        require(sys.argv[1:] == [])
        preflight()
        self.phase = "interface"
        self.setup_interface()
        self.phase = "daemons"
        self.start_daemons()
        self.phase = "initial"
        self.observations["initial"] = self.observe(
            CONFIGS["initial"], False, configure(*CONFIGS["initial"])
        )
        self.phase = "join"
        self.observations["join"] = self.observe(CONFIGS["initial"], True, configure(JOIN_COMMAND))
        self.observations["join_command_exit"] = 0
        for phase in ("changed", "restored"):
            self.phase = phase
            lines = CONFIGS[phase]
            self.observations[phase] = self.observe(lines, True, configure(lines[2]))
        self.phase = "final"
        self.observations["final"] = self.observe(
            CONFIGS["initial"], False, configure("no " + JOIN_COMMAND)
        )
        return {
            "phase": "complete",
            "execution": "direct-packaged-frr",
            "config_db_applied": False,
            "normal_startup": False,
            "hardware_tested": False,
            "observations": self.observations,
        }

    @staticmethod
    def observe(expected, joined, response):
        return {
            "response": response,
            "config": config_readback(expected, joined),
            "interface": interface_readback(),
            "joined": join_readback(joined),
        }

    def close(self):
        for process in reversed(self.children):
            if process.poll() is None:
                try:
                    process.terminate()
                    process.wait(timeout=1)
                except (OSError, subprocess.TimeoutExpired):
                    pass


def main():
    if sys.argv[1:]:
        print(json.dumps({"phase": "input-rejected"}))
        return
    trial = Trial()
    try:
        result = trial.measure()
    except Exception:
        result = {
            "phase": trial.phase,
            "execution": "direct-packaged-frr",
            "config_db_applied": False,
            "completed_observations": sorted(trial.observations),
        }
    finally:
        trial.close()
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
