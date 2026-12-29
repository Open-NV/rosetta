"""Bounded VyOS bridge FDB aging probe for one isolated disposable guest."""

from __future__ import annotations

import json
import os
import shlex
import sys
import time
from pathlib import Path

if __package__:
    from ..forwarding import probe as fixed
else:
    import fixed

LAN10 = "rosetta-age-10"
LAN0 = "rosetta-age-0"
CANDIDATE = """set interfaces bridge br50 address 192.0.2.1/24
set interfaces bridge br50 aging 10
set interfaces bridge br50 member interface eth0
set interfaces bridge br51 aging 300
set interfaces bridge br52 address 198.51.100.1/24
set interfaces bridge br52 aging 0
set interfaces bridge br52 member interface eth1
"""
FAILURES = {
    "preflight",
    "isolation",
    "configure",
    "commit",
    "show",
    "readback",
    "topology",
    "sysfs",
    "peer",
    "ping",
    "fdb",
    "timing",
    "cleanup",
    "internal",
}
Failed = fixed.Failed
run = fixed.run


def preflight():
    if (
        os.geteuid() != 0
        or Path(sys.argv[0]).resolve() != Path("/run/rosetta.py")
        or not Path("/opt/vyatta/etc/functions/script-template").is_file()
        or not any(
            line.split()[1:3] == ["/run", "tmpfs"]
            for line in Path("/proc/mounts").read_text().splitlines()
        )
    ):
        raise Failed("preflight")
    fixed.verify_topology(
        json.loads(run(["ip", "-j", "link", "show"], "isolation")),
        json.loads(run(["ip", "-4", "-j", "route", "show", "default"], "isolation"))
        + json.loads(run(["ip", "-6", "-j", "route", "show", "default"], "isolation")),
        run(["ip", "netns", "list"], "isolation"),
    )


def encode_readback(lines):
    expected = {tuple(line.split()): i for i, line in enumerate(CANDIDATE.splitlines())}
    seen = {}
    for line in lines:
        if not line.startswith("set interfaces bridge "):
            continue
        try:
            words = tuple(shlex.split(line))
        except ValueError:
            raise Failed("readback") from None
        if words not in expected:
            if len(words) > 3 and words[3] in {"br50", "br51", "br52"}:
                raise Failed("readback")
            continue
        index = expected[words]
        if index in seen or len(words) != len(line.split()):
            raise Failed("readback")
        mask = 0
        for pos, (raw, word) in enumerate(zip(line.split(), words, strict=True)):
            if raw == "'" + word + "'":
                mask |= 1 << pos
            elif raw != word:
                raise Failed("readback")
        seen[index] = mask
    if len(seen) != len(expected):
        raise Failed("readback")
    return ",".join(str(seen[n]) for n in range(len(expected)))


def configure():
    launch = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]
    init = ["unset HISTFILE", "set +o history", "source /opt/vyatta/etc/functions/script-template"]
    script = [
        *init,
        "configure || exit 20",
        *(line + " || exit 21" for line in CANDIDATE.splitlines()),
        "printf '\\nROSETTA_SET_OK\\n'",
        "commit || exit 22",
        "printf '\\nROSETTA_COMMITTED\\n'",
        "exit",
    ]
    response = run(launch, "configure", ("\n".join(script) + "\n").encode("ascii"), 120)
    if "ROSETTA_SET_OK" not in response:
        raise Failed("configure")
    if "ROSETTA_COMMITTED" not in response:
        raise Failed("commit")
    output = run(
        launch,
        "show",
        ("\n".join(init + ["run show configuration commands"]) + "\n").encode("ascii"),
        40,
    )
    return encode_readback(output.splitlines())


def bridge_hz():
    # VyOS writes seconds * 100 to bridge ageing_time; sysfs exports clock_t.
    hz = os.sysconf("SC_CLK_TCK")
    if type(hz) is not int or hz != 100:
        raise Failed("sysfs")
    return hz


def sysfs_values(hz):
    observed = []
    for bridge, seconds in (("br50", 10), ("br51", 300), ("br52", 0)):
        try:
            raw = Path("/sys/class/net", bridge, "bridge", "ageing_time").read_text("ascii").strip()
            value = int(raw)
        except (OSError, ValueError, UnicodeError):
            raise Failed("sysfs") from None
        if value != seconds * hz:
            raise Failed("sysfs")
        observed.append((int(bridge[2:]), seconds, value, hz))
    return observed


