"""Isolated daemon replay using the unmodified packaged frrcfgd executable."""

import grp
import hashlib
import importlib.util
import json
import os
import pwd
import sys
import time
from pathlib import Path

DAEMONS = ("zebra", "mgmtd", "staticd", "bgpd", "bfdd", "ospfd", "pimd")
METADATA = {
    "frr_mgmt_framework_config": "true",
    "docker_routing_config_mode": "unified",
    "use_template_render_for_restore": "false",
}
TRAFFIC = Path("/tmp/traffic.py")


def base_trial():
    path = Path("/tmp/bgp_base.py")
    path.write_text(sys.argv[3], encoding="ascii")
    spec = importlib.util.spec_from_file_location("bgp_base", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


base = base_trial()
run, require, vty = base.run, base.require, base.vty


def active():
    return [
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


def redis(*args):
    return run("redis-cli", "-s", "/run/redis/redis.sock", "-n", "4", *args).strip()


def wait_for(ready, seconds=12):
    deadline = time.monotonic() + seconds
    while not ready():
        require(time.monotonic() < deadline)
        time.sleep(0.2)


class Replay(base.Trial):
    def link(self, local, remote, v4, v6, other4, other6):
        child = self.spawn("unshare", "--net", "sleep", "200")
        pid = str(child.pid)
        wait_for(lambda: os.readlink(f"/proc/{pid}/ns/net") != os.readlink("/proc/self/ns/net"))
        ns = ["nsenter", "-t", pid, "-n"]
        run("ip", "link", "add", local, "type", "veth", "peer", "name", remote)
        run("ip", "link", "set", remote, "netns", pid)
        for cmd, name, address4, address6 in (([], local, v4, v6), (ns, remote, other4, other6)):
            run(*cmd, "ip", "link", "set", "lo", "up")
            run(*cmd, "ip", "link", "set", name, "up")
            run(*cmd, "ip", "addr", "add", address4 + "/30", "dev", name)
            run(*cmd, "ip", "-6", "addr", "add", address6 + "/64", "dev", name, "nodad")
        return ns

    def prepare(self):
        require(os.getpid() == 1 and os.geteuid() == 0 and Path("/.dockerenv").exists())
        require(os.statvfs("/").f_flag & os.ST_RDONLY)
        require(hashlib.sha256(sys.argv[1].encode("ascii")).hexdigest() == base.SOURCE)
        links = json.loads(run("ip", "-j", "link", "show"))
        require({link["ifname"] for link in links if "UP" in link["flags"]} == {"lo"})
        for family in ("-4", "-6"):
            require(not json.loads(run("ip", family, "-j", "route", "show", "default")))
        for path in ("ipv4/ip_forward", "ipv6/conf/all/forwarding"):
            require((Path("/proc/sys/net") / path).read_text().strip() == "1")
        from frrcfgd import frrcfgd

        require(hashlib.sha256(Path(frrcfgd.__file__).read_bytes()).hexdigest() == base.DAEMON)
        require(set(frrcfgd.BgpdClientMgr.ALL_DAEMONS) == set(DAEMONS))
        self.report = {"phase": "namespace"}
        self.other = self.link("Ethernet0", "peer0", "192.0.2.101", "2001:db8:1::1", *base.PEERS)
        sender = self.link(
            "Ethernet4", "sender0", "192.0.2.105", "2001:db8:2::1", "192.0.2.106", "2001:db8:2::2"
        )
        self.sender_pid = sender[2]
        run(*sender, "ip", "route", "add", "default", "via", "192.0.2.105")
        run(*sender, "ip", "-6", "route", "add", "default", "via", "2001:db8:2::1")
        TRAFFIC.write_text(sys.argv[4], encoding="ascii")
        self.report["phase"] = "redis"
        db = Path("/run/redis/sonic-db")
        db.mkdir(parents=True)
        (db / "database_config.json").write_bytes(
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
            "--notify-keyspace-events",
            "Khg",
        )
        wait_for(lambda: Path(sock).is_socket())
        require(redis("DBSIZE") == "0")
        candidate = json.loads(sys.argv[1])
        self.config = {"DEVICE_METADATA": {"localhost": METADATA}, **candidate}
        name = Path("/tmp/candidate.json")
        name.write_text(json.dumps(self.config))
        run("sonic-cfggen", "-j", str(name), "--write-to-db")
        require(redis("SET", "CONFIG_DB_INITIALIZED", "1") == "OK")
        require(json.loads(run("sonic-cfggen", "-d", "--print-data")) == self.config)
        self.report["database"] = self.config

        base.ROOT.mkdir(mode=0o755)
        os.chown(base.ROOT, pwd.getpwnam("frr").pw_uid, grp.getgrnam("frr").gr_gid)
        # frrcfgd creates its proxy socket as root. FRR uses /run/frr for VTYs.
        require(Path("/etc/frr").stat().st_uid == 0)
        for daemon in DAEMONS:
            self.report["phase"] = daemon
            child = self.spawn(
                "/usr/lib/frr/" + daemon, "-P", "0", "-i", str(base.ROOT / (daemon + ".pid"))
            )
            wait_for(
                lambda: child.poll() is not None or (base.ROOT / (daemon + ".vty")).is_socket()
            )
            require(child.poll() is None)
        time.sleep(1.8)
        self.report["phase"] = "baseline"
        self.report["daemons"] = sorted(vty("show daemons").split())
        require(self.report["daemons"] == sorted(DAEMONS))
        self.report["baseline"] = active()
        require(not self.report["baseline"])
        self.report["phase"] = "frrcfgd"
        return self.spawn("/usr/local/bin/frrcfgd")

    def load(self, daemon):
        self.manager = daemon
        wait_for(lambda: daemon.poll() is not None or redis("PUBSUB", "NUMPAT") == "1", 35)
        require(daemon.poll() is None and Path("/etc/frr/bgpd_client_sock").is_socket())
        self.report["phase"] = "replay"
        self.report["active"] = active()
        require(self.report["active"] == base.EXPECTED_ACTIVE)
        # Exercise actual keyspace notifications without replacing a filter
        # or sending any configuration directly to the routing processes.
        for value in ("192.0.2.109", "192.0.2.101"):
            self.report["phase"] = "live-update"
            require(redis("HSET", "BGP_GLOBALS|default", "router_id", value) == "0")
            expected = [
                ("bgp router-id " + value) if line.startswith("bgp router-id ") else line
                for line in base.EXPECTED_ACTIVE
            ]
            wait_for(lambda: daemon.poll() is not None or active() == expected)
            require(daemon.poll() is None)
            self.report.setdefault("router_ids", []).append(value)
        require(json.loads(run("sonic-cfggen", "-d", "--print-data")) == self.config)
        require(active() == base.EXPECTED_ACTIVE)

    def originate(self, add, all_routes=False):
        if all_routes or len(sys.argv) == 5:
            return super().originate(add, all_routes)
        # Keep the networks in the local BGP table. Only the export policy
        # changes during this second experiment.
        self.report["phase"] = "release" if add else "hold"
        hold = json.loads(sys.argv[5])
        target = self.config if add else {"DEVICE_METADATA": self.config["DEVICE_METADATA"], **hold}
        expected = list(base.EXPECTED_ACTIVE)
        for suffix in ("", "-V6"):
            name = "TO-PARTNER" + suffix
            key = name + "|5"
            db_key = "ROUTE_MAP|" + key
            if add:
                require(redis("DEL", db_key) == "1")
            else:
                rule = hold["ROUTE_MAP"][key]
                require(rule == {"route_operation": "deny", "match_prefix_set": "LOCAL" + suffix})
                require(
                    redis(
                        "HSET",
                        db_key,
                        "route_operation",
                        "deny",
                        "match_prefix_set",
                        rule["match_prefix_set"],
                    )
                    == "2"
                )
                start = expected.index("route-map " + name + " permit 10")
                expected[start:start] = ["route-map " + name + " deny 5", expected[start + 1]]
        require(json.loads(run("sonic-cfggen", "-d", "--print-data")) == target)
        wait_for(lambda: active() == expected, 12)
        snapshot = active()
        require(snapshot == expected)
        self.report.setdefault("live_rules", {})["release" if add else "hold"] = snapshot

    def observe(self, stage):
        if len(sys.argv) == 6 and stage == "removed":
            # The peer has confirmed withdrawal. Both local routes must
            # still be present along with the permitted partner route.
            for version in (4, 6):
                routes = json.loads(vty(f"show bgp ipv{version} unicast json"))["routes"]
                prefixes = (*base.REMOTE[version], *base.LOCAL[version])
                require(set(routes) <= set(prefixes))
                bits = "".join("1" if routes.get(prefix) else "0" for prefix in prefixes)
                self.report["routes"].setdefault(stage, {})[str(version)] = bits
                require(bits == "1011")
        else:
            super().observe(stage)
        require(self.manager.poll() is None)
        if stage not in ("before", "advertised", "withdrawn", "restored"):
            return
        self.report["phase"] = "traffic-" + stage
        counts = json.loads(
            run("python3", "-I", str(TRAFFIC), self.sender_pid, self.other[2], stage)
        )
        self.report.setdefault("traffic", {})[stage] = counts
        allowed = 8 if stage in ("advertised", "restored") else 0
        require(counts == {v: {"control": 8, "allowed": allowed, "blocked": 0} for v in ("4", "6")})


if __name__ == "__main__":
    print(json.dumps(Replay().run()))
