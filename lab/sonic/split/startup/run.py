"""Verify precisely which per-daemon files a stock SONiC VS restart activates."""

import argparse
import hashlib
import json
import re
import uuid
from pathlib import Path

from lab.sonic.bgp_filters.run import timestamp
from lab.sonic.frr_lab import owned
from lab.sonic.rip.probe import IMAGE, NAME, PIN, ROOT, docker, require
from lab.sonic.rip.startup.run import BOOT, digest, verify_control
from opennv_rosetta import sonic_split

BASE = Path(__file__).resolve().parent
SOURCE = ROOT / "examples/sonic-split"
LABEL = "opennv.rosetta.sonic.split-startup"
PHASES = ("baseline", "installed", "changed")
INPUT_SHA = "5e46071aebe87e6bac2b3adc9c1a9bb112f1f4716ceb510614f7d2af006ef942"


def fingerprint(files):
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()


def inputs():
    initial = sonic_split.parse(sonic_split.read_directory(SOURCE))
    installed = sonic_split.render(initial)
    require(fingerprint(installed) == INPUT_SHA)
    require(sonic_split.parse(installed) == initial)
    files = dict(installed)
    for name, before, after in (
        ("bgpd.conf", "bgp router-id 192.0.2.2", "bgp router-id 192.0.2.254"),
        ("bgpd.conf", "remote-as 64513", "remote-as 64514"),
        ("ospfd.conf", "ip ospf cost 10", "ip ospf cost 15"),
        ("ospf6d.conf", "ipv6 ospf6 cost 30", "ipv6 ospf6 cost 45"),
        ("eigrpd.conf", "router eigrp 100", "router eigrp 200"),
        ("isisd.conf", "isis metric level-2 30", "isis metric level-2 45"),
        ("ripd.conf", "timers basic 30 180 120", "timers basic 15 90 60"),
        ("ripngd.conf", "timers basic 30 180 120", "timers basic 15 90 60"),
    ):
        require(before in files[name])
        files[name] = files[name].replace(before, after)
    changed = sonic_split.render(sonic_split.parse(files))
    require(files == changed)
    return {"installed": installed, "changed": changed}


def exchange_inputs():
    installed = inputs()["installed"]
    files = sonic_split.read_directory(ROOT / "examples/sonic-split-filters")
    require(
        fingerprint(files) == "d3d880f02bf9bc2ba3076b6dfa0b1bae86975ca5e1db0c88d12714b83a77cb0b"
    )
    require(sonic_split.render(sonic_split.parse(files)) == files)
    require(installed["config_db.json"] == files["config_db.json"])
    changed = {**installed, **files}
    installed["bgpd.conf"] = "".join(
        line for line in files["bgpd.conf"].splitlines(keepends=True) if " prefix-list " not in line
    )
    for plan in (installed, changed):
        require(sonic_split.render(sonic_split.parse(plan)) == plan)
    return {"installed": installed, "changed": changed}


def exchange_sources():
    files = {
        "peer.py": BASE / "peer.py",
        "delivery.py": BASE / "delivery.py",
        **{
            name: ROOT / name
            for name in (
                "lab/eos/peer/peer_worker.py",
                "lab/eos/ipv6/peer_worker.py",
                "lab/vyos/bgp_transit/peer.py",
            )
        },
    }
    return {name: path.read_text("ascii") for name, path in files.items()}, list(files.values())


def observe(target, *, exchange=False):
    plans = exchange_inputs() if exchange else inputs()
    require(IMAGE == "sha256:dd6f7b5f5c96daf6bf7c4ad39420b291f21a09178dff1e4865166fe00a180934")
    require(digest(BOOT) == "36dab10873e865b1a04bb8bb3306697d55ab16ddf08ce5578d4319fd865ac664")
    require(not docker("ps", "--all", "--filter", "name=^/" + NAME + "$", "--format", "{{.ID}}"))
    token = uuid.uuid4().hex
    boot = BOOT.read_text("ascii")
    worker = (BASE / "guest.py").read_text("ascii")
    target.mkdir(mode=0o700, parents=True, exist_ok=False)
    report = {
        "build": PIN["build_label"],
        "image_config_id": IMAGE,
        "source_revision": PIN["source_revision"],
        "archive_sha256": PIN["artifact_sha256"],
        "started_utc": timestamp(),
        "input_sha256": {key: fingerprint(files) for key, files in plans.items()},
        "runner_sha256": {
            str(p.relative_to(ROOT)): digest(p)
            for p in (Path(__file__).resolve(), BASE / "guest.py", BOOT)
        },
        "network": "none",
        "stages": {},
        "removed": False,
    }
    if exchange:
        payload, paths = exchange_sources()
        exchange_worker = BASE / "exchange.py"
        report["runner_sha256"].update(
            {str(p.relative_to(ROOT)): digest(p) for p in [exchange_worker, *paths]}
        )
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
        *(
            ["--sysctl", "net.ipv4.ip_forward=1", "--sysctl", "net.ipv6.conf.all.forwarding=1"]
            if exchange
            else []
        ),
        "--cap-add",
        "NET_ADMIN",
        "--cap-add",
        "SYS_ADMIN",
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

    def current():
        row = owned(cid, token, LABEL)
        require(row["State"]["Running"] and row["Image"] == IMAGE)
        return row["State"]["StartedAt"]

    try:
        verify_control(owned(cid, token, LABEL), boot, traffic=exchange, ipv6=exchange)
        docker("start", cid)
        before = current()
        for phase in PHASES:
            require(current() == before)
            if phase != "baseline":
                docker("restart", "--time", "15", cid, timeout=60)
                after = current()
                require(before != after)
                before = after
            data = json.loads(
                docker(
                    "exec",
                    cid,
                    "python3",
                    "-I",
                    "-B",
                    "-c",
                    worker,
                    phase,
                    json.dumps(plans),
                    timeout=245,
                )
            )
            require(current() == before)
            report["stages"][phase] = data
            print(phase, data["step"], data.get("error", ""), flush=True)
            require(data["step"] == "observed")
            if exchange and phase != "baseline":
                result = json.loads(
                    docker(
                        "exec",
                        cid,
                        "python3",
                        "-I",
                        "-B",
                        "-c",
                        exchange_worker.read_text("ascii"),
                        json.dumps(payload),
                        plans[phase]["bgpd.conf"],
                        timeout=185,
                    )
                )
                data["exchange"] = result
                print(
                    phase,
                    result.get("step"),
                    result.get("error", ""),
                    result.get("line", ""),
                    flush=True,
                )
                require(
                    current() == before and result["step"] == "observed" and "error" not in result
                )
    finally:
        owned(cid, token, LABEL)
        docker("rm", "--force", cid, timeout=40)
        require(not docker("ps", "--all", "--filter", "id=" + cid, "--format", "{{.ID}}"))
        report["removed"] = True
        report["finished_utc"] = timestamp()
        (target / "trial.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("target", type=Path)
    cli.add_argument(
        "--exchange", action="store_true", help="Test dual-stack eBGP with and without prefix lists"
    )
    args = cli.parse_args()
    observe(args.target, exchange=args.exchange)
