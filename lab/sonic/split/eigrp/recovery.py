"""Check router process removal and the actual ingress port after EIGRP rollback."""

import datetime as dt
import hashlib
import json
import sys
from concurrent.futures import ThreadPoolExecutor

from lab.sonic import frr_lab
from lab.sonic.rip.probe import require
from lab.sonic.split.eigrp import paths, run
from lab.sonic.split.eigrp import recovery_guest as guest
from lab.sonic.split.eigrp.guest import active_paths
from lab.sonic.split.eigrp.guest import neighbors as run_neighbors
from opennv_rosetta import sonic_frr_eigrp as eigrp

OWNER = "opennv.rosetta.sonic.eigrp.recovery"
DIGEST = "aa950284e6699aa4908c4deeb2acc56ab3ab10a854d016c5cf6f6abaa880749d"
ROUTERS = {"red": (1, "ios"), "blue": (2, "iosxe")}


def original(side):
    """The fixed FRR files must still match Rosetta's two Cisco conversions."""
    _, profile = ROUTERS[side]
    text = (run.BASE / f"{side}-{profile}.cfg").read_text()
    config = (run.BASE / f"{side}-frr.cfg").read_text()
    require(eigrp.to_frr(profile, text) == config)
    return config


def arguments(variant):
    require(variant in guest.VARIANTS)
    for side in ROUTERS:
        original(side)
    data = (run.BASE / "recovery_guest.py").read_bytes()
    require(hashlib.sha256(data).hexdigest() == DIGEST)
    args = paths.arguments()
    return [*args[:2], data.decode("ascii"), *args[2:], variant]


def compare(name, side, row):
    """Run the public file checker against the observed route and the independent peer list."""
    local, _ = ROUTERS[side]
    remote = 3 - local
    allowed = [f"Ethernet0=203.0.113.{remote}"]
    config = original(side)
    if name in ("passive", "both-active"):
        commands = [guest.EXTRA]
        if name == "passive":
            commands.append(guest.PASSIVE)
        else:
            allowed.append(f"Ethernet4=203.0.113.{remote + 4}")
        config = config.replace("!\n", "".join(" " + cmd + "\n" for cmd in commands) + "!\n")
    return eigrp.check(
        config,
        row["config"],
        row["table"],
        allowed,
        prefix=f"192.0.2.{remote}/32",
        routes=json.dumps(row["kernel"]),
        frr_route=json.dumps(row["rib"]),
    )


def issues(report):
    """Record all policy discrepancies, including ones invisible in the config."""
    stages = guest.stages(report["variant"])
    require(report["phase"] == "complete" and list(report["observations"]) == list(stages))
    require(report["image"] == frr_lab.IMAGE and report["network"] == "none")
    require(report["guest_sha256"] == DIGEST and report["started_utc"] < report["finished_utc"])
    findings = []
    for name, (commands, delay) in stages.items():
        stage = report["observations"][name]
        require(stage.keys() == ROUTERS.keys())
        for side, row in stage.items():
            key = name + "/" + side + "/"
            require(type(row["elapsed_ms"]) is int and row["elapsed_ms"] >= delay * 1000)
            if commands == (guest.REMOVE,):
                require(
                    row["process_present"] is False and row["rib"] == {} and row["kernel"] == []
                )
                if row["daemon_exit"] is not None:
                    require(type(row["daemon_exit"]) is int)
                    findings.append(key + "daemon-exited")
                continue
            require(row["process_present"] is True and row["stable"] is True)
            remote = 3 - ROUTERS[side][0]
            require(row["neighbors"] == run_neighbors(row["table"], remote))
            require(row["installed_paths"] == active_paths(row["rib"], row["kernel"], remote))
            result = compare(name, side, row)
            findings.extend(key + issue for issue in result["issues"])
            observed = row["received_at_peer"]
            require(set(observed) == set(paths.guest.PORTS))
            ids = observed["Ethernet0"] + observed["Ethernet4"]
            require(all(type(i) is int and 1 <= i <= paths.guest.COUNT for i in ids))
            require(len(set(ids)) == len(ids))
            if len(ids) != paths.guest.COUNT:
                findings.append(key + "packet-loss")
            if name != "both-active" and observed["Ethernet4"]:
                findings.append(key + "traffic-on-Ethernet4")
            if name == "both-active" and any(not observed[p] for p in paths.guest.PORTS):
                findings.append(key + "missing-test-path")
    return findings


def trial(variant):
    args = arguments(variant)
    start = dt.datetime.now(dt.timezone.utc).isoformat()
    report = frr_lab.execute(args, OWNER + "." + variant, timeout=175)
    require(report["variant"] == variant)
    report.update(
        started_utc=start,
        finished_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
        image=frr_lab.IMAGE,
        guest_sha256=DIGEST,
        network="none",
    )
    return report


def both():
    with ThreadPoolExecutor(max_workers=2) as pool:
        return dict(zip(guest.VARIANTS, pool.map(trial, guest.VARIANTS), strict=True))


if __name__ == "__main__":
    records = both()
    print(json.dumps(records, indent=2))
    if any(record["phase"] != "complete" for record in records.values()):
        raise SystemExit(2)
    findings = [variant + "/" + issue for variant, r in records.items() for issue in issues(r)]
    if findings:
        print(", ".join(findings), file=sys.stderr)
        raise SystemExit(1)
