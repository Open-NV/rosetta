"""Restart one stock SONiC VS guest with Rosetta's translated BGP tables."""

import argparse
import json
import re
import uuid
from pathlib import Path

from lab.sonic.bgp_filters import guest, run
from lab.sonic.frr_lab import owned
from lab.sonic.rip.probe import IMAGE, NAME, PIN, docker, require
from lab.sonic.rip.startup.run import BOOT, digest, verify_control

BASE = Path(__file__).resolve().parent
LABEL = "opennv.rosetta.sonic.bgp-startup"


def restored(report):
    """Require both post-restart samples to match before reporting success."""
    restart = report["stages"]["restart"]
    samples = restart["samples"]
    expected_tables = sorted(json.loads(run.EXAMPLE.read_bytes()))
    return (
        report["removed"] is True
        and restart["phase"] == "observed"
        and len(samples) == 2
        and all(
            row["services"].get("bgpd") == "RUNNING"
            and row["metadata_matches"] is True
            and row["matching_tables"] == expected_tables
            and row["complete_match"] is True
            and row["active"] == guest.EXPECTED_ACTIVE
            and row["other_policy_lines"] == 0
            for row in samples
        )
    )


def observe(target):
    require(not docker("ps", "--all", "--filter", "name=^/" + NAME + "$", "--format", "{{.ID}}"))
    raw = run.candidate()
    require(digest(BOOT) == "36dab10873e865b1a04bb8bb3306697d55ab16ddf08ce5578d4319fd865ac664")
    require(IMAGE == "sha256:dd6f7b5f5c96daf6bf7c4ad39420b291f21a09178dff1e4865166fe00a180934")
    boot = BOOT.read_text("ascii")
    probe = (BASE / "probe.py").read_text("ascii")
    target.mkdir(mode=0o700)
    token = uuid.uuid4().hex
    report = {
        "image_config_id": IMAGE,
        "source_revision": PIN["source_revision"],
        "build": PIN["build_label"],
        "started_utc": run.timestamp(),
        "input_sha256": run.digest(raw),
        "probe_sha256": run.digest(probe),
        "stages": {},
        "removed": False,
    }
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
        state = owned(cid, token, LABEL)
        require(state["Image"] == IMAGE and state["State"]["Running"])
        return state["State"]["StartedAt"]

    try:
        verify_control(owned(cid, token, LABEL), boot)
        docker("start", cid)
        before = current()
        for stage in ("initial", "restart"):
            require(before == current())
            if stage == "restart":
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
                    probe,
                    stage,
                    raw,
                    json.dumps(guest.EXPECTED_ACTIVE),
                    timeout=205,
                )
            )
            require(current() == before)
            report["stages"][stage] = data
            print(stage, data["phase"], data.get("error", ""), flush=True)
            require(data["phase"] == "observed")
    finally:
        owned(cid, token, LABEL)
        docker("rm", "--force", cid, timeout=40)
        require(not docker("ps", "--all", "--filter", "id=" + cid, "--format", "{{.ID}}"))
        report["removed"] = True
        report["finished_utc"] = run.timestamp()
        (target / "trial.json").write_text(json.dumps(report, indent=2) + "\n")
    return restored(report)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("target", type=Path)
    if not observe(cli.parse_args().target):
        raise SystemExit("SONiC did not restore all running BGP filters. Review trial.json.")
