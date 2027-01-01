"""Measure bridge member isolation with and without local proxy ARP."""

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

CANDIDATE = """set interfaces bridge br70 address 192.0.2.1/24
set interfaces bridge br70 member interface eth0 isolated
set interfaces bridge br70 member interface eth1 isolated
"""
BASELINE = CANDIDATE.splitlines()
PROXY = "set interfaces bridge br70 ip proxy-arp-pvlan"
REMOVE_PROXY = "delete interfaces bridge br70 ip proxy-arp-pvlan"
FAILURES = {
    "preflight",
    "isolation",
    "configure",
    "commit",
    "show",
    "readback",
    "topology",
    "peer",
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
    namespaces = run(["ip", "netns", "list"], "isolation")
    if any(
        line.split()[:1] in (["rosetta-proxy-a"], ["rosetta-proxy-b"])
        for line in namespaces.splitlines()
    ):
        raise Failed("isolation")
    fixed.verify_topology(
        json.loads(run(["ip", "-j", "link", "show"], "isolation")),
        json.loads(run(["ip", "-4", "-j", "route", "show", "default"], "isolation"))
        + json.loads(run(["ip", "-6", "-j", "route", "show", "default"], "isolation")),
        namespaces,
    )


def configure(commands, expected_proxy):
    launch = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]
    init = ["unset HISTFILE", "set +o history", "source /opt/vyatta/etc/functions/script-template"]
    script = [
        *init,
        "configure || exit 20",
        *(line + " || exit 21" for line in commands),
        "commit || exit 22",
        "printf '\\nROSETTA_COMMITTED\\n'",
        "exit",
    ]
    output = run(launch, "configure", ("\n".join(script) + "\n").encode("ascii"), 120)
    if "ROSETTA_COMMITTED" not in output:
        # Keep the rejection category only; console text is never captured.
        raise Failed("commit" if "exit 22" in output or "commit" in output.lower() else "configure")
    return show(expected_proxy)


def show(expected_proxy):
    launch = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]
    output = run(
        launch,
        "show",
        b"unset HISTFILE\nset +o history\nsource /opt/vyatta/etc/functions/script-template\nrun show configuration commands\n",
        40,
    )
    lines = set()
    for line in output.splitlines():
        try:
            words = shlex.split(line)
        except ValueError:
            continue
        if words[:3] == ["set", "interfaces", "bridge"]:
            lines.add(" ".join(words))
    required = {
        "set interfaces bridge br70 address 192.0.2.1/24",
        "set interfaces bridge br70 member interface eth0 isolated",
        "set interfaces bridge br70 member interface eth1 isolated",
    }
    if not required.issubset(lines) or (PROXY in lines) != expected_proxy:
        raise Failed("readback")
    return lines


def endpoint(ns, dev, ip, mac, created):
    run(["ip", "netns", "add", ns], "topology")
    created.append(ns)
    run(["ip", "link", "set", dev, "netns", ns], "topology")
    run(["ip", "-n", ns, "link", "set", dev, "down"], "topology")
    run(["ip", "-n", ns, "link", "set", dev, "address", mac], "topology")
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
    run(["ip", "-n", ns, "-4", "address", "add", ip + "/24", "dev", dev], "topology")


def ping(source, target):
    try:
        result = subprocess.run(
            ["ip", "netns", "exec", source, "ping", "-n", "-c", "1", "-W", "1", target],
            capture_output=True,
            text=True,
            timeout=4,
        )
    except (OSError, subprocess.TimeoutExpired):
        raise Failed("peer") from None
    match = re.search(r"(?m)^1 packets transmitted, ([01]) (?:packets )?received,", result.stdout)
    if match is None:
        raise Failed("peer")
    return int(match.group(1))


def flush_neighbors():
    for ns, dev in (("rosetta-proxy-a", "eth2"), ("rosetta-proxy-b", "eth3")):
        run(["ip", "-n", ns, "neigh", "flush", "dev", dev], "peer")


def measure(stage):
    flush_neighbors()
    values = [
        ping("rosetta-proxy-a", "192.0.2.3"),
        ping("rosetta-proxy-b", "192.0.2.2"),
        ping("rosetta-proxy-a", "192.0.2.1"),
        ping("rosetta-proxy-b", "192.0.2.1"),
    ]
    print("\nROSETTA_PROXY " + stage + " " + " ".join(map(str, values)), flush=True)


def main():
    print("\nROSETTA_STARTED", flush=True)
    created = []
    success = False
    try:
        preflight()
        configure(BASELINE, False)
        endpoint("rosetta-proxy-a", "eth2", "192.0.2.2", "02:00:00:70:02:02", created)
        endpoint("rosetta-proxy-b", "eth3", "192.0.2.3", "02:00:00:70:03:03", created)
        members = json.loads(run(["ip", "-j", "link", "show", "master", "br70"], "topology"))
        if {row.get("ifname") for row in members} != {"eth0", "eth1"}:
            raise Failed("topology")
        measure("baseline")
        configure([PROXY], True)
        measure("proxy_arp_pvlan")
        configure([REMOVE_PROXY], False)
        measure("reverted")
        success = True
    except Failed as exc:
        reason = str(exc) if str(exc) in FAILURES else "internal"
        print("\nROSETTA_PROXY fail " + reason, flush=True)
    except Exception:
        print("\nROSETTA_PROXY fail internal", flush=True)
    finally:
        cleanup_failed = False
        for ns in reversed(created):
            try:
                subprocess.run(["ip", "netns", "del", ns], capture_output=True, timeout=5)
            except (OSError, subprocess.TimeoutExpired):
                cleanup_failed = True
        try:
            remaining = run(["ip", "netns", "list"], "cleanup")
            if any(line.split()[:1] == [ns] for line in remaining.splitlines() for ns in created):
                cleanup_failed = True
        except Failed:
            cleanup_failed = True
        if cleanup_failed:
            success = False
            print("\nROSETTA_PROXY fail cleanup", flush=True)
        else:
            print("\nROSETTA_PROXY cleanup", flush=True)
    if success:
        print("\nROSETTA_PROXY complete", flush=True)


if __name__ == "__main__":
    main()
