"""Compare SONiC LLDP template output and the packaged daemon's CDP behavior."""

import hashlib
import json
import sys
import uuid
from pathlib import Path

from lab.discovery.check import issues
from lab.sonic.rip.probe import IMAGE, PIN, docker, require

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
NAME = "opennv-rosetta-sonic-discovery"
LABEL = "opennv.rosetta.sonic.discovery"
DIGESTS = {
    "lab/sonic/cdp/guest.py": "5d62f6168782ab8528ea9aace9ab357beeff7e93206ab6782012b15d72f32c41",
    "lab/discovery/cdp.py": "435edc26e99db6c0cbc67b2b40121e5b79a31b8d11e469421dd73f83560112ee",
    "lab/discovery/exchange.py": "93b78c42f3a7886b49cda87eef480de182799bbacfd3de409cade7a719815c87",
}
PLAN = BASE.parent / "campaign-lldp-identity-12.json"
CAPS = (
    "NET_ADMIN",
    "NET_RAW",
    "SYS_CHROOT",
    "SETUID",
    "SETGID",
    "CHOWN",
    "KILL",
    "FOWNER",
    "SETPCAP",
)
TMPFS = {path: "rw,noexec,nosuid,nodev,size=8m" for path in ("/run", "/tmp")}


def arguments():
    plan = json.loads(PLAN.read_bytes())
    require(plan["image_config_id"] == IMAGE == PIN["image_config_id"])
    require(plan["artifact_sha256"] == PIN["artifact_sha256"])
    raw = json.loads((ROOT / "fixtures/research/sonic.json").read_bytes())
    cases = {r["id"]: json.loads(r["native"]) for r in raw if r["id"] in plan["source_fixture_ids"]}
    payload = json.dumps(cases, sort_keys=True)
    require(len(cases) == len(plan["source_fixture_ids"]) == 12)
    require(
        hashlib.sha256(payload.encode()).hexdigest()
        == "d2d7ce44bceee7554305d1a3cafdebbe3b98cd6890e823dd0e6af6afc2eb2716"
    )
    args = ["-I", "-c"]
    for path, expected in DIGESTS.items():
        data = (ROOT / path).read_bytes()
        require(hashlib.sha256(data).hexdigest() == expected)
        args.append(data.decode("ascii"))
    return [*args, payload]


def owned(cid, owner):
    (row,) = json.loads(docker("inspect", cid))
    require(
        row["Id"] == cid and row["Name"] == "/" + NAME and row["Config"]["Labels"][LABEL] == owner
    )
    return row


def verify(row, args):
    host = row["HostConfig"]
    require(row["Image"] == IMAGE and row["State"]["Status"] == "created")
    require(row["Config"]["Entrypoint"] == ["/usr/bin/python3"] and row["Config"]["Cmd"] == args)
    require(host["NetworkMode"] == "none" and not host["Privileged"] and host["ReadonlyRootfs"])
    require(
        not row["Mounts"] and not host["Binds"] and not host["Devices"] and not host["PortBindings"]
    )
    require(not host["PidMode"] and host["IpcMode"] in ("private", "none"))
    require(host["SecurityOpt"] == ["no-new-privileges"] and host["Tmpfs"] == TMPFS)
    require(
        host["CapDrop"] == ["ALL"] and {v.removeprefix("CAP_") for v in host["CapAdd"]} == set(CAPS)
    )
    require(set(host["GroupAdd"]) == {"adm", "_lldpd"} and host["PidsLimit"] == 25)
    require(host["NanoCpus"] == 500000000 and host["Memory"] == host["MemorySwap"] == 224 * 1024**2)


def run(*, manager=False):
    owner = uuid.uuid4().hex
    args = arguments()
    if manager:
        from lab.sonic.lldp_manager.run import manager_arguments

        args = manager_arguments(args)
    options = [x for cap in CAPS for x in ("--cap-add", cap)]
    for path, value in TMPFS.items():
        options.extend(("--tmpfs", path + ":" + value))
    cid = docker(
        "create",
        "--pull",
        "never",
        "--name",
        NAME,
        "--label",
        LABEL + "=" + owner,
        "--network",
        "none",
        "--read-only",
        "--platform",
        "linux/amd64",
        "--cpus",
        "0.5",
        "--memory",
        "224m",
        "--memory-swap",
        "224m",
        "--pids-limit",
        "25",
        "--security-opt",
        "no-new-privileges",
        "--cap-drop",
        "ALL",
        *options,
        "--group-add",
        "adm",
        "--group-add",
        "_lldpd",
        "--entrypoint",
        "/usr/bin/python3",
        IMAGE,
        *args,
    )
    try:
        verify(owned(cid, owner), args)
        data = docker("start", "--attach", cid, timeout=174)
        state = owned(cid, owner)["State"]
        require(state["Status"] == "exited" and state["ExitCode"] == 0 and not state["OOMKilled"])
        return json.loads(data)
    finally:
        owned(cid, owner)
        docker("rm", "--force", cid)


if __name__ == "__main__":
    result = run()
    print(json.dumps(result, indent=2))
    if result.get("phase") != "complete":
        raise SystemExit(2)
    findings = issues(result)
    if findings:
        print(", ".join(findings), file=sys.stderr)
        raise SystemExit(1)
