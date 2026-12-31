"""One signed VyOS guest with two private Ethernet hubs and two synthetic peers."""

from __future__ import annotations

import json
import os
import re
import select
import shlex
import subprocess
import sys
import time
import zipfile
from pathlib import Path

from lab.vyos.bgp_transit import peer, traffic
from lab.vyos.forwarding.probe import Failed, run, verify_topology

IMAGE = "/run/rosetta.py"
INPUTS = ("lab/vyos/filter_review/candidate.set", "lab/vyos/bgp_transit/support.set")
LAUNCH = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]
INIT = ["unset HISTFILE", "set +o history", "source /opt/vyatta/etc/functions/script-template"]
NAMES = ("rosetta-peer", "rosetta-sender")


def planned():
    if sys.argv[0] == IMAGE:
        with zipfile.ZipFile(IMAGE) as z:
            return [line for name in INPUTS for line in z.read(name).decode("ascii").splitlines()]
    return [
        line
        for name in INPUTS
        for line in (Path(__file__).resolve().parents[3] / name).read_text().splitlines()
    ]


def emit(*fields):
    print("ROSETTA_BGP", *fields, flush=True)


def require(condition, reason):
    if not condition:
        raise Failed(reason)


def preflight():
    require(
        os.geteuid() == 0
        and sys.argv[0] == IMAGE
        and Path("/opt/vyatta/etc/functions/script-template").is_file()
        and any(
            row.split()[1:3] == ["/run", "tmpfs"]
            for row in Path("/proc/mounts").read_text().splitlines()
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


def console(lines, phase, timeout=45):
    return run(LAUNCH, phase, ("\n".join(INIT + lines) + "\n").encode("ascii"), timeout)


def read():
    selected = []
    for line in console(["run show configuration commands"], "console").splitlines():
        if not line.startswith("set "):
            continue
        words = shlex.split(line)
        if words[1:2] in (["policy"], ["protocols"]) or (
            words[1:3] == ["interfaces", "ethernet"] and words[4:5] == ["address"]
        ):
            selected.append(line)
    return selected


def masks(lines, expected):
    commands = [tuple(shlex.split(row)) for row in planned()]
    index = {row: i for i, row in enumerate(commands)}
    result = []
    for line in lines:
        tokens = tuple(shlex.split(line))
        require(tokens in index, "readback-unknown")
        raw = line.split(" ")
        require(len(raw) == len(tokens), "readback-fields")
        mask = 0
        for i, (value, word) in enumerate(zip(raw, tokens)):
            if value == "'" + word + "'":
                mask |= 1 << i
            else:
                require(value == word, "readback-quotes")
        result.append((index[tokens], mask))
    require(sorted(i for i, _ in result) == sorted(expected), "readback-content")
    return [f"{i}-{bits}" for i, bits in result]


def configure(phase):
    rows = planned()
    targets = [
        i
        for i, line in enumerate(rows)
        if line.endswith(("network " + peer.OUTBOUND[4][0], "network " + peer.OUTBOUND[6][0]))
    ]
    require(len(rows) == 50 and len(targets) == 2, "inputs")
    changes = rows if phase == "initial" else [rows[i] for i in targets]
    expected = set(range(len(rows)))
    if phase == "removed":
        changes = [row.replace("set ", "delete ", 1) for row in changes]
        expected.difference_update(targets)
    lines = [
        "configure || exit 20",
        *(line + " || exit 21" for line in changes),
        "printf '\\nROSETTA_SET\\n'",
        "commit || exit 22",
        "printf '\\nROSETTA_DONE\\n'",
        "exit",
    ]
    result = console(lines, "configure-" + phase, 140)
    require("ROSETTA_SET" in result and "ROSETTA_DONE" in result, "commit-" + phase)
    emit("step", "commit-" + phase)
    encoded = masks(read(), expected)
    for i in range(0, len(encoded), 10):
        emit("read", phase, ",".join(encoded[i : i + 10]))


def endpoint(namespace, dev, v4, v6, via4, via6, created):
    run(["ip", "netns", "add", namespace], "namespace")
    created.append(namespace)
    run(["ip", "link", "set", dev, "netns", namespace], "namespace")

    def ip(*args):
        run(["ip", "-n", namespace, *args], "endpoint")

    ip("link", "set", "lo", "up")
    ip("link", "set", dev, "up")
    ip("-4", "addr", "add", v4 + "/30", "dev", dev)
    ip("-6", "addr", "add", v6 + "/64", "dev", dev, "nodad")
    ip("-4", "route", "add", "default", "via", via4, "dev", dev)
    ip("-6", "route", "add", "default", "via", via6, "dev", dev)
    if namespace == NAMES[0]:
        for addr in ("203.0.113.7", "203.0.113.135"):
            ip("-4", "addr", "add", addr + "/32", "dev", "lo")
        for addr in ("2001:db8:110::7", "2001:db8:111::7"):
            ip("-6", "addr", "add", addr + "/128", "dev", "lo", "nodad")


def summarize(version, table, routes):
    # Each field follows the order inbound permitted, inbound blocked,
    # locally originated permitted, locally originated blocked.
    if (
        not isinstance(table, dict)
        or not isinstance(table.get("routes"), dict)
        or not isinstance(routes, list)
    ):
        raise Failed("table-format")
    bits = []
    fib = []
    for network in (*peer.INBOUND[version], *peer.OUTBOUND[version]):
        entries = table["routes"].get(network, [])
        require(isinstance(entries, list), "table-format")
        bits.append("1" if entries else "0")
        rows = [row for row in routes if row.get("dst") == network]
        if not rows:
            fib.append("absent")
        elif len(rows) != 1:
            fib.append("multiple")
        elif rows[0].get("type") == "blackhole":
            fib.append("blackhole")
        elif rows[0].get("dev") == "eth0" and rows[0].get("gateway") == (
            "192.0.2.102" if version == 4 else "2001:db8:1::2"
        ):
            fib.append("peer")
        else:
            fib.append("other")
    return ["".join(bits), *fib]


def sample():
    result = []
    for version in (4, 6):
        table = json.loads(run(["vtysh", "-c", f"show bgp ipv{version} unicast json"], "rib"))
        routes = json.loads(run(["ip", "-j", f"-{version}", "route", "show"], "fib"))
        result.extend(summarize(version, table, routes))
    return result


def expected(stage):
    learned = stage in {"advertised", "restored", "removed", "replaced"}
    bits = ("10" if learned else "00") + ("01" if stage == "removed" else "11")
    return [bits, "peer" if learned else "absent", "absent", "blackhole", "blackhole"] * 2


def settle(stage):
    last = None
    deadline = time.monotonic() + 28
    while True:
        values = sample()
        if values == expected(stage) and last == values:
            emit("state", stage, *values)
            return True
        if time.monotonic() >= deadline:
            emit("state", stage, *values)
            return False
        last = values
        time.sleep(1)


def signal(child, command):
    if command != "before":
        child.stdin.write((command + "\n").encode("ascii"))
        child.stdin.flush()
    require(select.select([child.stdout], [], [], 105)[0], "peer-timeout")
    reply = child.stdout.readline(80).decode("ascii").strip()
    if re.fullmatch("fail-[a-z0-9-]{1,40}", reply):
        raise Failed("peer-" + reply[5:])
    require(reply == command, "peer-" + command)
    emit("step", "peer-" + command)


def exercise(child):
    valid = True
    for stage in peer.STAGES:
        signal(child, stage)
        valid &= settle(stage)
        try:
            counts = traffic.measure(stage)
        except Exception:
            raise Failed("traffic-" + stage) from None
        emit("counts", stage, *counts)
        valid &= counts == (8, 8 if stage in {"advertised", "restored"} else 0, 0) * 2
        signal(child, "check")
    for action, phase in (("remove", "removed"), ("replace", "replaced")):
        signal(child, action)
        configure(phase)
        signal(child, phase)
        valid &= settle(phase)
    signal(child, "finish")
    require(child.wait(timeout=12) == 0, "peer-exit")
    require(valid, "observations")


def trial():
    preflight()
    require(not read(), "baseline")
    emit("step", "baseline")
    configure("initial")
    created = []
    try:
        endpoint(
            NAMES[0],
            "eth2",
            "192.0.2.102",
            "2001:db8:1::2",
            "192.0.2.101",
            "2001:db8:1::1",
            created,
        )
        endpoint(
            NAMES[1], "eth3", "192.0.2.9", "2001:db8:2::2", "192.0.2.10", "2001:db8:2::1", created
        )
        emit("step", "endpoints")
        with subprocess.Popen(
            ["ip", "netns", "exec", NAMES[0], "python3", "-I", IMAGE, "peer"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        ) as child:
            try:
                exercise(child)
            finally:
                if child.poll() is None:
                    child.kill()
    finally:
        for name in reversed(created):
            run(["ip", "netns", "delete", name], "cleanup")
    emit("step", "cleanup")


def main():
    if sys.argv[1:]:
        namespace = NAMES[1] if sys.argv[1] == "send" else NAMES[0]
        if sys.argv[0] != IMAGE or not Path("/proc/self/ns/net").samefile(
            "/run/netns/" + namespace
        ):
            return 2
    if sys.argv[1:] == ["peer"]:
        return peer.worker()
    if len(sys.argv) == 3 and sys.argv[1] in ("receive", "send"):
        traffic.worker(*sys.argv[1:])
        return 0
    print("\nROSETTA_STARTED", flush=True)
    try:
        trial()
        emit("pass")
        return 0
    except Failed as exc:
        reason = str(exc) if re.fullmatch("[a-z0-9-]{1,64}", str(exc)) else "internal"
    except Exception:
        reason = "internal"
    emit("fail", reason)
    return 1
