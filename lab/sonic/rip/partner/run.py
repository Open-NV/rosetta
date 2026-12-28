"""Run only the two pinned, in-container FRR Ethernet partner trials, serially."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import uuid
from pathlib import Path

from lab.sonic.rip.partner import guest
from lab.sonic.rip.probe import IMAGE, NAME, PIN, docker, require
from opennv_rosetta.frr_rip import parse_frr_rip

BASE = Path(__file__).resolve().parent
OWNER = "opennv.rosetta.sonic.rip.partner"
HASHES = {
    "guest.py": "2df05d7807143d839d39677e2c216e1680d3fb0d93b2f8fa62df601d6ff53e93",
    "peer.py": "6e81f2ca7e012f7a502619a9ad7973d4a2035349d7909b7fc44413adc8232267",
    "partner-a.cfg": "d116fd83c7b50d14d4b89c2d0749ad19c59b47ab242f3f298c66253c990c0bc1",
    "partner-b.cfg": "b531b71531d32ad404ad9adc26a66d6dc036d7f7ae07d5fc4a8984c649b9929b",
}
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
MASKS = ("before", "installed", "exported", "during_withdrawal", "remaining")


def sha(value):
    return hashlib.sha256(value.encode("ascii")).hexdigest()


def inputs(variant):
    require(variant in ("a", "b"))
    require(IMAGE == "sha256:dd6f7b5f5c96daf6bf7c4ad39420b291f21a09178dff1e4865166fe00a180934")
    require(
        PIN["artifact_sha256"] == "70edc08645b119c226d217b0be2265e79af7dd9c52c23e5317e5d214f29b7f15"
    )
    require(PIN["build_label"] == "master.1318746-cbd805516")
    paths = ("guest.py", "partner-" + variant + ".cfg", "peer.py")
    args = ["-I", "-c"]
    for name in paths:
        value = (BASE / name).read_bytes().decode("ascii")
        require(sha(value) == HASHES[name])
        args.append(value)
    return args


def owned(cid, owner):
    (row,) = json.loads(docker("inspect", cid))
    require(row["Id"] == cid and row["Name"] == "/" + NAME)
    require(row["Config"]["Labels"].get(OWNER) == owner)
    return row


def verify(row, args):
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
    require(host["ReadonlyRootfs"] and not host["Privileged"] and host["Tmpfs"] == TMPFS)
    require(host["SecurityOpt"] == ["no-new-privileges"] and host["CapDrop"] == ["ALL"])
    require({cap.removeprefix("CAP_") for cap in host["CapAdd"]} == set(CAPS))
    require(set(host["GroupAdd"]) == {"frrvty", "frr"})
    require(host["PidsLimit"] == 42 and host["NanoCpus"] == 500000000)
    require(host["Memory"] == host["MemorySwap"] == 512 * 1024**2)


def execute(args):
    require(not docker("ps", "--all", "--filter", "name=^/" + NAME + "$", "--format", "{{.ID}}"))
    owner = uuid.uuid4().hex
    options = []
    for cap in CAPS:
        options += ["--cap-add", cap]
    for path, flags in TMPFS.items():
        options += ["--tmpfs", path + ":" + flags]
    cid = docker(
        "create",
        "--name",
        NAME,
        "--label",
        OWNER + "=" + owner,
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
        verify(owned(cid, owner), args)
        raw = docker("start", "--attach", cid, timeout=85)
        state = owned(cid, owner)["State"]
        require(state["Status"] == "exited" and state["ExitCode"] == 0 and not state["OOMKilled"])
        return json.loads(raw)
    finally:
        owned(cid, owner)
        docker("rm", "--force", cid)


def check(variant, result):
    """Build a fresh, allowlisted record. Reject partial or contradictory observations."""
    _, _, program, candidate, peer = inputs(variant)
    require(set(result) == {"phase", "scoped_config", *MASKS} and result["phase"] == "complete")
    captured = result["scoped_config"]
    require(type(captured) is str and guest.project(captured, candidate) == captured)
    require(parse_frr_rip(captured) == parse_frr_rip(candidate))
    require(all(type(result[k]) is int and 0 <= result[k] <= 15 for k in MASKS))
    expected = 5 if variant == "a" else 10
    require(result["before"] == result["remaining"] == 0)
    require(result["installed"] == result["exported"] == expected)
    require(not result["during_withdrawal"] & ~expected)
    observations = {}
    for field in MASKS:
        nets = guest.LAN if field in ("exported", "during_withdrawal") else guest.NETS
        observations[field] = [net for i, net in enumerate(nets) if result[field] & (1 << i)]
    return {
        "variant": variant,
        "build": PIN["build_label"],
        "image_config_id": IMAGE,
        "archive_sha256": PIN["artifact_sha256"],
        "frr": "10.7.1",
        "daemons": list(guest.DAEMONS),
        "packaged_rip_enabled": False,
        "normal_startup": False,
        "config_db_applied": False,
        "forwarding_tested": False,
        "network": "none",
        "read_only_root": True,
        "cpu_limit": 0.5,
        "memory_mib": 512,
        "guest_sha256": sha(program),
        "peer_sha256": sha(peer),
        "candidate_sha256": sha(candidate),
        "scoped_config_sha256": sha(captured),
        "readback_before_and_after": True,
        "both_families_filter_status_checked": True,
        "offered_to_switch": list(guest.NETS),
        "connected_on_passive_port": list(guest.LAN),
        **observations,
        "matched": True,
    }


def run(target):
    target.mkdir(mode=0o700, parents=True, exist_ok=False)
    for variant in ("a", "b"):
        result = execute(inputs(variant))
        name = "partner-" + variant
        if isinstance(result, dict) and result.get("phase") in guest.STEPS:
            (target / (name + ".failed.json")).write_text(
                json.dumps({"phase": result["phase"]}) + "\n"
            )
            raise ValueError("incomplete trial")
        report = check(variant, result)
        report["captured_utc"] = dt.datetime.now(dt.timezone.utc).isoformat()
        (target / (name + ".cfg")).write_bytes(result["scoped_config"].encode("ascii"))
        (target / (name + ".json")).write_text(json.dumps(report, indent=2) + "\n")
        print(name + " matched and removed", flush=True)


def interrupted(*_):
    raise SystemExit("Interrupted SONiC partner trial")


if __name__ == "__main__":
    os.umask(0o077)
    signal.signal(signal.SIGTERM, interrupted)
    directory = Path(
        os.environ.get("ROSETTA_CACHE_DIR", Path.home() / "Library/Caches/opennv-rosetta")
    )
    target = directory / ("sonic-partner-" + uuid.uuid4().hex)
    print(target, flush=True)
    try:
        run(target)
    except (
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        RuntimeError,
        OSError,
        subprocess.SubprocessError,
    ):
        sys.exit(
            "Partner trial failed. Check pinned files, private results and the isolated lab slot."
        )
