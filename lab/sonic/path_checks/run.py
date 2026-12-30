"""Run bounded Linux echo and path checks inside the one pinned SONiC VS slot."""

import datetime as dt
import hashlib
import json
import signal
import sys
from pathlib import Path

from lab.sonic import frr_lab
from lab.sonic.rip.probe import IMAGE, PIN, require

LABEL = "opennv.rosetta.sonic.path"
WORKER = Path(__file__).with_name("guest.py")
WORKER_SHA = "3e54422b55c618cc65a5065514bb31e2a64b79297635a8b427bc2aca90dc74b7"
EXPECTED = {
    "ping4": "replies-3",
    "ping6": "replies-3",
    "trace4": "one-hop",
    "trace6": "one-hop",
    "traceroute6": "one-hop",
    "ipv4-1500-1472": "replies-1",
    "ipv4-1500-1473": "local-mtu-limit",
    "ipv6-1500-1452": "replies-1",
    "ipv6-1500-1453": "local-mtu-limit",
    "ipv4-1400-1372": "replies-1",
    "ipv4-1400-1373": "local-mtu-limit",
    "ipv6-1400-1352": "replies-1",
    "ipv6-1400-1353": "local-mtu-limit",
}


def inputs():
    require(
        IMAGE
        == frr_lab.IMAGE
        == "sha256:dd6f7b5f5c96daf6bf7c4ad39420b291f21a09178dff1e4865166fe00a180934"
    )
    require(PIN["build_label"] == "master.1318746-cbd805516")
    require(
        PIN["artifact_sha256"] == "70edc08645b119c226d217b0be2265e79af7dd9c52c23e5317e5d214f29b7f15"
    )
    body = WORKER.read_bytes()
    require(hashlib.sha256(body).hexdigest() == WORKER_SHA)
    return ["-I", "-c", body.decode("ascii")]


def check(results):
    require(type(results) is dict and results.keys() == EXPECTED.keys())
    for key, reference in EXPECTED.items():
        require(results[key] in (reference, "nonzero", "unavailable", "timeout", "unconfirmed"))
    return "matched" if results == EXPECTED else "partial"


def run(dest):
    args = inputs()
    dest.mkdir(parents=True, mode=0o700, exist_ok=False)
    start = dt.datetime.now(dt.timezone.utc)
    results = frr_lab.execute(args, LABEL, timeout=150)
    finish = dt.datetime.now(dt.timezone.utc)
    status = check(results)
    info = {
        "build": PIN["build_label"],
        "archive_sha256": PIN["artifact_sha256"],
        "image_config_id": IMAGE,
        "guest_sha256": WORKER_SHA,
        "started_utc": start.isoformat(),
        "finished_utc": finish.isoformat(),
        "cpu_limit": 0.5,
        "memory_mib": 512,
        "network": "none",
        "read_only_root": True,
        "normal_startup": False,
        "config_db_applied": False,
        "transit_forwarding_tested": False,
        "observations": results,
        "status": status,
    }
    with (dest / "trial.json").open("x", encoding="ascii") as stream:
        json.dump(info, stream, indent=2)
        stream.write("\n")
    print("SONiC VS endpoint checks", status)
    return int(status != "matched")


def stop(*_):
    raise SystemExit("Interrupted")


if __name__ == "__main__":
    for sig in (signal.SIGHUP, signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, stop)
    raise SystemExit(run(Path(sys.argv[1])))
