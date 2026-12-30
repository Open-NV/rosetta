"""Controlled two-link static BFD trial in one signed, throwaway VyOS guest."""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
import time
import zipfile
from pathlib import Path

from lab.c8000v.bfd_path import PLAN, TALLIES, verify
from lab.vyos.bfd_static import peer
from lab.vyos.forwarding.probe import Failed, run, verify_topology

IMAGE = "/run/rosetta.py"
GATEWAYS = {"192.0.2.1": "primary", "192.0.2.3": "backup"}
PREFIXES = ("198.18.5.0/24", "198.51.100.0/24")
CONNECTED = {"192.0.2.0/29": "eth0", "203.0.113.0/24": "eth1"}
STABLE = tuple(n for n, (_, _, s) in PLAN.items() if s)
FAILURES = {
    "preflight",
    "isolation",
    "console",
    "configure",
    "commit",
    "readback",
    "namespace",
    "status",
    "packet-check",
    "peer-start",
    "peer-exit",
    "protocol",
    "cleanup",
    "internal",
} | peer.FAILURES
LAUNCH = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]
INIT = ["unset HISTFILE", "set +o history", "source /opt/vyatta/etc/functions/script-template"]


def candidate():
    if sys.argv[0] == IMAGE:
        with zipfile.ZipFile(IMAGE) as zipped:
            return zipped.read("lab/vyos/bfd_static/candidate.set").decode("ascii")
    return Path(__file__).with_name("candidate.set").read_text(encoding="ascii")


def require(ok, reason):
    if not ok:
        raise Failed(reason)


def emit(*fields):
    print("ROSETTA_BFD", *fields, flush=True)


def preflight():
    require(
        os.geteuid() == 0
        and sys.argv[0] == IMAGE
        and Path("/opt/vyatta/etc/functions/script-template").is_file()
        and any(
            line.split()[1:3] == ["/run", "tmpfs"]
            for line in Path("/proc/mounts").read_text().splitlines()
        ),
        "preflight",
    )
    names = run(["ip", "netns", "list"], "isolation")
    verify_topology(
        json.loads(run(["ip", "-j", "link", "show"], "isolation")),
        json.loads(run(["ip", "-4", "-j", "route", "show", "default"], "isolation"))
        + json.loads(run(["ip", "-6", "-j", "route", "show", "default"], "isolation")),
        names,
    )
    require(not names.strip(), "isolation")


def console(commands, reason, timeout=45):
    return run(LAUNCH, reason, ("\n".join(INIT + commands) + "\n").encode("ascii"), timeout)


def read():
    raw = console(["run show configuration commands"], "console")
    selected = []
    for line in raw.splitlines():
        if not line.startswith("set "):
            continue
        try:
            words = tuple(shlex.split(line))
        except ValueError:
            raise Failed("readback") from None
        if words[:2] == ("set", "protocols") or (
            words[:3] == ("set", "interfaces", "ethernet") and "address" in words[4:5]
        ):
            selected.append(line)
    return selected


def masks(lines):
    planned = [tuple(line.split()) for line in candidate().splitlines()]
    index = {words: i for i, words in enumerate(planned)}
    require(len(index) == len(planned), "preflight")
    result = []
    for line in lines:
        try:
            words = tuple(shlex.split(line))
        except ValueError:
            raise Failed("readback") from None
        require(words in index and len(words) == len(line.split()), "readback")
        mask = 0
        for k, (token, word) in enumerate(zip(line.split(), words, strict=True)):
            if token == "'" + word + "'":
                mask |= 1 << k
            else:
                require(token == word, "readback")
        result.append((index[words], mask))
    require(sorted(i for i, _ in result) == list(range(len(planned))), "readback")
    return ",".join(f"{i}-{bits}" for i, bits in result)


def configure():
    require(not read(), "preflight")
    lines = ["configure || exit 20"]
    lines.extend(line + " || exit 21" for line in candidate().splitlines())
    lines.extend(
        ["printf '\\nROSETTA_SET\\n'", "commit || exit 22", "printf '\\nROSETTA_DONE\\n'", "exit"]
    )
    reply = console(lines, "configure", 150)
    require("ROSETTA_SET" in reply, "configure")
    require("ROSETTA_DONE" in reply, "commit")
    emit("step", "committed")
    emit("read", masks(read()))


def state_of_peer(data):
    if not isinstance(data, list):
        return "unknown"
    matches = [x for x in data if isinstance(x, dict) and x.get("peer") == "192.0.2.1"]
    if len(matches) != 1:
        return "absent" if not matches else "other"
    value = matches[0].get("status")
    return value if value in ("up", "down", "init") else "other"


