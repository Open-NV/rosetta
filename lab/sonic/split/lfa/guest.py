"""Three isolated IS-IS endpoints for the Ethernet repair trial."""

import json
import os
import re
import runpy
import subprocess
import sys
import time
from contextlib import ExitStack
from pathlib import Path

ENDS = ("red", "blue")
ALL = (*ENDS, "green")


def require(ok):
    if not ok:
        raise ValueError("Unexpected repair lab state")


def namespaces(lab):
    # The disposable Docker namespace routes between the two private ends.
    lab.ns = {"green": []}
    for key in ("ipv4/ip_forward", "ipv6/conf/all/forwarding"):
        require(Path("/proc/sys/net", key).read_text().strip() == "1")
    for side in ENDS:
        child = lab.child(["unshare", "--net", "sleep", "150"])
        for _ in range(50):
            require(child.poll() is None)
            if os.readlink(f"/proc/{child.pid}/ns/net") != os.readlink("/proc/self/ns/net"):
                break
            time.sleep(0.05)
        else:
            require(False)
        lab.ns[side] = ["nsenter", "-t", str(child.pid), "-n"]
        require(not any("UP" in row["flags"] for row in json.loads(lab.ip(side, "-j", "link"))))
    lab.ip("red", "link", "add", "Ethernet0", "type", "veth", "peer", "name", "pair0")
    lab.ip("red", "link", "set", "pair0", "netns", lab.ns["blue"][2])
    lab.ip("blue", "link", "set", "pair0", "name", "Ethernet0")


def triangle(lab):
    for side, port, addr in (("red", "Ethernet0", 5), ("blue", "Ethernet4", 9)):
        lab.ip("green", "link", "add", port, "type", "veth", "peer", "name", "pair4")
        lab.ip("green", "link", "set", "pair4", "netns", lab.ns[side][2])
        lab.ip(side, "link", "set", "pair4", "name", "Ethernet4")
        for host, dev, n in ((side, "Ethernet4", addr), ("green", port, addr + 1)):
            lab.ip(host, "link", "set", dev, "addrgenmode", "none")
            lab.ip(host, "link", "set", dev, "up")
            lab.ip(host, "addr", "add", f"203.0.113.{n}/30", "dev", dev)
            for ip in (f"fe80::{n}", f"2001:db8:{100 + addr - 1}::{n}"):
                lab.ip(host, "-6", "addr", "add", ip + "/64", "dev", dev, "nodad")


def setup(base, lab):
    base["preflight"]("isisd")
    namespaces(lab)
    lab.interfaces()
    triangle(lab)
    lab.daemons()
    lab.load()


def read_config(base, lab, side, expected):
    # Return only the reviewed blocks. FRR orders commands and expands the timer.
    text = lab.vty(side, "-c", "show running-config")
    lines = text.splitlines()
    sections = [s for s in lines if s.startswith(("interface ", "router "))]
    require(
        set(sections)
        == {s for s in expected.splitlines() if s.startswith(("interface ", "router "))}
    )
    require(len(sections) == len(set(sections)))
    result = []
    for section in sections:
        first = lines.index(section)
        result.extend([*lines[first : lines.index("exit", first)], "!"])
    return ("\n".join(result) + "\n").replace(base["TIMERS"], base["GEN"])


def route(base, lab, side, af):
    remote = base["peer_id"](side)
    dst = base["target"](remote, af)
    prefix = dst + ("/32" if af == 4 else "/128")
    cmd = ("show ip route " if af == 4 else "show ipv6 route ") + prefix + " json"
    data = lab.show(side, cmd)
    require(list(data) == [prefix])
    (row,) = data[prefix]
    require(row["protocol"] == "isis" and row["distance"] == 115 and row["table"] == 254)
    require(row["vrfName"] == "default" and row["prefix"] == prefix)
    require(all(row[k] is True for k in ("selected", "destSelected", "installed")))
    (hop,) = row["nexthops"]
    require(hop["active"] is True and hop["fib"] is True)
    (kernel,) = json.loads(lab.ip(side, "-" + str(af), "-j", "route", "show", "exact", prefix))
    require(kernel["dst"] == dst and kernel["protocol"] == "isis")
    require(kernel["gateway"] == hop["ip"] and kernel["dev"] == hop["interfaceName"])
    backups = row.get("backupNexthops", [])
    require(hop.get("backupIndex", []) == list(range(len(backups))))
    require(all(h["active"] is True for h in backups))
    return {
        "metric": row["metric"],
        "installed": [hop["interfaceName"], hop["ip"]],
        "backup": [[h["interfaceName"], h["ip"]] for h in backups],
    }


