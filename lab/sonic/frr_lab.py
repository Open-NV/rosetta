"""Resource and ownership checks for the pinned, isolated SONiC VS routing trials."""

import json
import re
import uuid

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


def owned(cid, owner, label):
    (row,) = json.loads(docker("inspect", cid))
    require(row["Id"] == cid and row["Name"] == "/" + NAME)
    require(row["Config"]["Labels"].get(label) == owner)
    return row


# Scoped to Docker's isolated network namespace. Only the PBR trial
# needs a forwarding hop between the synthetic source and two next hops.
PBR_SYSCTLS = {
    "net.ipv4.ip_forward": "1",
    "net.ipv4.conf.all.rp_filter": "0",
    "net.ipv4.conf.default.rp_filter": "0",
}


def verify(row, args, *, pbr=False):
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
    require((host.get("Sysctls") or {}) == (PBR_SYSCTLS if pbr else {}))
    require(host["ReadonlyRootfs"] and not host["Privileged"] and host["Tmpfs"] == TMPFS)
    require(host["SecurityOpt"] == ["no-new-privileges"] and host["CapDrop"] == ["ALL"])
    require({cap.removeprefix("CAP_") for cap in host["CapAdd"]} == set(CAPS))
    require(set(host["GroupAdd"]) == {"frrvty", "frr"})
    require(host["PidsLimit"] == 42 and host["NanoCpus"] == 500000000)
    require(host["Memory"] == host["MemorySwap"] == 512 * 1024**2)


def execute(args, label, *, timeout=85, pbr=False):
    require(not docker("ps", "--all", "--filter", "name=^/" + NAME + "$", "--format", "{{.ID}}"))
    owner = uuid.uuid4().hex
    options = []
    if pbr:
        for setting, value in PBR_SYSCTLS.items():
            options += ["--sysctl", setting + "=" + value]
    for cap in CAPS:
        options += ["--cap-add", cap]
    for path, flags in TMPFS.items():
        options += ["--tmpfs", path + ":" + flags]
    cid = docker(
        "create",
        "--name",
        NAME,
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
        verify(owned(cid, owner, label), args, pbr=pbr)
        raw = docker("start", "--attach", cid, timeout=timeout)
        state = owned(cid, owner, label)["State"]
        require(state["Status"] == "exited" and state["ExitCode"] == 0 and not state["OOMKilled"])
        return json.loads(raw)
    finally:
        owned(cid, owner, label)
        docker("rm", "--force", cid)
