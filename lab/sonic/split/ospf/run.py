"""Check both the FRR route and the software forwarding entry in an isolated pair."""

import hashlib
import json
import sys
from pathlib import Path

from lab.sonic import frr_lab
from lab.sonic.rip.probe import require
from lab.sonic.split.interior import run as interior
from lab.sonic.split.ospf import guest
from opennv_rosetta import sonic_frr_routing as routing

BASE = Path(__file__).resolve().parent
OWNER = "opennv.rosetta.sonic.ospf.paths"
DIGESTS = {
    "guest.py": "a860ed242862b113a2d6b175c2f391c4deddc8a3e3ca02bba7870307dcff6cdd",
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


def issues(report):
    require(report.get("phase") == "complete" and set(report["observations"]) == set(guest.STAGES))
    failures = []
    for stage, rows in report["observations"].items():
        require(set(rows) == set(guest.SIDES))
        for side, row in rows.items():
            number = 1 if stage == "one" and side == "red" else 2
            selected = row["rib"]
            if (
                type(row["limit"]) is not int
                or row["limit"] != number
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


if __name__ == "__main__":
    result = frr_lab.execute(arguments(), OWNER, timeout=165, transit=True)
    print(json.dumps(result, indent=2))
    if result.get("phase") != "complete":
        raise SystemExit(2)
    failures = issues(result)
    if failures:
        print(", ".join(failures), file=sys.stderr)
        raise SystemExit(1)