def endpoint(ns, dev, addr, created):
    run(["ip", "netns", "add", ns], "topology")
    created.append(ns)
    run(["ip", "link", "set", dev, "netns", ns], "topology")
    run(["ip", "-n", ns, "link", "set", dev, "down"], "topology")
    peer_mac = "02:00:00:00:50:02" if ns == LAN10 else "02:00:00:00:52:02"
    run(["ip", "-n", ns, "link", "set", dev, "address", peer_mac], "topology")
    # Disable IPv6 before link-up to avoid DAD or link-local frames.
    run(
        ["ip", "netns", "exec", ns, "sysctl", "-q", "-w", "net.ipv6.conf.all.disable_ipv6=1"],
        "topology",
    )
    run(
        ["ip", "netns", "exec", ns, "sysctl", "-q", "-w", "net.ipv6.conf.default.disable_ipv6=1"],
        "topology",
    )
    run(["ip", "-n", ns, "link", "set", "lo", "up"], "topology")
    run(["ip", "-n", ns, "link", "set", dev, "up"], "topology")
    run(["ip", "-n", ns, "-4", "addr", "add", addr + "/24", "dev", dev], "topology")
    info = json.loads(run(["ip", "-n", ns, "-j", "link", "show", dev], "peer"))
    if len(info) != 1 or not isinstance(info[0].get("address"), str):
        raise Failed("peer")
    return info[0]["address"].lower()


def fdb(bridge, dev, mac):
    rows = json.loads(run(["bridge", "-j", "fdb", "show", "br", bridge], "fdb"))
    if not isinstance(rows, list) or not all(
        isinstance(row, dict) and "mac" in row for row in rows
    ):
        raise Failed("fdb")
    hits = []
    for row in rows:
        if str(row.get("mac", "")).lower() == mac:
            # iproute2's bridge/fdb.c emits ifname in JSON. Never guess
            # which port owns a matching MAC if the keys disagree.
            ports = {row[key] for key in ("ifname", "dev") if key in row}
            if ports != {dev} or row.get("master", bridge) != bridge:
                raise Failed("fdb")
            flags = row.get("flags", [])
            state = row.get("state")
            if isinstance(flags, str):
                flags = flags.split()
            if not isinstance(flags, list) or any(
                x in flags for x in ("static", "permanent", "extern_learn", "sticky", "locked")
            ):
                raise Failed("fdb")
            # NUD_REACHABLE is the empty string in bridge JSON.
            if state not in ("", "reachable", "stale"):
                raise Failed("fdb")
            hits.append(row)
    if len(hits) > 1:
        raise Failed("fdb")
    return bool(hits)


def ping(ns, target):
    run(["ip", "netns", "exec", ns, "ping", "-n", "-c", "1", "-W", "2", target], "ping", timeout=5)


def main():
    print("\nROSETTA_STARTED", flush=True)
    created = []
    failure = None
    zero_present = False
    try:
        preflight()
        print("\nROSETTA_PREFLIGHT", flush=True)
        mask = configure()
        print("\nROSETTA_SET_OK\nROSETTA_COMMITTED", flush=True)
        print("\nROSETTA_READBACK " + mask, flush=True)
        hz = bridge_hz()
        values = sysfs_values(hz)
        print("\nROSETTA_TOPOLOGY", flush=True)
        print("\nROSETTA_CLOCK " + str(hz), flush=True)
        for row in values:
            print("\nROSETTA_SYSFS %d %d %d %d" % row, flush=True)
        peer10 = endpoint(LAN10, "eth2", "192.0.2.2", created)
        peer0 = endpoint(LAN0, "eth3", "198.51.100.2", created)
        # Confirm neither selected peer has a preexisting FDB entry.
        if fdb("br50", "eth0", peer10) or fdb("br52", "eth1", peer0):
            raise Failed("fdb")
        ping(LAN10, "192.0.2.1")
        print("\nROSETTA_PING 50 1", flush=True)
        if not fdb("br50", "eth0", peer10):
            raise Failed("fdb")
        print("\nROSETTA_FDB 50 present", flush=True)
        started = time.monotonic()
        deadline = started + 25.0
        while time.monotonic() < deadline and fdb("br50", "eth0", peer10):
            time.sleep(0.2)
        elapsed = int((time.monotonic() - started) * 1000)
        if elapsed < 8000 or elapsed > 25000 or fdb("br50", "eth0", peer10):
            raise Failed("timing")
        print("\nROSETTA_AGED 50 absent %d" % elapsed, flush=True)
        ping(LAN0, "198.51.100.1")
        print("\nROSETTA_PING 52 1", flush=True)
        zero_present = fdb("br52", "eth1", peer0)
        print("\nROSETTA_FDB 52 " + ("present" if zero_present else "absent"), flush=True)
    except Failed as exc:
        failure = str(exc) if str(exc) in FAILURES else "internal"
    except Exception:
        failure = "internal"
    finally:
        for ns in reversed(created):
            try:
                run(["ip", "netns", "del", ns], "cleanup")
            except Failed:
                failure = "cleanup"
    if not failure:
        print("\nROSETTA_CLEANUP", flush=True)
    print("\nROSETTA_" + ("FAIL " + failure if failure else "COMPLETE"), flush=True)
    return int(bool(failure) or zero_present)


if __name__ == "__main__":
    sys.exit(main())
