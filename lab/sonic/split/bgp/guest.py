"""Run packaged FRR inside one disposable SONiC VS container, never on the host."""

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

ROOT = Path("/run/frr")
LOCAL = ("192.0.2.101/30", "2001:db8:1::1/64")
PEER = ("192.0.2.102/30", "2001:db8:1::2/64")
PREFIX = {4: "203.0.113.0/24", 6: "2001:db8:44::/64"}


def require(ok):
    if not ok:
        raise ValueError("Unexpected image state")


def command(*args):
    return subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=8)


def checked(*args):
    proc = command(*args)
    require(proc.returncode == 0)
    return proc.stdout


def vty(show):
    output = checked("vtysh", "-c", show)
    require(not re.search(r"(?m)^\s*%", output))
    return output


def diagnostic(proc):
    text = (proc.stdout + proc.stderr).lower()
    return {
        "exit": proc.returncode,
        "unknown": "unknown command" in text,
        "diagnostic": bool(text.strip()),
        "no_change_note": "no changes found to be committed" in text,
        "line_numbers": [int(n) for n in re.findall(r"\bline\s+(\d+)", text)],
    }


def probe(files):
    package = checked("dpkg-query", "-W", "-f=" + "$" + "{Version}", "frr").strip()
    require(re.fullmatch(r"[a-zA-Z0-9+.:~_-]{1,96}", package))
    defaults = Path("/etc/frr/daemons").read_text().splitlines()
    settings = [line.split("=")[1] for line in defaults if line in ("bgpd=yes", "bgpd=no")]
    version = checked("/usr/lib/frr/bgpd", "--version")
    syntax = {}
    for name, contents in files.items():
        path = Path("/tmp") / (name + ".cfg")
        path.write_text(contents)
        syntax[name] = diagnostic(command("vtysh", "-C", "-f", str(path)))
    return {
        "package": package,
        "packaged_bgpd": settings[0] if len(settings) == 1 else "unknown",
        "disable_rpki_build_flag": "--disable-rpki" in version,
        "rpki_module_present": any(Path("/usr/lib").glob("**/bgpd_rpki.so")),
        "syntax": syntax,
    }


def peer_status(peer):
    require(select.select([peer.stdout], [], [], 50)[0])
    return json.loads(peer.stdout.readline())


def observation(version):
    peer = PEER[version == 6].split("/")[0]
    neighbors = json.loads(vty("show bgp neighbors " + peer + " json"))
    up = neighbors.get(peer, {}).get("bgpState") == "Established"
    raw = vty(f"show bgp ipv{version} flowspec detail")
    target = PREFIX[version]
    return {
        "established": up,
        "destination": target in raw,
        "tcp": bool(re.search(r"(?i)\b(?:tcp|(?:proto(?:col)?|next.header)\D{0,12}6)\b", raw)),
        "port_443": bool(re.search(r"\b443\b", raw)),
        "lines": len(raw.strip().splitlines()),
    }


def observe(report, stage, expected):
    report["phase"] = stage
    readings = {}
    for version in (4, 6):
        for _ in range(8):
            reading = observation(version)
            if reading["established"] and reading["destination"] == (version in expected):
                break
            time.sleep(0.4)
        readings[str(version)] = reading
    report["states"][stage] = readings
    return all(
        item["established"] and item["destination"] == (int(key) in expected)
        for key, item in readings.items()
    )


