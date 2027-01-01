"""Run independent EIGRP withdrawals and keep every observation for offline review."""

import argparse
import datetime as dt
import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor

from lab.sonic import frr_lab
from lab.sonic.rip.probe import require
from lab.sonic.split.eigrp import paths, recovery, run
from lab.sonic.split.eigrp import withdraw_guest as guest

OWNER = "opennv.rosetta.sonic.eigrp.withdraw."
PINS = {
    "withdraw_guest.py": "b36072a370443e24c911b5c4eb3c558cd3e529c5d26e16e92c693bff066652a1",
    "continuity.py": "542808db9fe77b9dc55af9b3c408c2d5c0743495b66a59badf3bb962ae47b22c",
}


def arguments(variant):
    require(variant in guest.PLANS)
    for side in recovery.ROUTERS:
        recovery.original(side)
    args = paths.arguments()
    programs = []
    for name, digest in PINS.items():
        data = (run.BASE / name).read_bytes()
        require(hashlib.sha256(data).hexdigest() == digest)
        programs.append(data.decode("ascii"))
    return [*args[:2], *programs, *args[2:], variant]


def trial(variant):
    args = arguments(variant)
    start = dt.datetime.now(dt.timezone.utc).isoformat()
    result = frr_lab.execute(args, OWNER + variant, timeout=250)
    require(result["variant"] == variant)
    result.update(
        started_utc=start,
        finished_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
        image=frr_lab.IMAGE,
        network="none",
        sources={**PINS, "paths_guest.py": paths.DIGEST, **run.SOURCES},
    )
    return result


def batch(variants, jobs=len(guest.PLANS)):
    require(
        variants and len(set(variants)) == len(variants) and set(variants) <= guest.PLANS.keys()
    )
    require(type(jobs) is int and 1 <= jobs <= len(guest.PLANS))
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        return dict(zip(variants, pool.map(trial, variants), strict=True))


if __name__ == "__main__":
    from lab.sonic.split.eigrp.withdraw_review import summarize

    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--jobs", type=int, choices=range(1, len(guest.PLANS) + 1), default=len(guest.PLANS)
    )
    cli.add_argument("--variant", choices=tuple(guest.PLANS), action="append")
    opts = cli.parse_args()
    selected = opts.variant or list(guest.PLANS)
    if len(set(selected)) != len(selected):
        cli.error("Choose each variant only once")
    reports = batch(selected, opts.jobs)
    print(json.dumps(reports, indent=2))
    raise SystemExit(summarize(reports, sys.stderr))
