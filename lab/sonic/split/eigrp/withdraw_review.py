"""Replay saved withdrawal samples without starting the routing software."""

import argparse
import json
import sys
from pathlib import Path

from lab.sonic.rip.probe import require
from lab.sonic.split.eigrp import recovery, withdraw
from lab.sonic.split.eigrp.withdraw_guest import LINK, NETWORK, PHASES, PLANS, final_wait
from opennv_rosetta import sonic_frr_eigrp as eigrp

ROOT = Path(__file__).resolve().parents[4]
EXAMPLES = ROOT / "examples/eigrp"
CAPTURES = ROOT / "fixtures/captures/sonic/split/eigrp-withdrawal"


def expected(variant, phase, side):
    n, profile = recovery.ROUTERS[side]
    first, second = phase == "first", phase == "second"
    down = (variant == "before" and first) or (variant in {"before", "after"} and second)
    extra = phase == "both" or (first and variant not in {"after", "late"})
    ports = ["Ethernet0"] if down else ["Ethernet0", "Ethernet4"]
    peers = [f"Ethernet0=203.0.113.{3 - n}"]
    if extra and not down:
        peers.append(f"Ethernet4=203.0.113.{7 - n}")
    config = recovery.original(side)
    if extra:
        config = config.replace("!\n", f" {NETWORK}\n!\n")
    reverse = variant == "reverse" and phase in {"second", "restored", "settled"}
    if reverse:
        peers = [f"Ethernet4=203.0.113.{7 - n}"]
        config = config.replace("network 203.0.113.0/30", NETWORK)
    if (variant in {"limit", "reverse", "variance"} and first) or (
        variant in {"limit", "reverse", "variance", "late"} and second
    ):
        sample_name = "variance" if variant == "variance" else "limit"
        text = (EXAMPLES / f"{profile}-{sample_name}.cfg").read_text()
        if second:
            removed = 0 if reverse else 4
            text = text.replace(f" network 203.0.113.{removed} 0.0.0.3\n", "")
        config = eigrp.to_frr(profile, text)
    if variant == "delay" and (first or second):
        config += "interface Ethernet4\n delay 12000\n!\n"
    return config, ports, peers


def sample(variant, phase, side, row):
    """Interface shutdown belongs to zebra. Require it separately from the EIGRP file."""
    config, ports, peers = expected(variant, phase, side)
    problems = []
    if row["up"] != ports:
        problems.append("unexpected-link-state")
    actual = row["config"]
    shutdown = f"{LINK}\n shutdown\n!\n"
    if actual.count(shutdown) != int("Ethernet4" not in ports):
        problems.append("shutdown-readback-differs")
    active = eigrp.check(
        config,
        actual.replace(shutdown, ""),
        row["neighbors"],
        peers,
        prefix=f"192.0.2.{3 - recovery.ROUTERS[side][0]}/32",
        routes=json.dumps(row["kernel"]),
        frr_route=json.dumps(row["rib"]),
    )
    problems.extend(active["issues"])
    if phase == "both" and active["installed_paths"] != 2:
        problems.append("two-path-control-missing")
    if "probe_errno" in row:
        require("received" not in row)
        return problems + ["probe-error"]
    arrivals = row["received"]
    require(set(arrivals) == {"Ethernet0", "Ethernet4"})
    packets = arrivals["Ethernet0"] + arrivals["Ethernet4"]
    require(all(type(n) is int and 1 <= n <= 24 for n in packets))
    require(len(set(packets)) == len(packets))
    if len(packets) != 24:
        problems.append("probe-loss")
    if len(peers) == 1 and any(
        ids for port, ids in arrivals.items() if port != peers[0].split("=")[0]
    ):
        problems.append("traffic-on-removed-path")
    if phase == "both" and any(not ids for ids in arrivals.values()):
        problems.append("two-link-control-missing")
    return problems


def issues(report):
    variant = report["variant"]
    require(variant in PLANS and report["phase"] == "complete")
    require(report["image"] == withdraw.frr_lab.IMAGE and report["network"] == "none")
    require(
        report["sources"]
        == {**withdraw.PINS, "paths_guest.py": withdraw.paths.DIGEST, **withdraw.run.SOURCES}
    )
    require(report["started_utc"] < report["finished_utc"])
    require(set(report["observations"]) == set(PHASES))
    require(report["continuity"].keys() == recovery.ROUTERS.keys())
    failures = []
    if variant in {"before", "after", "delay"}:
        require(report["restore"].keys() == recovery.ROUTERS.keys())
        for side, result in report["restore"].items():
            require(type(result["exit"]) is int and type(result["diagnostic"]) is bool)
            if result["exit"] or result["diagnostic"]:
                failures.append(f"restored/{side}/command-diagnostic")
    else:
        require("restore" not in report)
    for side, counts in report["continuity"].items():
        sent, received = counts["sent"], counts["received"]
        require(type(sent) is int and type(received) is int and 0 <= received <= sent)
        require(type(counts["elapsed_ms"]) is int)
        require(
            counts["running_at_stop"] is True
            and counts["elapsed_ms"] >= (26 + final_wait(variant)) * 1000
            and sent > 0
        )
        if sent != received:
            failures.append(f"continuity/{side}/echo-loss")
    for phase in PHASES:
        stage = report["observations"][phase]
        require(stage.keys() == recovery.ROUTERS.keys())
        for side, row in stage.items():
            seconds = {"baseline": 18, "both": 18, "settled": final_wait(variant)}.get(phase, 8)
            require(type(row["elapsed_ms"]) is int and row["elapsed_ms"] >= seconds * 1000)
            failures.extend(
                f"{phase}/{side}/{problem}" for problem in sample(variant, phase, side, row)
            )
    return failures


def summarize(reports, stream):
    """Show final traffic in each direction and retain earlier mismatches in the exit code."""
    if not isinstance(reports, dict) or not reports or not reports.keys() <= PLANS.keys():
        print("Unrecognized withdrawal report", file=stream)
        return 2
    status = 0
    print(
        "Trial     Pings received/sent   Final packets on removed link (red, blue)   Findings",
        file=stream,
    )
    for name, report in reports.items():
        try:
            require(isinstance(report, dict) and report["variant"] == name)
            findings = issues(report)
            counts = report["continuity"]
            received, sent = (sum(c[key] for c in counts.values()) for key in ("received", "sent"))
            port = "Ethernet0" if name == "reverse" else "Ethernet4"
            final = report["observations"]["settled"]
            removed_counts = [
                str(len(final[s]["received"][port])) if "received" in final[s] else "unknown"
                for s in recovery.ROUTERS
            ]
            problems = ", ".join(sorted({item.split("/")[-1] for item in findings}))
            print(
                f"{name:<9} {f'{received}/{sent}':<21} {', '.join(removed_counts):<43} {problems or 'none'}",
                file=stream,
            )
            if findings:
                status = max(status, 1)
        except (AttributeError, KeyError, TypeError, ValueError):
            print(f"{name:<9} incomplete or invalid measurements", file=stream)
            status = 2
    return status


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("batch", nargs="?", type=Path, help="Combined JSON from the live runner")
    batch = cli.parse_args().batch
    try:
        reports = (
            json.loads(batch.read_bytes())
            if batch
            else {name: json.loads((CAPTURES / (name + ".json")).read_bytes()) for name in PLANS}
        )
    except (OSError, ValueError):
        cli.error("Could not read the saved measurements")
    return summarize(reports, sys.stdout)


if __name__ == "__main__":
    raise SystemExit(main())