def trial():
    report = {"phase": "isolation", "states": {}}
    children = []

    def spawn(*args, pipe=False):
        child = subprocess.Popen(
            args,
            text=True,
            stdin=subprocess.PIPE if pipe else subprocess.DEVNULL,
            stdout=subprocess.PIPE if pipe else subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        children.append(child)
        return child

    try:
        require(os.getpid() == 1 and os.geteuid() == 0 and Path("/.dockerenv").exists())
        require(os.statvfs("/").f_flag & os.ST_RDONLY)
        links = json.loads(checked("ip", "-j", "link", "show"))
        require({row["ifname"] for row in links if "UP" in row["flags"]} == {"lo"})
        for option in ("-4", "-6"):
            require(not json.loads(checked("ip", option, "-j", "route", "show", "default")))
        files = json.loads(sys.argv[1])
        report["phase"] = "package"
        report.update(probe(files))
        report["phase"] = "ethernet"
        ns = spawn("unshare", "--net", "sleep", "160")
        for _ in range(60):
            if os.readlink(f"/proc/{ns.pid}/ns/net") != os.readlink("/proc/self/ns/net"):
                break
            time.sleep(0.05)
        else:
            require(False)
        other = ["nsenter", "-t", str(ns.pid), "-n"]
        checked("ip", "link", "add", "Ethernet0", "type", "veth", "peer", "name", "peer0")
        checked("ip", "link", "set", "peer0", "netns", str(ns.pid))
        for prefix, dev, addresses in (([], "Ethernet0", LOCAL), (other, "peer0", PEER)):
            checked(*prefix, "ip", "link", "set", "lo", "up")
            checked(*prefix, "ip", "link", "set", dev, "up")
            checked(*prefix, "ip", "addr", "add", addresses[0], "dev", dev)
            checked(*prefix, "ip", "-6", "addr", "add", addresses[1], "dev", dev, "nodad")
        checked("ip", "addr", "add", "192.0.2.105/30", "dev", "Ethernet0")
        checked(*other, "ip", "addr", "add", "192.0.2.106/30", "dev", "peer0")
        ROOT.mkdir(mode=0o755)
        os.chown(ROOT, pwd.getpwnam("frr").pw_uid, grp.getgrnam("frr").gr_gid)
        daemons = ["zebra", "mgmtd", "bgpd"]
        for daemon in daemons:
            report["phase"] = daemon
            opts = ["-f", "/dev/null"] if daemon != "mgmtd" else []
            child = spawn(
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
        report["phase"] = "baseline"
        require(sorted(vty("show daemons").split()) == sorted(daemons))
        require("router bgp" not in vty("show running-config"))
        report["phase"] = "load"
        report["load"] = diagnostic(command("vtysh", "-f", "/tmp/flowspec.cfg"))
        report["link_load"] = diagnostic(command("vtysh", "-f", "/tmp/link-state.cfg"))
        time.sleep(3)
        report["phase"] = "readback"
        running = vty("show running-config").splitlines()
        selected = {line.strip() for line in files["flowspec"].splitlines()}
        selected.update(line.strip() for line in files["link-state"].splitlines())
        selected.add("address-family link-state link-state")
        report["active"] = [
            line
            for line in running
            if line.strip() in selected and line.strip() not in ("!", "exit")
        ]
        require(report["load"]["exit"] == 0 and not report["load"]["unknown"])
        report["phase"] = "peer"
        for filename, text in (("peer_worker.py", sys.argv[2]), ("speaker.py", sys.argv[3])):
            (Path("/tmp") / filename).write_text(text)
        peer = spawn(*other, "/usr/bin/python3", "-B", "/tmp/speaker.py", pipe=True)
        report["peer"] = peer_status(peer)
        require(report["peer"].get("negotiated") == [4, 6])
        report["phase"] = "baseline-tables"
        require(observe(report, "before", ()))
        for stage, expected in (("announce", (4, 6)), ("withdraw-4", (6,)), ("withdraw-6", ())):
            peer.stdin.write(stage + "\n")
            peer.stdin.flush()
            require(peer_status(peer) == {"sent": stage})
            require(observe(report, stage, expected))
        report["ls_established"] = (
            json.loads(vty("show bgp neighbors 192.0.2.106 json"))
            .get("192.0.2.106", {})
            .get("bgpState")
            == "Established"
        )
        require(report["ls_established"] and report["peer"]["link_state"] == "negotiated")
        report["topology"] = {}
        setting = "distribute bgp-fabric-link-state instance-id 100"
        for name, cmd in (
            ("baseline", None),
            ("export", setting),
            ("remove", "no distribute bgp-fabric-link-state"),
        ):
            report["phase"] = name
            row = report["topology"][name] = {}
            if cmd:
                row["apply"] = diagnostic(
                    command(
                        "vtysh",
                        "-c",
                        "configure terminal",
                        "-c",
                        "router bgp 64512",
                        "-c",
                        "address-family link-state link-state",
                        "-c",
                        cmd,
                    )
                )
            row["configured"] = "  " + setting in vty("show running-config").splitlines()
            peer.stdin.write(name + "\n")
            peer.stdin.flush()
            row["received"] = peer_status(peer)
            local = vty("show bgp link-state link-state")
            row["local_types"] = [
                int(value) for value in re.findall(r"(?m)^[ *i>]+\[(\d+)\]\[", local)
            ]
            require(row["received"].get("stage") == name)
        before, active, after = report["topology"].values()
        require(not before["configured"] and not before["received"]["active"])
        require(active["configured"] and active["received"]["active"] > 0)
        require(not after["configured"] and not after["received"]["active"])
        report["phase"] = "complete"
    except Exception as exc:
        report["error"] = type(exc).__name__
        tb = exc.__traceback__
        while tb.tb_next:
            tb = tb.tb_next
        report["error_line"] = tb.tb_lineno
        if report["phase"] in ("peer", "before", "announce", "withdraw-4", "withdraw-6"):
            summary = {}
            for addr in ("192.0.2.102", "2001:db8:1::2", "192.0.2.106"):
                try:
                    rows = json.loads(vty("show bgp neighbors " + addr + " json"))
                    item = rows.get(addr, {})
                    summary[addr] = {
                        "state": item.get("bgpState"),
                        "families": sorted(item.get("addressFamilyInfo", {})),
                    }
                except Exception:
                    summary[addr] = None
            report["neighbors"] = summary
    finally:
        for child in reversed(children):
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
    return report


if __name__ == "__main__":
    print(json.dumps(trial()))
