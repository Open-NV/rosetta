"""Run the packaged FRR PBR trial in the sole disposable SONiC lab slot."""

import datetime as dt
import hashlib
import json
import os
import signal
import sys
import uuid
from pathlib import Path

from lab.sonic import frr_lab
from lab.sonic.rip.probe import IMAGE, PIN, require
from lab.sonic.split.pbr import guest
from opennv_rosetta.frr_split import parse_frr_split, render_frr_split

LABEL = "opennv.rosetta.sonic.pbr"
WORKER_SHA = "0e78d2bc7adbf76870c79db14cabf9bf9a1a9ef6472fe4412248313ad3129bd6"
BASE = Path(__file__).resolve().parent


def sha(raw):
    return hashlib.sha256(raw.encode("ascii")).hexdigest()


def inputs():
    require(
        IMAGE
        == frr_lab.IMAGE
        == "sha256:dd6f7b5f5c96daf6bf7c4ad39420b291f21a09178dff1e4865166fe00a180934"
    )
    require(
        PIN["build_label"] == "master.1318746-cbd805516"
        and PIN["artifact_sha256"]
        == "70edc08645b119c226d217b0be2265e79af7dd9c52c23e5317e5d214f29b7f15"
    )
    source = (BASE / "guest.py").read_bytes().decode("ascii")
    require(sha(source) == WORKER_SHA)
    cfg = (BASE / "policy.cfg").read_bytes().decode("ascii")
    require(cfg == guest.POLICY == render_frr_split(parse_frr_split(cfg)))
    require((BASE / "withdraw.cfg").read_text(encoding="ascii") == guest.WITHDRAW)
    return ["-I", "-c", source]


def expected():
    def step(link):
        return {
            "matched": {"interface": link, "sequences": [1, 2, 3]},
            "control": {"interface": "Ethernet4", "sequences": [1, 2, 3]},
        }

    return {
        "phase": "complete",
        "step": "complete",
        "baseline": step("Ethernet4"),
        "pbr_selected": step("Ethernet8"),
        "policy_removed": step("Ethernet4"),
        "policy_sha256": sha(guest.POLICY),
        "probe": "3 IPv4 ICMP echoes per source per phase",
        "matched_source": "198.51.100.10",
        "control_source": "198.51.100.20",
        "target": "198.18.0.100",
        "pbrd_enabled_for_trial": True,
        "startup_setting_changed": False,
    }


def check(raw):
    require(type(raw) is dict)
    result = raw.copy()
    if result.get("phase") == "failed":
        if "diagnosis" in result:
            fields = result.pop("diagnosis")
            require(
                result.get("step") == "policy-withdraw"
                and type(fields) is dict
                and set(fields)
                in (
                    {"category", "marker", "frr_exited"},
                    {"category", "marker", "frr_exited", "policy_state", "return_code"},
                )
            )
            require(
                fields["category"]
                in ("cli-output", "nonzero", "timeout", "system", "validation", "other")
                and fields["marker"] in guest.ERRORS
            )
            if "policy_state" in fields:
                value = fields["return_code"]
                require(fields["policy_state"] in ("attached", "detached", "unknown"))
                require(value is None or type(value) is int and -128 <= value <= 255)
            exited = fields["frr_exited"]
            require(
                type(exited) is list
                and len(exited) == 3
                and all(type(flag) is bool for flag in exited)
            )
        require(set(result) == {"phase", "step"} and result["step"] in guest.STEPS)
        return raw
    attached = result.pop("attached")
    detached = result.pop("detached")
    require(json.dumps(result, sort_keys=True) == json.dumps(expected(), sort_keys=True))
    require(guest.scoped_readback(attached, True) == attached)
    require(guest.scoped_readback(detached, False) == detached)
    require(parse_frr_split(attached) == parse_frr_split(guest.POLICY))
    require(attached.split("interface Ethernet0\n")[0] == detached)
    return raw


def run(cache):
    args = inputs()
    cache.mkdir(mode=0o700, parents=True, exist_ok=False)
    start = dt.datetime.now(dt.timezone.utc)
    raw = frr_lab.execute(args, LABEL, timeout=125, pbr=True)
    finish = dt.datetime.now(dt.timezone.utc)
    result = check(raw)
    report = {
        "build": PIN["build_label"],
        "archive_sha256": PIN["artifact_sha256"],
        "image_config_id": IMAGE,
        "guest_sha256": WORKER_SHA,
        "frr": "10.7.1",
        "network": "none",
        "normal_startup": False,
        "config_db_applied": False,
        "read_only_root": True,
        "cpu_limit": 0.5,
        "memory_mib": 512,
        "started_utc": start.isoformat(),
        "finished_utc": finish.isoformat(),
        "observations": result,
    }
    with (cache / "trial.json").open("x", encoding="ascii") as dest:
        json.dump(report, dest, indent=2)
        dest.write("\n")
    if result["phase"] != "complete":
        sys.exit("PBR trial incomplete at " + result["step"])
    print("PBR policy and control probes matched, disposable container removed")


def interrupted(*_):
    raise SystemExit("PBR trial interrupted")


if __name__ == "__main__":
    os.umask(0o077)
    signal.signal(signal.SIGTERM, interrupted)
    base = Path(os.environ.get("ROSETTA_CACHE_DIR", Path.home() / "Library/Caches/opennv-rosetta"))
    trial = base / ("sonic-pbr-" + uuid.uuid4().hex)
    print(trial, flush=True)
    run(trial)
