"""Collect selected VyOS nested blocks and set commands in an isolated live guest."""

from __future__ import annotations

import getpass
import hashlib
import os
import re
import shutil
import signal
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE = Path.home() / "Library/Caches/opennv-rosetta"
ISO_NAME = "vyos-2026.12.24-0014-rolling-generic-amd64.iso"
ISO_SHA = "ed8184f90b56282b5ed61c6300b7b4d801cd94c7245bcdf6e310211ce22819f7"
IMAGE = "opennv-rosetta-vyos-lab:local"
CONTAINER = "opennv-rosetta-lab"


def docker(*args, timeout=30):
    return subprocess.run(
        ["docker", *args], check=True, capture_output=True, timeout=timeout, text=True
    ).stdout.strip()


def collect():
    iso = CACHE / ISO_NAME
    sig = CACHE / (ISO_NAME + ".minisig")
    with iso.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != ISO_SHA or not sig.is_file():
            raise SystemExit("Use the signed rolling ISO in the VyOS lab guide.")
    if docker("ps", "-a", "--filter", "name=opennv-rosetta", "--format", "{{.ID}}"):
        raise SystemExit("Another Rosetta lab is present.")
    docker("image", "inspect", IMAGE, "--format", "{{.Id}}")
    password = getpass.getpass("VyOS live ISO console password (hidden input): ")
    scratch = Path(tempfile.mkdtemp(prefix="vyos-brace-", dir=CACHE))
    print(f"Private lab directory {scratch}", flush=True)
    password_path = scratch / "vyos-password"
    owned = None
    try:
        fd = os.open(password_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(password + "\n")
        del password
        shutil.copyfile(HERE / "run.exp", scratch / "brace.exp")
        cid = docker(
            "create",
            "--pull=never",
            "--name",
            CONTAINER,
            "--network",
            "none",
            "--cpus",
            "1",
            "--memory",
            "3g",
            "--memory-swap",
            "3g",
            "--pids-limit",
            "512",
            "--read-only",
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,size=128m",
            "--mount",
            f"type=bind,src={iso},dst=/inputs/{ISO_NAME},readonly",
            "--mount",
            f"type=bind,src={sig},dst=/inputs/{ISO_NAME}.minisig,readonly",
            "--mount",
            f"type=bind,src={scratch},dst=/scratch",
            "--entrypoint",
            "/usr/bin/expect",
            IMAGE,
            "/scratch/brace.exp",
            f"/inputs/{ISO_NAME}",
            "/scratch",
        )
        if not re.fullmatch("[0-9a-f]{64}", cid):
            raise SystemExit("No verified guest ID")
        owned = cid
        docker("start", cid)
        status = docker("wait", cid, timeout=1200)
        if status != "0":
            raise SystemExit(f"Guest exited with code {status}. Check the private stages file.")
    finally:
        password_path.unlink(missing_ok=True)
        if owned:
            docker("rm", "--force", owned, timeout=50)
    return scratch


# Only literal paths in this list may leave the private capture directory.
ETH = ("interfaces", "ethernet eth0")
TARGETS = {
    (*ETH, 'description "Offline brace fixture"'),
    (*ETH, "address 192.0.2.2/30"),
    (*ETH, "vif 410", "address 198.51.100.2/30"),
    (*ETH, "vif 410", "address 2001:db8:410::2/64"),
    ("interfaces", "loopback lo", "address 2001:db8:100::1/128"),
    ("protocols", "static", "route 198.18.100.0/24", "blackhole"),
    ("service", "ntp", "server 203.0.113.123"),
}
EXPECTED = {
    "set interfaces ethernet eth0 address '192.0.2.2/30'",
    "set interfaces ethernet eth0 description 'Offline brace fixture'",
    "set interfaces ethernet eth0 vif 410 address '198.51.100.2/30'",
    "set interfaces ethernet eth0 vif 410 address '2001:db8:410::2/64'",
    "set interfaces loopback lo address '2001:db8:100::1/128'",
    "set protocols static route 198.18.100.0/24 blackhole",
    "set service ntp server '203.0.113.123'",
}


def selected_tree(raw):
    """Take the exact paths seen on the console, including empty containers."""
    parents = {path[:n] for path in TARGETS for n in range(1, len(path))}
    seen = set()
    stack = []
    output = []
    for raw_line in raw.splitlines():
        line = raw_line.strip()
        if line == "}":
            if not stack:
                raise ValueError("Unexpected end of VyOS block")
            path = tuple(stack)
            if path in parents or path in TARGETS:
                output.append("    " * (len(stack) - 1) + line)
            stack.pop()
            continue
        if tuple(stack) in TARGETS and line:
            raise ValueError("Expected an empty block")
        is_block = line.endswith(" {")
        name = line[:-2] if is_block else line.removesuffix(" {}")
        path = (*stack, name)
        if path in parents or path in TARGETS:
            if path in seen or (path in parents and not is_block):
                raise ValueError("Unexpected duplicate or incomplete block")
            seen.add(path)
            output.append("    " * len(stack) + line)
        if is_block:
            stack.append(name)
    if stack or seen != parents | TARGETS:
        raise ValueError("Incomplete nested VyOS readback")
    return "\n".join(output) + "\n"


def selected_commands(raw):
    # The live image prints this server key without quotes. Accept only the
    # two fixed forms and keep the observed spelling in the saved file.
    allowed = {line: line for line in EXPECTED}
    allowed["set service ntp server 203.0.113.123"] = "set service ntp server '203.0.113.123'"
    lines = [s.strip() for s in raw.splitlines() if s.strip() in allowed]
    if {allowed[line] for line in lines} != EXPECTED or len(lines) != len(EXPECTED):
        raise ValueError("Incomplete VyOS command readback")
    return "\n".join(lines) + "\n"


def export(scratch, target):
    tree = selected_tree((scratch / "native").read_text())
    commands = selected_commands((scratch / "commands").read_text())
    target.mkdir(mode=0o700)
    (target / "running-readback.cfg").write_text(tree)
    (target / "running-readback.set").write_text(commands)


def terminate(signum, frame):
    raise SystemExit(128 + signum)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, terminate)
    private = collect()
    export(private, private / "selected")
    for raw in ("native", "commands"):
        (private / raw).unlink()
    print("Readbacks saved in the private selected directory.")
