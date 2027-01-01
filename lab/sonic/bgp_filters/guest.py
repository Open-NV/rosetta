"""Run the image's CONFIG_DB handlers against its packaged routing daemons."""

import grp
import hashlib
import json
import os
import pwd
import re
import select
import subprocess
import sys
import time
import zipfile
from pathlib import Path

SOURCE = "e6a6e55a4f2b3c67347af27bb546594093c1ad0081cb45ef2a53c20d81f57caf"
DAEMON = "c475804bc8ad8bee50efef96f6c863a7b4ad502722ad6c76dfcdc2101d1b64ad"
ROOT = Path("/run/frr")
PEER = Path("/tmp/peer.zip")
PEERS = ("192.0.2.102", "2001:db8:1::2")
LOCAL = {4: ("198.51.100.0/25", "198.51.100.128/25"), 6: ("2001:db8:210::/64", "2001:db8:211::/64")}
REMOTE = {4: ("203.0.113.0/25", "203.0.113.128/25"), 6: ("2001:db8:110::/64", "2001:db8:111::/64")}


# Reviewed FRR output for this one input. Check both statement order and family
# scope before the peer starts, even when vtysh returned a successful exit code.
EXPECTED_ACTIVE = """\
ip prefix-list BLOCKED seq 10 permit 203.0.113.128/25 le 32
ip prefix-list LOCAL seq 10 permit 198.51.100.0/25
ip prefix-list PARTNER seq 10 permit 203.0.113.0/24 ge 25 le 26
ipv6 prefix-list BLOCKED-V6 seq 10 permit 2001:db8:111::/48 le 128
ipv6 prefix-list LOCAL-V6 seq 10 permit 2001:db8:210::/64
ipv6 prefix-list PARTNER-V6 seq 10 permit 2001:db8:110::/47 ge 64 le 72
route-map FROM-PARTNER deny 10
match ip address prefix-list BLOCKED
route-map FROM-PARTNER permit 20
match ip address prefix-list PARTNER
route-map FROM-PARTNER-V6 deny 10
match ipv6 address prefix-list BLOCKED-V6
route-map FROM-PARTNER-V6 permit 20
match ipv6 address prefix-list PARTNER-V6
route-map TO-PARTNER permit 10
match ip address prefix-list LOCAL
route-map TO-PARTNER-V6 permit 10
match ipv6 address prefix-list LOCAL-V6
router bgp 64512
bgp router-id 192.0.2.101
neighbor 192.0.2.102 remote-as 64513
neighbor 2001:db8:1::2 remote-as 64513
address-family ipv4 unicast
neighbor 192.0.2.102 activate
neighbor 192.0.2.102 route-map FROM-PARTNER in
neighbor 192.0.2.102 route-map TO-PARTNER out
exit-address-family
address-family ipv6 unicast
neighbor 2001:db8:1::2 activate
neighbor 2001:db8:1::2 route-map FROM-PARTNER-V6 in
neighbor 2001:db8:1::2 route-map TO-PARTNER-V6 out
exit-address-family""".splitlines()
NOTE = "% Configuration applied with notes:\nNo changes found to be committed!\n"


def require(ok):
    if not ok:
        raise ValueError("Unexpected isolated BGP trial state")


def run(*args):
    proc = subprocess.run(
        args, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=12
    )
    require(proc.returncode == 0)
    return proc.stdout


def vty(*commands):
    output = run("vtysh", *[word for cmd in commands for word in ("-c", cmd)])
    require(not re.search(r"(?m)^\s*%", output))
    return output


