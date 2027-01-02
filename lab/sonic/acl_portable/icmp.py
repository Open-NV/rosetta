"""Install a fixed IOS XE to SONiC IPv6 translation and check simulated selectors."""

import json
import re
import signal
import subprocess
import sys
import uuid
from pathlib import Path

from lab.sonic.acl_portable import run as base
from lab.sonic.acl_portable.traffic import _docker_input, _write_private, digest
from lab.sonic.acl_redirect.run import verify
from lab.sonic.frr_lab import owned
from lab.sonic.rip.probe import IMAGE, PIN, docker, require
from opennv_rosetta import parse, translate
from opennv_rosetta.openconfig import from_openconfig, to_openconfig

PLAN = base.PLAN.parent / "icmpv6/sonic.json"
PATHS = (
    PLAN,
    PLAN.with_name("iosxe.cfg"),
    base.BOOT,
    base.BASE / "guest.py",
    base.BASE / "icmp_guest.py",
    base.BASE / "traffic.py",
    Path(__file__).resolve(),
)
GUEST = "/tmp/rosetta-icmp6"


def inputs():
    require(IMAGE == "sha256:dd6f7b5f5c96daf6bf7c4ad39420b291f21a09178dff1e4865166fe00a180934")
    require(digest(PLAN) == "1a38d454b420b1d0f73ff0c38b7bf83242fdf56e145975e9d0f091378ca8a967")
    plan = json.loads(PLAN.read_text())
    text = PLAN.with_name("iosxe.cfg").read_text()
    data = to_openconfig(parse("iosxe", text), platform="iosxe")
    model = from_openconfig(data, platform="sonic", interface_map={"GigabitEthernet1": "Ethernet0"})
    require(json.loads(translate("sonic", model)) == plan)
    return plan


def trial(plan):
    name, label, token = base.NAME, base.LABEL, uuid.uuid4().hex
    require(not docker("ps", "--all", "--filter", "name=^/" + name + "$", "--format", "{{.ID}}"))
    boot = base.BOOT.read_text()
    cid = docker(
        "create",
        "--platform",
        "linux/amd64",
        "--name",
        name,
        "--pull",
        "never",
        "--label",
        label + "=" + token,
        "--network",
        "none",
        "--cap-add",
        "NET_ADMIN",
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
    require(re.fullmatch("[0-9a-f]{64}", cid))
    try:
        verify(owned(cid, token, label), boot, True)
        docker("start", cid)
        docker("exec", cid, "mkdir", "-m700", GUEST)
        for file in ("guest.py", "icmp_guest.py"):
            _docker_input(
                ["exec", "-i", cid, "sh", "-ec", f"umask 077; cat > {GUEST}/{file}"],
                (base.BASE / file).read_bytes(),
            )
        result = subprocess.run(
            ["docker", "exec", cid, "python3", "-I", f"{GUEST}/icmp_guest.py", json.dumps(plan)],
            capture_output=True,
            stdin=subprocess.DEVNULL,
            text=True,
            timeout=325,
        )
        if result.returncode:
            raise RuntimeError("guest observation failed " + str(result.stderr.splitlines()[-1:]))
        require(owned(cid, token, label)["State"]["Running"])
        return json.loads(result.stdout)
    finally:
        owned(cid, token, label)
        docker("rm", "--force", cid, timeout=40)
        require(not docker("ps", "--all", "--filter", "id=" + cid, "--format", "{{.ID}}"))


def run(directory):
    plan = inputs()
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    report = {
        "build": PIN["build_label"],
        "image_config_id": IMAGE,
        "network": "none",
        "tap": True,
        "archive_sha256": PIN["artifact_sha256"],
        "source_revision": PIN["source_revision"],
        "inputs_sha256": {str(p.relative_to(base.ROOT)): digest(p) for p in PATHS},
        "observation": trial(plan),
        "removed": True,
        "forwarding_tested": False,
    }
    _write_private(
        directory / "trial.json", (json.dumps(report, sort_keys=True, indent=2) + "\n").encode()
    )


if __name__ == "__main__":

    def stop(*_):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    require(len(sys.argv) == 2)
    run(Path(sys.argv[1]))
