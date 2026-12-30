"""Isolated packaged-FRR PBR forwarding probe (executed in its own container)."""

from __future__ import annotations

import grp
import hashlib
import ipaddress
import json
import os
import pwd
import re
import select
import socket
import struct
import subprocess
import time
from pathlib import Path

ROOT = Path("/run/frr")
PACKET_OUTGOING = 4
TARGET = "198.18.0.100"
MATCH = "198.51.100.10"
CONTROL = "198.51.100.20"
STEPS = (
    "preflight",
    "namespaces",
    "interfaces",
    "daemons",
    "baseline-matched-source",
    "baseline-control-source",
    "policy-install",
    "policy-readback",
    "withdrawal-readback",
    "policy-matched-source",
    "policy-control-source",
    "policy-withdraw",
    "withdrawn-matched-source",
    "withdrawn-control-source",
)
POLICY = """nexthop-group LAB-B
 nexthop 203.0.113.6 Ethernet8
!
pbr-map LAB-IN seq 10
 match src-ip 198.51.100.10/32
 set nexthop-group LAB-B
!
interface Ethernet0
 pbr-policy LAB-IN
!
"""

WITHDRAW = """interface Ethernet0
 no pbr-policy LAB-IN
!
"""


ERRORS = (
    "unknown command",
    "configuration failed",
    "failed to connect",
    "timeout",
    "aborted",
    "invalid input",
    "error",
    "warning",
    "rejected",
    "locked",
    "not running",
    "processing failure",
    "command incomplete",
    "ambiguous",
    "not connected",
    "refused",
    "configuration is",
    "permission denied",
    "not found",
    "failed",
    "cannot",
    "can't",
    "deprecated",
    "no configuration changes",
    "commit complete",
    "committed successfully",
    "no changes",
    "not available",
    "already exists",
    "not supported",
    "mgmtd",
    "zebra",
    "pbrd",
    "%",
    "none",
)


def diagnosis(exc, lab):
    category = "other"
    output = ""
    if isinstance(exc, subprocess.CalledProcessError):
        category = "cli-output" if exc.returncode == 0 else "nonzero"
        output = ((exc.stdout or "") + (exc.stderr or "")).lower()
    elif isinstance(exc, subprocess.TimeoutExpired):
        category = "timeout"
    elif isinstance(exc, OSError):
        category = "system"
    elif isinstance(exc, ValueError):
        category = "validation"
        output = str(exc).lower()
    return {
        "category": category,
        "marker": next((key for key in ERRORS[:-1] if key in output), "none"),
        "frr_exited": [proc.poll() is not None for proc in lab.children[-3:]],
        "return_code": exc.returncode if isinstance(exc, subprocess.CalledProcessError) else None,
        "policy_state": lab.policy_state(),
    }


def require(ok):
    if not ok:
        raise ValueError("unexpected isolated PBR state")


def command(argv, *, check=True, timeout=6):
    return subprocess.run(
        argv, stdin=subprocess.DEVNULL, text=True, capture_output=True, timeout=timeout, check=check
    )


def run(argv):
    result = command(argv)
    if re.search(
        r"(?im)(^\s*%|unknown command|processing failure|invalid input|^\s*error)",
        result.stdout + "\n" + result.stderr,
    ):
        raise subprocess.CalledProcessError(result.returncode, argv, result.stdout, result.stderr)
    return result.stdout


