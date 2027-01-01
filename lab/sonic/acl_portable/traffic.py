"""Run a fixed routed packet trial against WEB4 and WEB6 in SONiC VS."""

from __future__ import annotations

import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from lab.sonic.acl_portable import run as acl_run
from lab.sonic.acl_redirect.run import verify as verify_base
from lab.sonic.frr_lab import owned
from lab.sonic.rip.probe import IMAGE, PIN, docker, require

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
BOOT = BASE.parent / "acl_redirect/boot.sh"
LABEL = acl_run.LABEL
NAME = acl_run.NAME
GUEST_DIR = "/tmp/rosetta-acl"
SYSCTLS = {
    "net.ipv4.ip_forward": "1",
    "net.ipv6.conf.all.forwarding": "1",
}
GUEST_FILES = (
    ("forward.py", BASE / "forward.py"),
    ("guest.py", BASE / "guest.py"),
    ("acl6_peer.py", ROOT / "lab/c8000v/acl6_peer.py"),
    ("acl_portable_peer.py", ROOT / "lab/c8000v/acl_portable_peer.py"),
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def digests() -> dict[str, str]:
    return {
        str(path.relative_to(ROOT)): digest(path)
        for path in (
            BOOT,
            BASE / "run.py",
            Path(__file__),
            *(path for _, path in GUEST_FILES),
            acl_run.PLAN,
        )
    }


def verify(row: dict, boot: str) -> None:
    host = row["HostConfig"]
    require(host.get("Sysctls") == SYSCTLS)
    verify_base(row, boot, linked=True)


def _docker_input(
    args: list[str], data: bytes, *, timeout: int = 20
) -> subprocess.CompletedProcess:
    result = subprocess.run(
        ["docker", *args],
        input=data,
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    if result.returncode:
        raise RuntimeError("Guest file transfer failed")
    return result


def _write_private(path: Path, data: bytes) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(data)


def _install_guest_files(cid: str) -> None:
    _docker_input(
        ["exec", "-i", cid, "sh", "-ec", f"umask 077; mkdir -m 700 -p {GUEST_DIR}"],
        b"",
    )
    for name, source in GUEST_FILES:
        target = f"{GUEST_DIR}/{name}"
        _docker_input(
            ["exec", "-i", cid, "sh", "-ec", f"umask 077; cat > {target}"],
            source.read_bytes(),
        )


def trial(plan: dict, output: Path) -> dict:
    require(not docker("ps", "--all", "--filter", "name=^/" + NAME + "$", "--format", "{{.ID}}"))
    token = uuid.uuid4().hex
    boot = BOOT.read_text()
    cid = docker(
        "create",
        "--platform",
        "linux/amd64",
        "--name",
        NAME,
        "--pull",
        "never",
        "--label",
        LABEL + "=" + token,
        "--network",
        "none",
        "--cap-add",
        "NET_ADMIN",
        "--sysctl",
        "net.ipv4.ip_forward=1",
        "--sysctl",
        "net.ipv6.conf.all.forwarding=1",
        "--security-opt",
        "no-new-privileges",
        "--cpus",
        "1",
        "--memory",
        "3g",
        "--memory-swap",
        "3g",
        "--pids-limit",
        "400",
        "--device",
        "/dev/net/tun:/dev/net/tun:rw",
        "--entrypoint",
        "/bin/bash",
        IMAGE,
        "-ec",
        boot,
    )
    require(re.fullmatch(r"[0-9a-f]{64}", cid) is not None)
    try:
        row = owned(cid, token, LABEL)
        verify(row, boot)
        docker("start", cid)
        row = owned(cid, token, LABEL)
        require(row["State"]["Status"] == "running")
        _install_guest_files(cid)
        result = subprocess.run(
            ["docker", "exec", cid, "python3", "-I", f"{GUEST_DIR}/forward.py", json.dumps(plan)],
            timeout=325,
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            check=False,
        )
        _write_private(output / "guest.stderr.log", result.stderr.encode())
        require(result.returncode == 0)
        observation = json.loads(result.stdout)
        require(isinstance(observation, dict))
        require(owned(cid, token, LABEL)["State"]["Status"] == "running")
        return observation
    finally:
        owned(cid, token, LABEL)
        docker("rm", "--force", cid, timeout=40)
        require(not docker("ps", "--all", "--filter", "id=" + cid, "--format", "{{.ID}}"))


def run(directory: Path) -> Path:
    plan = acl_run.inputs()
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    started = datetime.now(timezone.utc)
    observation = trial(plan, directory)
    record = {
        "started": started.isoformat(),
        "finished": datetime.now(timezone.utc).isoformat(),
        "build": PIN["build_label"],
        "archive_sha256": PIN["artifact_sha256"],
        "image_config_id": IMAGE,
        "source_revision": PIN["source_revision"],
        "inputs_sha256": digests(),
        "network": "none",
        "removed": True,
        "forwarding_tested": True,
        "observation": observation,
    }
    path = directory / "trial.json"
    _write_private(path, (json.dumps(record, sort_keys=True, indent=2) + "\n").encode())
    return path


if __name__ == "__main__":

    def stop(*_):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    require(len(sys.argv) == 2)
    run(Path(sys.argv[1]))