def ping_args(base, lab, side, af, count):
    n = base["NUMBERS"][side]
    return [
        *lab.ns[side],
        "ping",
        "-" + str(af),
        "-n",
        "-D",
        "-c",
        str(count),
        "-i",
        "0.15",
        "-W",
        "1",
        "-I",
        base["target"](n, af),
        base["target"](3 - n, af),
    ]


def cut(base, lab):
    """Keep probes running across the single link failure in both families."""
    with ExitStack() as stack:
        streams = {}
        for af in (4, 6):
            streams[af] = stack.enter_context(
                subprocess.Popen(
                    ping_args(base, lab, "red", af, 60),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    stdin=subprocess.DEVNULL,
                    text=True,
                )
            )
        time.sleep(2)
        before = time.time()
        lab.ip("red", "link", "set", "Ethernet0", "down")
        after = time.time()
        result = {"link_command_ms": round((after - before) * 1000)}
        for af, proc in streams.items():
            stdout, errors = proc.communicate(timeout=13)
            require(proc.returncode in (0, 1) and "60 packets transmitted" in stdout)
            pattern = (
                r"(?m)^\[(\d+\.\d+)\] \d+ bytes from "
                + re.escape(base["target"](2, af))
                + r": icmp_seq=(\d+) "
            )
            received = [(float(t), int(i)) for t, i in re.findall(pattern, stdout)]
            prior = [t for t, i in received if t < before]
            later = [t for t, i in received if t > after]
            require(prior and later)
            seq = [i for t, i in received]
            require(len(seq) == len(set(seq)) and set(seq) <= set(range(1, 61)))
            result[str(af)] = {
                "sent": 60,
                "replies": len(received),
                "missing_sequences": sorted(set(range(1, 61)) - set(seq)),
                "last_reply_before_ms": round((max(prior) - before) * 1000),
                "first_reply_after_ms": round((min(later) - after) * 1000),
                "diagnostics_present": bool(errors.strip()),
            }
        return result


EXCLUDE = "isis fast-reroute lfa level-2 exclude interface Ethernet4"
STAGES = ("protected", "excluded", "reinstated", "cut", "recovered")


def exclude(base, lab, side, enable):
    result = base["command"](
        [
            *lab.ns[side],
            "vtysh",
            "--config_dir",
            "/tmp/" + side,
            "--vty_socket",
            str(base["ROOT"] / side),
            "-c",
            "configure terminal",
            "-c",
            "interface Ethernet0",
            "-c",
            EXCLUDE if enable else "no " + EXCLUDE,
        ],
        check=False,
    )
    messages = [s.strip() for s in (result.stdout + "\n" + result.stderr).splitlines() if s.strip()]
    if not messages and result.returncode == 0:
        return "accepted"
    if messages == ["% Configuration applied with notes:", "No changes found to be committed!"]:
        return "no-change-note"
    return "diagnostic"


def measure(base, lab, result):
    setup(base, lab)
    for name in STAGES:
        result["phase"] = name
        stage = result["observations"][name] = {}
        if name in ("excluded", "reinstated"):
            stage["commands"] = {s: exclude(base, lab, s, name == "excluded") for s in ENDS}
        if name == "cut":
            stage["during"] = cut(base, lab)
        elif name == "recovered":
            stage["ipv6_reapplied"] = lab.restore()
        if name != "cut":
            time.sleep(13 if name in ("protected", "recovered") else 8)
        for side in ALL:
            row = stage[side] = {"config": read_config(base, lab, side, lab.source[side])}
            if side == "green":
                continue
            for af in (4, 6):
                state = row[str(af)] = route(base, lab, side, af)
                ping = base["command"](ping_args(base, lab, side, af, 3), check=False)
                match = re.search(r"(?m)^3 packets transmitted, (\d+) received,", ping.stdout)
                require(match)
                repeated = route(base, lab, side, af) == state
                state.update(replies=int(match[1]), repeated=repeated)
        require(all(child.poll() is None for child in lab.children))
    result["phase"] = "complete"


def main():
    path = Path("/tmp/interior.py")
    with path.open("x", encoding="ascii") as stream:
        stream.write(sys.argv[1])
    base = runpy.run_path(str(path))
    # The original helper iterates SIDES when loading and stopping the daemons.
    # Only the two ends have loopbacks and use its address and restore helpers.
    base["Lab"].__init__.__globals__["SIDES"] = ALL
    lab = base["Lab"]("isis", sys.argv[2:])
    result = {"phase": "setup", "observations": {}}
    try:
        measure(base, lab, result)
    except Exception as exc:
        result["error"] = type(exc).__name__
        tb = exc.__traceback__
        while tb.tb_next:
            tb = tb.tb_next
        result["error_line"] = tb.tb_lineno
        result["function"] = tb.tb_frame.f_code.co_name
    finally:
        lab.close()
    print(json.dumps(result))


if __name__ == "__main__":
    main()