def preflight():
    require(os.getpid() == 1 and os.geteuid() == 0 and Path("/.dockerenv").is_file())
    require(os.statvfs("/").f_flag & os.ST_RDONLY and not ROOT.exists())
    mounts = {
        s[1]: s[2] for line in Path("/proc/mounts").read_text().splitlines() if (s := line.split())
    }
    require(all(mounts.get(k) == "tmpfs" for k in ("/run", "/tmp", "/var/tmp")))
    links = json.loads(run(["ip", "-j", "link", "show"]))
    require({r["ifname"] for r in links if "UP" in r["flags"]} == {"lo"})
    require(
        all(
            not json.loads(run(["ip", af, "-j", "route", "show", "default"])) for af in ("-4", "-6")
        )
    )
    require(Path("/proc/sys/net/ipv4/ip_forward").read_text().strip() == "1")
    require(Path("/proc/sys/net/ipv4/conf/all/rp_filter").read_text().strip() == "0")
    for daemon in ("zebra", "mgmtd", "pbrd"):
        require(
            run(["/usr/lib/frr/" + daemon, "--version"]).startswith(daemon + " version 10.7.1\n")
        )
    defaults = Path("/etc/frr/daemons").read_text().splitlines()
    require([s for s in defaults if s.startswith("pbrd=")] == ["pbrd=no"])


def scoped_readback(text, attached):
    """Require the exact policy, nexthop and interface context. Drop all unrelated output."""
    expected = {
        "nexthop-group LAB-B": [" nexthop 203.0.113.6 Ethernet8"],
        "pbr-map LAB-IN seq 10": [" match src-ip 198.51.100.10/32", " set nexthop-group LAB-B"],
    }
    if attached:
        expected["interface Ethernet0"] = [" pbr-policy LAB-IN"]
    seen = {}
    parent = None
    for line in text.splitlines():
        if not line.startswith(" "):
            parent = line if line in expected else None
            if parent:
                require(parent not in seen)
                seen[parent] = []
            else:
                require(not line.startswith(("pbr-map ", "nexthop-group ")))
            continue
        if parent:
            seen[parent].append(line)
        else:
            require(
                not line.lstrip().startswith(("pbr-policy ", "match src-ip ", "set nexthop-group "))
            )
    require(seen.keys() == expected.keys())
    for key, lines in expected.items():
        require(sorted(seen[key]) == sorted(lines))
    return "".join(line + "\n" for key in expected for line in (key, *seen[key], "!"))