class Trial:
    def __init__(self):
        self.children = []
        self.report = {"phase": "isolation", "dispatch": []}

    def spawn(self, *args, pipe=False):
        child = subprocess.Popen(
            args,
            stdin=subprocess.PIPE if pipe else subprocess.DEVNULL,
            stdout=subprocess.PIPE if pipe else subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.children.append(child)
        return child

    def prepare(self):
        require(os.getpid() == 1 and os.geteuid() == 0 and Path("/.dockerenv").exists())
        require(os.statvfs("/").f_flag & os.ST_RDONLY)
        links = json.loads(run("ip", "-j", "link", "show"))
        require({row["ifname"] for row in links if "UP" in row["flags"]} == {"lo"})
        # Docker can expose inactive Linux fallback tunnel devices even with network none.
        require(
            {row["ifname"] for row in links}
            <= {
                "lo",
                "tunl0",
                "gre0",
                "gretap0",
                "erspan0",
                "ip_vti0",
                "ip6_vti0",
                "sit0",
                "ip6tnl0",
                "ip6gre0",
            }
        )
        for family in ("-4", "-6"):
            require(not json.loads(run("ip", family, "-j", "route", "show", "default")))
        require(hashlib.sha256(sys.argv[1].encode("ascii")).hexdigest() == SOURCE)
        from frrcfgd import frrcfgd

        require(hashlib.sha256(Path(frrcfgd.__file__).read_bytes()).hexdigest() == DAEMON)
        self.report["phase"] = "namespace"
        ns = self.spawn("unshare", "--net", "sleep", "220")
        for _ in range(60):
            if os.readlink(f"/proc/{ns.pid}/ns/net") != os.readlink("/proc/self/ns/net"):
                break
            time.sleep(0.05)
        else:
            require(False)
        self.other = ["nsenter", "-t", str(ns.pid), "-n"]
        run("ip", "link", "add", "Ethernet0", "type", "veth", "peer", "name", "peer0")
        run("ip", "link", "set", "peer0", "netns", str(ns.pid))
        for prefix, dev, address4, address6 in (
            ([], "Ethernet0", "192.0.2.101", "2001:db8:1::1"),
            (self.other, "peer0", *PEERS),
        ):
            run(*prefix, "ip", "link", "set", "lo", "up")
            run(*prefix, "ip", "link", "set", dev, "up")
            run(*prefix, "ip", "addr", "add", address4 + "/30", "dev", dev)
            run(*prefix, "ip", "-6", "addr", "add", address6 + "/64", "dev", dev, "nodad")
        self.report["phase"] = "redis"
        database = Path("/run/redis/sonic-db")
        database.mkdir(parents=True)
        (database / "database_config.json").write_bytes(
            Path("/etc/default/sonic-db/database_config.json").read_bytes()
        )
        sock = "/run/redis/redis.sock"
        self.spawn(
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
            sock,
        )
        for _ in range(80):
            if Path(sock).is_socket():
                break
            time.sleep(0.05)
        require(run("redis-cli", "-s", sock, "-n", "4", "DBSIZE").strip() == "0")
        require(
            run("redis-cli", "-s", sock, "-n", "4", "SET", "CONFIG_DB_INITIALIZED", "1").strip()
            == "OK"
        )
        self.report["phase"] = "metadata"
        self.metadata = {
            "localhost": {
                "frr_mgmt_framework_config": "true",
                "docker_routing_config_mode": "unified",
            }
        }
        metadata = Path("/tmp/metadata.json")
        metadata.write_text(json.dumps({"DEVICE_METADATA": self.metadata}))
        run("sonic-cfggen", "-j", str(metadata), "--write-to-db")
        ROOT.mkdir(mode=0o755)
        os.chown(ROOT, pwd.getpwnam("frr").pw_uid, grp.getgrnam("frr").gr_gid)
        for daemon in ("zebra", "mgmtd", "bgpd"):
            self.report["phase"] = daemon
            opts = ["-f", "/dev/null"] if daemon in {"zebra", "bgpd"} else []
            child = self.spawn(
                "/usr/lib/frr/" + daemon, *opts, "-P", "0", "-i", str(ROOT / (daemon + ".pid"))
            )
            for _ in range(120):
                require(child.poll() is None)
                if (ROOT / (daemon + ".vty")).is_socket():
                    break
                time.sleep(0.1)
            else:
                require(False)
        time.sleep(1.8)
        self.report["phase"] = "baseline"
        require(sorted(vty("show daemons").split()) == ["bgpd", "mgmtd", "zebra"])
        require(
            not any(
                x.startswith(("route-map ", "router bgp ", "ip prefix-list ", "ipv6 prefix-list "))
                for x in vty("show running-config").splitlines()
            )
        )
        # Use the packaged handler logic. Only its delivery mechanism changes:
        # vtysh contacts the three local processes without a full SONiC supervisor.
        frrcfgd.bgpd_client = self
        return frrcfgd.BGPConfigDaemon()

    def run_vtysh_command(self, table, command, daemons):
        require(command[0] == "vtysh" and command[1::2] == ["-c"] * (len(command) // 2))
        proc = subprocess.run(
            command, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=12
        )
        # This build reports an empty transaction when the route-map context
        # is re-entered. Retain the note and verify the actual match below.
        noted = table == "ROUTE_MAP" and command[-1].startswith("match ") and proc.stdout == NOTE
        if noted:
            self.report.setdefault("notes", []).append([command[-1], proc.stdout])
        success = proc.returncode == 0 and not proc.stderr and (not proc.stdout or noted)
        self.report["dispatch"].append([table, command[2::2], success])
        return success

    def load(self, daemon):
        self.report["phase"] = "write"
        name = Path("/tmp/candidate.json")
        name.write_text(sys.argv[1], encoding="ascii")
        run("sonic-cfggen", "-j", str(name), "--write-to-db")
        self.report["phase"] = "read"
        saved = json.loads(run("sonic-cfggen", "-d", "--print-data"))
        require(saved.pop("DEVICE_METADATA") == self.metadata)
        require(saved == json.loads(sys.argv[1]))
        self.report["database"] = saved
        for table, handler in daemon.table_handler_list:
            if table not in saved:
                continue
            self.report["phase"] = "apply-" + table
            rows = daemon.config_db.get_table(table)
            require(len(rows) == len(saved[table]))
            for key, data in sorted(rows.items()):
                handler(table, daemon.config_db.serialize_key(key), data)
        self.report["phase"] = "active"
        self.report["active"] = [
            line.strip()
            for line in vty("show running-config").splitlines()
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
        require(
            len(self.report["dispatch"]) == 28 and all(row[2] for row in self.report["dispatch"])
        )
        require(self.report["active"] == EXPECTED_ACTIVE)

    def originate(self, add, all_routes=False):
        for version, prefixes in LOCAL.items():
            vty(
                "configure terminal",
                "router bgp 64512",
                "no bgp network import-check",
                f"address-family ipv{version} unicast",
                *(
                    ("network " if add else "no network ") + prefix
                    for prefix in (prefixes if all_routes else prefixes[:1])
                ),
            )

    def observe(self, stage):
        deadline = time.monotonic() + 25
        target = ("00" if stage in ("before", "withdrawn") else "10") + (
            "01" if stage == "removed" else "11"
        )
        consecutive = 0
        while True:
            values = {}
            for version in (4, 6):
                routes = json.loads(vty(f"show bgp ipv{version} unicast json"))["routes"]
                selected = (*REMOTE[version], *LOCAL[version])
                require(set(routes) <= set(selected))
                values[str(version)] = "".join(
                    "1" if routes.get(prefix) else "0" for prefix in selected
                )
            self.report.setdefault("routes", {})[stage] = values
            consecutive = consecutive + 1 if list(values.values()) == [target, target] else 0
            if consecutive == 2:
                return
            require(time.monotonic() < deadline)
            time.sleep(0.4)

    def exchange(self):
        self.report["phase"] = "originate"
        self.originate(True, True)
        with zipfile.ZipFile(PEER, "x") as archive:
            for name, source in json.loads(sys.argv[2]).items():
                archive.writestr(name, source)
        child = self.spawn(*self.other, "python3", "-I", str(PEER), pipe=True)

        def signal(stage):
            self.report["phase"] = "peer-" + stage
            if stage != "before":
                child.stdin.write((stage + "\n").encode())
                child.stdin.flush()
            require(select.select([child.stdout], [], [], 70)[0])
            reply = child.stdout.readline(90).decode("ascii").strip()
            if re.fullmatch("fail-[a-z0-9-]{1,40}", reply):
                self.report["peer_error"] = reply
            require(reply == stage)
            self.report.setdefault("peer_events", []).append(stage)

        for stage in ("before", "advertised", "withdrawn", "restored"):
            signal(stage)
            self.observe(stage)
            signal("check")
        for cmd in ("remove", "replace"):
            signal(cmd)
            self.originate(cmd == "replace")
            signal(cmd + "d")
            self.observe(cmd + "d")
        signal("finish")
        require(child.wait(timeout=5) == 0)
        self.report["phase"] = "complete"

    def run(self):
        try:
            daemon = self.prepare()
            self.load(daemon)
            self.exchange()
        except Exception as error:
            self.report["error"] = type(error).__name__
            trace = error.__traceback__
            while trace:
                if (
                    trace.tb_frame.f_code.co_filename == "<string>"
                    and trace.tb_frame.f_code.co_name not in {"require", "run", "vty"}
                ):
                    self.report["guest_line"] = trace.tb_lineno
                trace = trace.tb_next
        finally:
            for child in reversed(self.children):
                if child.poll() is None:
                    child.terminate()
                try:
                    child.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
        return self.report


if __name__ == "__main__":
    print(json.dumps(Trial().run()))
