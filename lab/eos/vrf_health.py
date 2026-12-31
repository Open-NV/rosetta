"""Collect only network namespace permissions and routing agent health inside private test guests."""

import re
import subprocess

from lab.eos.campaign.run import CampaignError, verify_owned_container


def agent_observation(read, log):
    """Record a few process health counters. Never save an agent log or dump."""
    names = [
        name
        for name in read("ls", "/var/log/agents").splitlines()
        if re.fullmatch(r"Ira-[0-9]+", name)
    ]
    return {
        "ira_terminations": log.count("PROCESS_TERMINATED: 'Ira'"),
        "ira_delayed_restart": "PROCESS_DELAYRESTART: 'Ira'" in log,
        "ira_namespace_setup_assertion": sum(
            "setupProcSysNet(Arnet::NamespaceName): Assertion"
            in read("head", "-300", "/var/log/agents/" + name)
            for name in names[:8]
        ),
    }


# The IP family directories are different kernel objects in each VRF. Inspect
# effective access in each namespace instead of inferring it from mountinfo.
PROBE = """
import os
for path in ("/proc/sys/net/ipv4/ip_forward", "/proc/sys/net/ipv6/conf/all/forwarding",
             "/proc/sys/kernel/hostname", "/proc/sys/vm/swappiness"):
    print(int(bool(os.statvfs(path).f_flag & os.ST_RDONLY)), int(os.access(path,os.W_OK)))
"""


def permissions(raw):
    rows = raw.splitlines()
    if len(rows) != 4 or any(r not in ("0 0", "0 1", "1 0") for r in rows):
        raise CampaignError("incomplete network namespace inspection")
    return {
        area: {"read_only": row[0] == "1", "writable": row[-1] == "1"}
        for area, row in zip(("ipv4", "ipv6", "kernel", "vm"), rows)
    }


def stack_snapshot(cid, vrf):
    if vrf not in {"PARTNER", "VrfRED"}:
        raise CampaignError("unexpected test namespace")
    verify_owned_container(cid)

    def read(*args):
        reply = subprocess.run(
            ["docker", "exec", cid, *args], capture_output=True, text=True, timeout=12
        )
        if reply.returncode:
            raise CampaignError("guest health query failed")
        return reply.stdout

    query = ("python3", "-c", PROBE)
    return {
        "default": permissions(read(*query)),
        "named": permissions(read("nsenter", "--net=/var/run/netns/ns-" + vrf, "--", *query)),
        "agent": agent_observation(read, read("Cli", "-p", "15", "-c", "show logging")),
    }


def check_stack(snapshot):
    for scope in ("default", "named"):
        for name in ("ipv4", "ipv6", "kernel", "vm"):
            protected = name in {"kernel", "vm"}
            if snapshot[scope][name] != {"read_only": protected, "writable": not protected}:
                raise CampaignError("unexpected scope for network settings")
    if any(snapshot["agent"].values()):
        raise CampaignError("routing agent instability during VRF trial")