class Lab:
    def __init__(self):
        self.children = []
        self.ns = {"router": [], "client": [], "a": [], "b": []}
        self.step = "preflight"

    def child(self, argv):
        p = subprocess.Popen(
            argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        self.children.append(p)
        return p

    def ip(self, side, *args):
        return run([*self.ns[side], "ip", *args])

    def vty(self, *args):
        return run(
            ["vtysh", "--config_dir", "/tmp/router", "--vty_socket", str(ROOT / "router"), *args]
        )

    def namespace(self, side):
        p = self.child(["unshare", "--net", "sleep", "150"])
        for _ in range(40):
            require(p.poll() is None)
            if os.readlink(f"/proc/{p.pid}/ns/net") != os.readlink("/proc/self/ns/net"):
                self.ns[side] = ["nsenter", "-t", str(p.pid), "-n"]
                return
            time.sleep(0.05)
        require(False)

    def namespaces(self):
        for side in ("client", "a", "b"):
            self.namespace(side)
        # Create each veth pair in the router namespace, then move the peer.
        for remote, name, peer in (
            ("client", "Ethernet0", "peer0"),
            ("a", "Ethernet4", "peer4"),
            ("b", "Ethernet8", "peer8"),
        ):
            self.ip("router", "link", "add", name, "type", "veth", "peer", "name", peer)
            pid = self.ns[remote][2]
            self.ip("router", "link", "set", peer, "netns", pid)
            self.ip(remote, "link", "set", peer, "name", name)

    def interfaces(self):
        for side in self.ns:
            self.ip(side, "link", "set", "lo", "up")
        addrs = {
            "router": {
                "Ethernet0": "203.0.113.9/30",
                "Ethernet4": "203.0.113.1/30",
                "Ethernet8": "203.0.113.5/30",
            },
            "client": {"Ethernet0": "203.0.113.10/30"},
            "a": {"Ethernet4": "203.0.113.2/30"},
            "b": {"Ethernet8": "203.0.113.6/30"},
        }
        for side, rows in addrs.items():
            for dev, addr in rows.items():
                self.ip(side, "link", "set", dev, "up")
                self.ip(side, "addr", "add", addr, "dev", dev)
        self.ip("client", "addr", "add", MATCH + "/32", "dev", "lo")
        self.ip("client", "addr", "add", CONTROL + "/32", "dev", "lo")
        for side in ("a", "b"):
            self.ip(side, "addr", "add", TARGET + "/32", "dev", "lo")
            self.ip(
                side,
                "route",
                "add",
                "198.51.100.0/24",
                "via",
                "203.0.113.1" if side == "a" else "203.0.113.5",
            )
        self.ip("client", "route", "add", TARGET + "/32", "via", "203.0.113.9")
        self.ip("router", "route", "add", TARGET + "/32", "via", "203.0.113.2", "dev", "Ethernet4")
        self.ip(
            "router", "route", "add", "198.51.100.0/24", "via", "203.0.113.10", "dev", "Ethernet0"
        )
        for side, rows in addrs.items():
            require(
                run([*self.ns[side], "sysctl", "-n", "net.ipv4.conf.all.rp_filter"]).strip() == "0"
            )
            require(
                run([*self.ns[side], "sysctl", "-n", "net.ipv4.conf.default.rp_filter"]).strip()
                == "0"
            )
            for dev in rows:
                require(
                    run([*self.ns[side], "sysctl", "-n", f"net.ipv4.conf.{dev}.rp_filter"]).strip()
                    == "0"
                )

    def daemons(self):
        ROOT.mkdir(mode=0o755)
        d = ROOT / "router"
        d.mkdir(mode=0o755)
        os.chown(d, pwd.getpwnam("frr").pw_uid, grp.getgrnam("frr").gr_gid)
        cfg = Path("/tmp/router")
        cfg.mkdir()
        (cfg / "vtysh.conf").touch()
        (cfg / "frr.conf").touch()
        for name in ("zebra", "mgmtd", "pbrd"):
            argv = [
                "/usr/lib/frr/" + name,
                "-N",
                "router",
                "-P",
                "0",
                "-i",
                str(d / (name + ".pid")),
            ]
            if name == "zebra":
                argv[1:1] = ["-f", "/dev/null"]
            process = self.child(argv)
            for _ in range(60):
                require(process.poll() is None)
                if (d / (name + ".vty")).is_socket():
                    break
                time.sleep(0.1)
            else:
                require(False)
        time.sleep(1.5)

    def ping(self, source):
        result = command(
            [*self.ns["client"], "ping", "-n", "-c", "3", "-W", "1", "-I", source, TARGET],
            timeout=8,
        )
        require(
            result.returncode == 0
            and re.search(r"(?m)^3 packets transmitted, 3 received, 0% packet loss,", result.stdout)
        )

    @staticmethod
    def checksum(data):
        if len(data) & 1:
            data += b"\x00"
        words = struct.unpack("!" + "H" * (len(data) // 2), data)
        total = sum(words)
        while total >> 16:
            total = (total & 0xFFFF) + (total >> 16)
        return (~total) & 0xFFFF

    @classmethod
    def probe_sequence(cls, frame, packet_type, source):
        if packet_type != PACKET_OUTGOING or len(frame) < 14 + 20 + 8:
            return None
        if struct.unpack("!H", frame[12:14])[0] != 0x0800:
            return None
        packet = frame[14:]
        if packet[0] >> 4 != 4:
            return None
        header_len = (packet[0] & 0x0F) * 4
        total_len = struct.unpack("!H", packet[2:4])[0]
        if header_len < 20 or total_len < header_len + 8 or total_len > len(packet):
            return None
        packet = packet[:total_len]
        if packet[9] != socket.IPPROTO_ICMP or cls.checksum(packet[:header_len]) != 0:
            return None
        if str(ipaddress.ip_address(packet[12:16])) != source:
            return None
        if str(ipaddress.ip_address(packet[16:20])) != TARGET:
            return None
        icmp = packet[header_len:]
        if icmp[0] != 8 or icmp[1] != 0 or cls.checksum(icmp) != 0:
            return None
        return struct.unpack("!H", icmp[6:8])[0]

    def observe(self, source, expected):
        sockets = {}
        try:
            for dev in ("Ethernet4", "Ethernet8"):
                sock = socket.socket(socket.AF_PACKET, socket.SOCK_RAW, socket.htons(0x0003))
                sock.bind((dev, 0x0003))
                sock.setblocking(False)
                sockets[dev] = sock
            self.ping(source)
            found = {dev: [] for dev in sockets}
            deadline = time.monotonic() + 0.5
            while time.monotonic() < deadline:
                ready, _, _ = select.select(list(sockets.values()), [], [], 0.05)
                for sock in ready:
                    frame, addr = sock.recvfrom(65535)
                    dev = addr[0]
                    sequence = self.probe_sequence(frame, addr[2], source)
                    if sequence is not None:
                        found[dev].append(sequence)
            require(found[expected] == [1, 2, 3])
            other = "Ethernet8" if expected == "Ethernet4" else "Ethernet4"
            require(found[other] == [])
            return {"interface": expected, "sequences": found[expected]}
        finally:
            for sock in sockets.values():
                sock.close()

    def source_pair(self, prefix, matched_interface):
        self.step = prefix + "-matched-source"
        matched = self.observe(MATCH, matched_interface)
        self.step = prefix + "-control-source"
        control = self.observe(CONTROL, "Ethernet4")
        return {"matched": matched, "control": control}

    def apply(self):
        path = Path("/tmp/policy.conf")
        path.write_text(POLICY, encoding="ascii")
        self.vty("-f", str(path))
        time.sleep(0.5)
        self.step = "policy-readback"
        return scoped_readback(self.vty("-c", "show running-config"), True)

    def policy_state(self):
        try:
            text = self.vty("-c", "show running-config")
            for flag in (True, False):
                try:
                    scoped_readback(text, flag)
                    return "attached" if flag else "detached"
                except ValueError:
                    pass
        except (ValueError, OSError, subprocess.SubprocessError):
            pass
        return "unknown"

    def withdraw(self):
        path = Path("/tmp/withdraw.conf")
        path.write_text(WITHDRAW, encoding="ascii")
        # Select only the daemon that owns the interface policy. The checks
        # after removal still use the combined vtysh running configuration.
        self.vty("-d", "pbrd", "-f", str(path))
        time.sleep(0.5)

    def measure(self):
        self.step = "preflight"
        preflight()
        for step in ("namespaces", "interfaces", "daemons"):
            self.step = step
            getattr(self, step)()
        baseline = self.source_pair("baseline", "Ethernet4")
        self.step = "policy-install"
        attached = self.apply()
        selected = self.source_pair("policy", "Ethernet8")
        self.step = "policy-withdraw"
        self.withdraw()
        self.step = "withdrawal-readback"
        detached = scoped_readback(self.vty("-c", "show running-config"), False)
        restored = self.source_pair("withdrawn", "Ethernet4")
        return {
            "phase": "complete",
            "attached": attached,
            "detached": detached,
            "step": "complete",
            "baseline": baseline,
            "pbr_selected": selected,
            "policy_removed": restored,
            "policy_sha256": hashlib.sha256(POLICY.encode("ascii")).hexdigest(),
            "probe": "3 IPv4 ICMP echoes per source per phase",
            "matched_source": MATCH,
            "control_source": CONTROL,
            "target": TARGET,
            "pbrd_enabled_for_trial": True,
            "startup_setting_changed": False,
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
    lab = Lab()
    try:
        output = lab.measure()
    except Exception as exc:
        output = {"phase": "failed", "step": lab.step if lab.step in STEPS else "preflight"}
        if lab.step == "policy-withdraw":
            output["diagnosis"] = diagnosis(exc, lab)
    finally:
        lab.close()
    print(json.dumps(output))
