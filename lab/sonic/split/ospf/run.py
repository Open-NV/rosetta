"""Check both the FRR route and the software forwarding entry in an isolated pair."""

import hashlib
import json
import signal
from pathlib import Path

from lab.sonic import frr_lab
from lab.sonic.rip.probe import require
from lab.sonic.split.interior import run as interior
from lab.sonic.split.ospf import guest
from opennv_rosetta import sonic_frr_routing as routing

BASE = Path(__file__).resolve().parent
OWNER = "opennv.rosetta.sonic.ospf.paths"
DIGESTS = {
    "guest.py": "0d7f2a134bf80e4dd533f9ed5d61117a8f156c47bafc8e076321759f18c8e934",
    "red.cfg": "2e82be8e981fcebfdb15cfbbf33a9dee752e02525b2b45187edf781c30bc8393",
    "blue.cfg": "d93189515b8331be29263efb788cabc8a1c19d89710951edd62c78308d8428fe",
}


def arguments():
    base = interior.inputs("ospf6")[2]
    files = {}
    for name, digest in DIGESTS.items():
        raw = (BASE / name).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == digest)
        files[name] = raw.decode("ascii")
        if name.endswith(".cfg"):
            require(routing.render(routing.parse(files[name])) == files[name])
    return ["-I", "-c", files["guest.py"], base, *[files[s + ".cfg"] for s in guest.SIDES]]


def issues(report, *, initial=False):
    stages = ("two", "one", "restored") if initial else guest.STAGES
    require(report.get("phase") == "complete" and set(report["observations"]) == set(stages))
    failures = []
    original = report["observations"]["one"]["red"]["kernel"]
    if not initial:
        require(len(original) == 1 and original[0] in guest.PORTS)
        messages = report["interface_cli"]
        require(set(messages) == {"higher-cost", "restored"})
        for result in messages.values():
            require(
                type(result["exit_status"]) is int
                and result["exit_status"] == 0
                and result["response"] in {"empty", "no-change-note"}
            )
        require(
            report["cost_changes"]
            == {
                "higher-cost": {"port": original[0], "cost": 40},
                "restored": {"port": original[0], "cost": 10},
            }
        )
    for stage, rows in report["observations"].items():
        require(set(rows) == set(guest.SIDES))
        for side, row in rows.items():
            number = 1 if stage in {"one", "higher-cost", "raised-limit"} and side == "red" else 2
            limit = 1 if stage in {"one", "higher-cost"} and side == "red" else 2
            if (
                stage in {"higher-cost", "raised-limit"}
                and side == "red"
                and row["kernel"] == original
            ):
                failures.append(stage + "-stale-port")
            selected = row["rib"]
            if (
                type(row["limit"]) is not int
                or row["limit"] != limit
                or selected != row["kernel"]
                or len(selected) != number
                or sorted(set(selected)) != selected
                or not set(selected) <= set(guest.PORTS)
                or row["stable"] is not True
                or type(row["replies"]) is not int
                or row["replies"] != 3
            ):
                failures.append(stage + "-" + side)
    return failures


def main():
    result = frr_lab.execute(arguments(), OWNER, timeout=165, transit=True)
    # The batch log combines both output streams. Keep each trial a single JSON object.
    if result.get("phase") != "complete":
        print(json.dumps(result, indent=2))
        return 2
    failures = issues(result)
    if failures:
        result["failed_checks"] = failures
    print(json.dumps(result, indent=2))
    return int(bool(failures))


if __name__ == "__main__":
    for sig in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(sig, signal.default_int_handler)
    raise SystemExit(main())