def kernel(rows):
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        return ["unknown"] * 3
    connected = all(
        [r.get("dev") for r in rows if r.get("dst") == net] == [port]
        for net, port in CONNECTED.items()
    )
    result = ["connected" if connected else "missing"]
    for net in PREFIXES:
        found = [r for r in rows if r.get("dst") == net]
        if not found:
            result.append("absent")
        elif len(found) == 1 and found[0].get("dev") == "eth0" and "nexthops" not in found[0]:
            result.append(GATEWAYS.get(found[0].get("gateway"), "other"))
        else:
            result.append("other")
    return result


def rib(data):
    if not isinstance(data, dict):
        return ["unknown"] * 2
    result = []
    for net in PREFIXES:
        paths = data.get(net, [])
        if not paths:
            result.append("absent")
            continue
        selected = [r for r in paths if isinstance(r, dict) and r.get("selected") is True]
        if not selected:
            result.append("inactive")
            continue
        if len(selected) != 1 or selected[0].get("protocol") != "static":
            result.append("other")
            continue
        path = selected[0]
        hops = path.get("nexthops", [])
        if len(hops) != 1 or not isinstance(hops[0], dict):
            result.append("other")
            continue
        gateway = GATEWAYS.get(hops[0].get("ip"))
        distance = path.get("distance")
        if gateway and type(distance) is int and 1 <= distance <= 255:
            result.append(gateway + "-" + str(distance))
        else:
            result.append("other")
    return result


def observe():
    def read_json(args):
        try:
            return json.loads(run(args, "status", timeout=6))
        except (Failed, ValueError):
            return None

    bfd = state_of_peer(read_json(["vtysh", "-c", "show bfd peers json"]))
    paths = rib(read_json(["vtysh", "-c", "show ip route static json"]))
    fib = kernel(read_json(["ip", "-j", "-4", "route", "show"]))
    return [bfd, *paths, *fib]


def good(name, values):
    up = PLAN[name][2] == "up"
    if up:
        return values == ["up", "primary-1", "primary-1", "connected", "primary", "primary"]
    return (
        values[0] == "down"
        and values[1] in ("absent", "inactive")
        and values[2:] == ["backup-200", "connected", "absent", "backup"]
    )


def consume(child):
    states_ok = True
    for name in PLAN:
        line = child.stdout.readline(16385)
        if line != f"phase {name}\n".encode():
            break
        emit("step", name)
        if name in STABLE:
            start = time.monotonic()
            time.sleep(2)
            for _ in range(2):
                values = observe()
                emit("state", name, *values)
                states_ok &= good(name, values)
                time.sleep(0.4)
            states_ok &= time.monotonic() - start < PLAN[name][0] - 1
    else:
        line = child.stdout.readline(16385)
    require(
        child.wait(timeout=12) == 0 and line and len(line) < 16385 and not child.stdout.read(1),
        "peer-exit",
    )
    obj = json.loads(line)
    status = obj["status"]
    series = obj["series"]
    require(
        status in peer.FAILURES | {"passed"} and list(series) == list(PLAN)[: len(series)],
        "protocol",
    )
    for name, row in series.items():
        require(
            set(row) == set(TALLIES)
            and all(type(v) is int and 0 <= v <= 4096 for v in row.values()),
            "protocol",
        )
        emit("row", name, ",".join(str(row[key]) for key in TALLIES))
    emit("result", status)
    if status != "passed":
        raise Failed(status)
    try:
        verify(series)
    except ValueError:
        raise Failed("packet-check") from None
    require(states_ok, "status")


def trial():
    preflight()
    configure()
    run(["ip", "netns", "add", peer.NAMESPACE], "namespace")
    try:
        for name in peer.PORTS:
            run(["ip", "link", "set", name, "netns", peer.NAMESPACE], "namespace")
            run(
                ["ip", "-n", peer.NAMESPACE, "link", "set", name, "up", "promisc", "on"],
                "namespace",
            )
        time.sleep(4)
        command = ["ip", "netns", "exec", peer.NAMESPACE, "python3", "-I", IMAGE, "peer"]
        with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL) as child:
            try:
                consume(child)
            finally:
                if child.poll() is None:
                    child.kill()
        emit("read", masks(read()))
    finally:
        run(["ip", "netns", "del", peer.NAMESPACE], "cleanup")
    emit("step", "complete")


def main():
    if sys.argv[1:] == ["peer"]:
        return peer.measure()
    print("\nROSETTA_STARTED", flush=True)
    try:
        trial()
        return 0
    except Failed as exc:
        reason = str(exc) if str(exc) in FAILURES else "internal"
    except Exception:
        reason = "internal"
    emit("fail", reason)
    return 1
