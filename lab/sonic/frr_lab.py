"""Resource and ownership checks for the pinned, isolated SONiC VS routing trials."""

import json
import re
import uuid
from contextlib import contextmanager

from lab.sonic.rip.probe import IMAGE, NAME, docker, require

CAPS = (
    "SETUID",
    "SETGID",
    "SYS_ADMIN",
    "KILL",
    "CHOWN",
    "NET_ADMIN",
    "NET_RAW",
    "NET_BIND_SERVICE",
)
TMPFS = {
    path: f"rw,nosuid,nodev,noexec,size={size}m"
    for path, size in (("/tmp", 12), ("/run", 16), ("/var/tmp", 8))
}


def container_name(label):
    if label == "opennv.rosetta.sonic.rip.horizon":
        return NAME + "-rip-horizon"
    if label == "opennv.rosetta.sonic.acl-portable":
        return NAME + "-sonic-acl"
    if label == "opennv.rosetta.sonic.ospf.paths":
        return NAME + "-sonic-ospf-paths"
    if label == "opennv.rosetta.sonic.extranet":
        return NAME + "-extranet"
    if label == "opennv.rosetta.sonic.isis.lfa":
        return NAME + "-isis-lfa"
    for variant in ("passive", "both-active"):
        if label == "opennv.rosetta.sonic.eigrp.recovery." + variant:
            return NAME + "-eigrp-" + variant
    for variant in ("limit", "reverse", "late", "variance", "delay", "before", "after"):
        if label == "opennv.rosetta.sonic.eigrp.withdraw." + variant:
            return NAME + "-eigrp-" + variant
    # The two link trials have independent endpoint namespaces and ownership.
    for protocol in ("ospf6", "isis"):
        if label == "opennv.rosetta.sonic.link." + protocol:
            return NAME + "-" + protocol
    return NAME


def owned(cid, owner, label):
    (row,) = json.loads(docker("inspect", cid))
    require(row["Id"] == cid and row["Name"] == "/" + container_name(label))
    require(row["Config"]["Labels"].get(label) == owner)
    return row


# Forwarding is scoped to Docker's isolated network namespace.
PBR_SYSCTLS = {
    "net.ipv4.ip_forward": "1",
    "net.ipv4.conf.all.rp_filter": "0",
    "net.ipv4.conf.default.rp_filter": "0",
}


def settings(pbr=False, bgp_replay=False, transit=False):
    require(sum((pbr, bgp_replay, transit)) <= 1)
    if transit:
        return {"net.ipv4.ip_forward": "1", "net.ipv6.conf.all.forwarding": "1"}, TMPFS
    if bgp_replay:
        # The packaged manager binds its Unix socket here. Do not make the
        # image filesystem writable or expose an external network.
        return (
            {"net.ipv4.ip_forward": "1", "net.ipv6.conf.all.forwarding": "1"},
            {**TMPFS, "/etc/frr": "rw,nosuid,nodev,noexec,size=2m"},
        )
    return (PBR_SYSCTLS if pbr else {}), TMPFS


def verify(row, args, *, pbr=False, bgp_replay=False, transit=False):
    host, config = row["HostConfig"], row["Config"]
    require(row["State"]["Status"] == "created" and row["Image"] == IMAGE)
    require(
        config["User"] == "0:0"
        and config["Entrypoint"] == ["/usr/bin/python3"]
        and config["Cmd"] == args
    )
    require(
        host["NetworkMode"] == "none"
        and not host["PidMode"]
        and host["IpcMode"] in ("private", "none")
    )
    require(
        not host["Binds"] and not row["Mounts"] and not host["Devices"] and not host["PortBindings"]
    )
    sysctls, tmpfs = settings(pbr, bgp_replay, transit)
    require((host.get("Sysctls") or {}) == sysctls)
    require(host["ReadonlyRootfs"] and not host["Privileged"] and host["Tmpfs"] == tmpfs)
    require(host["SecurityOpt"] == ["no-new-privileges"] and host["CapDrop"] == ["ALL"])
    require({cap.removeprefix("CAP_") for cap in host["CapAdd"]} == set(CAPS))
    require(set(host["GroupAdd"]) == {"frrvty", "frr"})
    require(host["PidsLimit"] == 42 and host["NanoCpus"] == 500000000)
    require(host["Memory"] == host["MemorySwap"] == 512 * 1024**2)


@contextmanager
def created(args, label, *, pbr=False, bgp_replay=False, transit=False):
    """Reserve one verified guest and remove only the container this run created."""
    name = container_name(label)
    require(not docker("ps", "--all", "--filter", "name=^/" + name + "$", "--format", "{{.ID}}"))
    owner = uuid.uuid4().hex
    options = []
    sysctls, tmpfs = settings(pbr, bgp_replay, transit)
    for setting, value in sysctls.items():
        options += ["--sysctl", setting + "=" + value]
    for cap in CAPS:
        options += ["--cap-add", cap]
    for path, flags in tmpfs.items():
        options += ["--tmpfs", path + ":" + flags]
    cid = docker(
        "create",
        "--name",
        name,
        "--label",
        label + "=" + owner,
        "--pull",
        "never",
        "--platform",
        "linux/amd64",
        "--network",
        "none",
        "--cpus",
        "0.5",
        "--memory",
        "512m",
        "--memory-swap",
        "512m",
        "--cap-drop",
        "ALL",
        "--security-opt",
        "no-new-privileges",
        "--read-only",
        "--pids-limit",
        "42",
        "--user",
        "0:0",
        "--group-add",
        "frrvty",
        "--group-add",
        "frr",
        *options,
        "--entrypoint",
        "/usr/bin/python3",
        IMAGE,
        *args,
    )
    require(re.fullmatch("[a-f0-9]{64}", cid))
    try:
        verify(owned(cid, owner, label), args, pbr=pbr, bgp_replay=bgp_replay, transit=transit)
        yield cid, owner
    finally:
        owned(cid, owner, label)
        docker("rm", "--force", cid)


def execute(args, label, *, timeout=85, pbr=False, bgp_replay=False, transit=False):
    with created(args, label, pbr=pbr, bgp_replay=bgp_replay, transit=transit) as (cid, owner):
        raw = docker("start", "--attach", cid, timeout=timeout)
        state = owned(cid, owner, label)["State"]
        require(state["Status"] == "exited" and state["ExitCode"] == 0 and not state["OOMKilled"])
        return json.loads(raw)
