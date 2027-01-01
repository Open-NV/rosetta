"""Check EIGRP config, neighbors, routes and peer ingress on the pinned VS image."""

import hashlib
import json
import sys

from lab.sonic import frr_lab
from lab.sonic.rip.probe import require
from lab.sonic.split.eigrp import paths_guest as guest
from lab.sonic.split.eigrp import run
from opennv_rosetta.sonic_frr_eigrp import parse

OWNER = "opennv.rosetta.sonic.eigrp.paths"
DIGEST = "4354bdcd4b554f2046e5c79adc18fb0bc8f66b64a24cbff50668a275ac8db0ed"


def arguments():
    data = (run.BASE / "paths_guest.py").read_bytes()
    require(hashlib.sha256(data).hexdigest() == DIGEST)
    args = run.arguments()
    return [*args[:2], data.decode("ascii"), *args[2:]]


def issues(report):
    require(report["phase"] == "complete")
    require(set(report["observations"]) == set(guest.SCHEDULE))
    findings = []
    previous = {}
    for name, (changes, delay) in guest.SCHEDULE.items():
        stage = report["observations"][name]
        require(set(stage) == {"red", "blue"})
        for side, n in (("red", 1), ("blue", 2)):
            row = stage[side]
            key = f"{name}-{side}"
            require(type(row["elapsed_ms"]) is int and row["elapsed_ms"] >= delay * 1000)
            if name != "baseline" and not changes:
                require(row["elapsed_ms"] > previous[side])
            previous[side] = row["elapsed_ms"]
            expected = (run.BASE / f"{side}-frr.cfg").read_text()
            if name == "passive":
                expected = expected.replace("!\n", "".join(f" {c}\n" for c in guest.ADD) + "!\n")
            if parse(row["config"]) != parse(expected):
                findings.append(f"{key}-readback-differs")
            if row["repeated"] is not True:
                findings.append(f"{key}-state-changed")
            allowed = {"Ethernet0": f"203.0.113.{3 - n}"}
            for field in ("neighbors", "installed_paths"):
                if row[field] != allowed:
                    findings.append(f"{key}-{field}-differ")
            observed = row["received_at_peer"]
            require(set(observed) == set(guest.PORTS))
            ids = observed["Ethernet0"] + observed["Ethernet4"]
            require(all(type(i) is int and 1 <= i <= guest.COUNT for i in ids))
            require(len(ids) == len(set(ids)))
            if len(ids) != guest.COUNT:
                findings.append(f"{key}-loss")
            if observed["Ethernet4"]:
                findings.append(f"{key}-traffic-on-Ethernet4")
    return findings


if __name__ == "__main__":
    result = frr_lab.execute(arguments(), OWNER, timeout=275)
    print(json.dumps(result, indent=2))
    if result.get("phase") != "complete":
        raise SystemExit(2)
    failures = issues(result)
    if failures:
        print(", ".join(failures), file=sys.stderr)
        raise SystemExit(1)
