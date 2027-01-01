"""Exercise bridge member isolation using two guest-only Ethernet peers."""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

if __package__:
    from ..forwarding import probe as fixed
else:
    import fixed

CANDIDATE = """set interfaces bridge br70 member interface eth0
set interfaces bridge br70 member interface eth1
"""
BASELINE = CANDIDATE.splitlines()
ISOLATE_A = "set interfaces bridge br70 member interface eth0 isolated"
ISOLATE_B = "set interfaces bridge br70 member interface eth1 isolated"
REMOVE_A = "delete interfaces bridge br70 member interface eth0 isolated"
REMOVE_B = "delete interfaces bridge br70 member interface eth1 isolated"
FAILURES = {"preflight", "isolation", "configure", "commit", "show", "readback", "topology", "peer", "cleanup", "internal"}
Failed = fixed.Failed
run = fixed.run


def preflight():
    if (os.geteuid() != 0 or Path(sys.argv[0]).resolve() != Path("/run/rosetta.py")
            or not Path("/opt/vyatta/etc/functions/script-template").is_file()
            or not any(line.split()[1:3] == ["/run", "tmpfs"] for line in Path("/proc/mounts").read_text().splitlines())):
        raise Failed("preflight")
    namespaces = run(["ip", "netns", "list"], "isolation")
    if any(line.split()[:1] in (["rosetta-br-a"], ["rosetta-br-b"]) for line in namespaces.splitlines()):
        raise Failed("isolation")
    fixed.verify_topology(json.loads(run(["ip", "-j", "link", "show"], "isolation")),
        json.loads(run(["ip", "-4", "-j", "route", "show", "default"], "isolation")) +
        json.loads(run(["ip", "-6", "-j", "route", "show", "default"], "isolation")), namespaces)


def configure(commands, expected_isolated):
    launch = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]
    init = ["unset HISTFILE", "set +o history", "source /opt/vyatta/etc/functions/script-template"]
    script = [*init, "configure || exit 20", *(line + " || exit 21" for line in commands), "commit || exit 22", "printf '\\nROSETTA_COMMITTED\\n'", "exit"]
    output = run(launch, "configure", ("\n".join(script) + "\n").encode("ascii"), 120)
    if "ROSETTA_COMMITTED" not in output:
        raise Failed("commit")
    return show(expected_isolated)


def show(expected_isolated):
    launch = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]
    output = run(launch, "show", b"unset HISTFILE\nset +o history\nsource /opt/vyatta/etc/functions/script-template\nrun show configuration commands\n", 40)
    lines = set()
    for line in output.splitlines():
        try:
            words = shlex.split(line)
        except ValueError:
            continue
        if words[:3] == ["set", "interfaces", "bridge"]:
            lines.add(" ".join(words))
    member_rows = [line.split() for line in lines if line.startswith("set interfaces bridge br70 member interface ")]
    members = {row[6] for row in member_rows if len(row) in (7, 8) and row[0:6] == ["set", "interfaces", "bridge", "br70", "member", "interface"]}
    isolated = {row[6] for row in member_rows if len(row) == 8 and row[7] == "isolated"}
    if members != {"eth0", "eth1"} or isolated != set(expected_isolated):
        raise Failed("readback")
    return lines


def endpoint(ns, dev, ip, mac, created):
    run(["ip", "netns", "add", ns], "topology")
    created.append(ns)
    run(["ip", "link", "set", dev, "netns", ns], "topology")
    run(["ip", "-n", ns, "link", "set", dev, "down"], "topology")
    run(["ip", "-n", ns, "link", "set", dev, "address", mac], "topology")
    run(["ip", "netns", "exec", ns, "sysctl", "-q", "-w", "net.ipv6.conf.all.disable_ipv6=1"], "topology")
    run(["ip", "netns", "exec", ns, "sysctl", "-q", "-w", "net.ipv6.conf.default.disable_ipv6=1"], "topology")
    run(["ip", "-n", ns, "link", "set", "lo", "up"], "topology")
    run(["ip", "-n", ns, "link", "set", dev, "up"], "topology")
    run(["ip", "-n", ns, "-4", "address", "add", ip + "/24", "dev", dev], "topology")


def ping(source, target):
    try:
        result = subprocess.run(["ip", "netns", "exec", source, "ping", "-n", "-c", "1", "-W", "1", target], capture_output=True, text=True, timeout=4)
    except (OSError, subprocess.TimeoutExpired):
        raise Failed("peer") from None
    match = re.search(r"(?m)^1 packets transmitted, ([01]) (?:packets )?received,", result.stdout)
    if match is None:
        raise Failed("peer")
    return match.group(1) == "1"


def main():
    print("\nROSETTA_STARTED", flush=True)
    created = []
    success = False
    try:
        preflight()
        configure(BASELINE, set())
        endpoint("rosetta-br-a", "eth2", "192.0.2.2", "02:00:00:70:02:02", created)
        endpoint("rosetta-br-b", "eth3", "192.0.2.3", "02:00:00:70:03:03", created)
        members = json.loads(run(["ip", "-j", "link", "show", "master", "br70"], "topology"))
        if {row.get("ifname") for row in members} != {"eth0", "eth1"}:
            raise Failed("topology")
        base = [ping("rosetta-br-a", "192.0.2.3"), ping("rosetta-br-b", "192.0.2.2")]
        print("\nROSETTA_ISOLATION baseline " + " ".join(map(lambda x: str(int(x)), base)), flush=True)
        observed = configure([ISOLATE_A], {"eth0"})
        if ISOLATE_A not in observed or ISOLATE_B in observed: raise Failed("readback")
        one = [ping("rosetta-br-a", "192.0.2.3"), ping("rosetta-br-b", "192.0.2.2")]
        print("\nROSETTA_ISOLATION one_isolated " + " ".join(map(lambda x: str(int(x)), one)), flush=True)
        observed = configure([ISOLATE_B], {"eth0", "eth1"})
        if ISOLATE_A not in observed or ISOLATE_B not in observed: raise Failed("readback")
        both = [ping("rosetta-br-a", "192.0.2.3"), ping("rosetta-br-b", "192.0.2.2")]
        print("\nROSETTA_ISOLATION both_isolated " + " ".join(map(lambda x: str(int(x)), both)), flush=True)
        observed = configure([REMOVE_A, REMOVE_B], set())
        if ISOLATE_A in observed or ISOLATE_B in observed: raise Failed("readback")
        restored = [ping("rosetta-br-a", "192.0.2.3"), ping("rosetta-br-b", "192.0.2.2")]
        print("\nROSETTA_ISOLATION restored " + " ".join(map(lambda x: str(int(x)), restored)), flush=True)
        success = True
    except Failed as exc:
        reason = str(exc) if str(exc) in FAILURES else "internal"
        print("\nROSETTA_ISOLATION fail " + reason, flush=True)
    except Exception:
        print("\nROSETTA_ISOLATION fail internal", flush=True)
    finally:
        for ns in reversed(created):
            subprocess.run(["ip", "netns", "del", ns], capture_output=True)
        print("\nROSETTA_ISOLATION cleanup", flush=True)
    if success:
        print("\nROSETTA_ISOLATION complete", flush=True)


if __name__ == "__main__": main()
