"""Static IPv4 BFD over two isolated cEOS Ethernet links."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.c8000v.bfd_path import PLAN, TALLIES, verify
from lab.eos.campaign.run import CampaignCli, CampaignError, StepError, verify_owned_container

LAB = Path(__file__).resolve().parents[2]
MODULES = {
    "rip_peer": LAB / "c8000v/rip_peer.py",
    "bfd_wire": LAB / "c8000v/bfd_wire.py",
    "bfd_path": LAB / "c8000v/bfd_path.py",
    "ethernet": Path(__file__).with_name("ethernet.py"),
}
PRIMARY = "192.0.2.1"
BACKUP = "192.0.2.3"
SINGLE = "198.18.5.0/24"
FLOATING = "198.51.100.0/24"
CONFIG = {
    "interface Ethernet2": (
        "no switchport",
        "ip address 192.0.2.2/29",
        "bfd interval 500 min-rx 500 multiplier 5",
        f"bfd static neighbor {PRIMARY}",
        "no shutdown",
    ),
    "interface Ethernet3": ("no switchport", "ip address 203.0.113.1/24", "no shutdown"),
    "": (
        "ip routing",
        f"ip route {SINGLE} {PRIMARY} track bfd",
        f"ip route {FLOATING} {PRIMARY} track bfd",
        f"ip route {FLOATING} {BACKUP} 200",
    ),
}
STABLE = tuple(name for name, (_, _, stable) in PLAN.items() if stable)
FAILURES = {
    "socket-error",
    "wrong-guest",
    "wrong-private-link",
    "arp-timeout",
    "control-envelope",
    "control-payload",
    "unexpected-control-state",
    "session-mismatch",
    "gateway-changed",
    "control-port",
    "echo-sender",
    "unexpected-return",
    "unexpected-egress",
    "unexpected-next-hop",
    "local-expiry",
    "incomplete-path-series",
    "inconsistent-path-counts",
    "inconsistent-return-counts",
    "lost-connected-control",
    "missing-primary-path",
    "missing-backup-or-withdrawal",
    "missing-router-down",
}


def plan(mode):
    if mode == "bfd-static":
        return CONFIG
    if mode == "bfd-auto":
        port = "interface Ethernet2"
        return {
            **CONFIG,
            port: tuple(
                line for line in CONFIG[port] if not line.startswith("bfd static neighbor ")
            ),
        }
    if mode == "bfd-distance":
        return {
            **CONFIG,
            "": tuple(line.replace(" track bfd", " 25 track bfd") for line in CONFIG[""]),
        }
    raise CampaignError("unexpected experiment")


def commands(mode="bfd-static"):
    for parent, lines in plan(mode).items():
        if parent:
            yield "interface", parent
        for line in lines:
            yield "interface" if parent else "global", line
        if parent:
            yield "global", "exit"


def planned_route(value, mode):
    """Recognize the alternate track/distance order only on the two fixed lab routes."""
    if mode == "bfd-distance" and value in {
        f"ip route {prefix} {PRIMARY} track bfd 25" for prefix in (SINGLE, FLOATING)
    }:
        return value.replace(" track bfd 25", " 25 track bfd")
    return value


def project(raw, mode="bfd-static"):
    """Retain the guest spelling. Count lines outside the fixed plan."""
    config = plan(mode)
    parent = ""
    selected = []
    other = 0
    for row in raw.splitlines():
        value = row.strip()
        if not value:
            continue
        if not row[0].isspace():
            parent = value if value in config else ""
            if parent or planned_route(value, mode) in config[""]:
                selected.append(value)
            elif value.startswith("ip route "):
                # Only the plan's tokens and known option names may reach the private log.
                allowed = {
                    "ip",
                    "route",
                    SINGLE,
                    FLOATING,
                    PRIMARY,
                    BACKUP,
                    "25",
                    "200",
                    "metric",
                    "distance",
                    "track",
                    "bfd",
                    "1",
                }
                print(
                    "Unclassified route",
                    [t if t in allowed else "other" for t in value.split()[:12]],
                    flush=True,
                )
                other += 1
        elif parent:
            if value in config[parent]:
                selected.append("   " + value)
            else:
                other += 1
    return {"lines": selected, "unexpected": other}


def routes(raw):
    """Inspect the whole IPv4 table, including any second path or unexpected distance."""
    observed = {SINGLE: [], FLOATING: []}
    current = None
    connected = set()
    header = ""
    for row in raw.splitlines():
        if prefix := re.search(r"\b(?:\d+\.){3}\d+/\d+\b", row):
            current = prefix[0] if prefix[0] in observed else None
            header = ""
            if current is not None:
                observed[current].append("unknown")
            if re.match(r"^\s*C\s+", row):
                connected.add(prefix[0])
        if current is None:
            continue
        if "via " not in row:
            header += " " + row.strip()
            continue
        entry = observed[current]
        value = "other"
        # EOS may wrap the next hop onto a continuation line.
        path = " ".join((header + " " + row).split())
        header = ""
        if m := re.fullmatch(
            r"S\s+"
            + re.escape(current)
            + r"\s+\[(1|25|200)/0\]\s+via (192\.0\.2\.[13]),\s+(?:Ethernet|Et)2",
            path,
        ):
            value = m[2] + "/" + m[1]
        if entry[-1] == "unknown":
            entry[-1] = value
        else:
            entry.append(value)
    return {"connected": {"192.0.2.0/29", "203.0.113.0/24"} <= connected, "static": observed}


def neighbors(raw):
    states = []
    for line in raw.splitlines():
        if re.match(r"^\s*192\.0\.2\.1\s+", line):
            tail = line.split()[-1].lower()
            states.append(tail if tail in ("up", "down", "init") else "other")
    return states


def worker_source():
    # Keep imports relative, avoid the command-line length limit, and leave no guest files.
    prelude = """import sys, types
pkg = types.ModuleType("lab_bfd")
pkg.__path__ = []
sys.modules[pkg.__name__] = pkg
def load(name, source):
    module = types.ModuleType("lab_bfd." + name)
    module.__package__ = "lab_bfd"
    sys.modules[module.__name__] = module
    exec(compile(source, name + ".py", "exec"), module.__dict__)
"""
    modules = "".join(f"load({name!r}, {path.read_bytes()!r})\n" for name, path in MODULES.items())
    return (prelude + modules + 'sys.modules["lab_bfd.ethernet"].measure()\n').encode("ascii")


def bounded(result):
    if not isinstance(result, dict) or set(result) != {"status", "series"}:
        raise CampaignError("missing packet observations")
    series = result["series"]
    if (
        result["status"] not in FAILURES | {"passed"}
        or not isinstance(series, dict)
        or list(series) != list(PLAN)[: len(series)]
        or any(
            not isinstance(row, dict)
            or set(row) != set(TALLIES)
            or any(type(v) is not int or not 0 <= v <= 4096 for v in row.values())
            for row in series.values()
        )
    ):
        raise CampaignError("unrecognized packet result")
    return result


def sample(cli, mode):
    return {
        "config": project(cli.command("show running-config", "exec", retries=0), mode),
        "neighbors": neighbors(cli.command("show bfd peers", "exec", retries=0)),
        "rib": routes(cli.command("show ip route", "exec", retries=0)),
    }


def measure(cli, cid, source, report):
    verify_owned_container(cid)
    with subprocess.Popen(
        ["docker", "exec", "-i", cid, "python3", "-"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as child:
        try:
            child.stdin.write(source)
            child.stdin.close()
            for name in PLAN:
                raw = child.stdout.readline(16385)
                if raw != f"phase {name}\n".encode():
                    break
                report["started"].append(name)
                if name in STABLE:
                    time.sleep(3)
                    first = sample(cli, report["mode"])
                    time.sleep(2)
                    report["states"][name] = [first, sample(cli, report["mode"])]
            else:
                raw = child.stdout.readline(16385)
            if child.wait(timeout=8) != 0 or not raw or len(raw) > 16384 or child.stdout.read(1):
                raise CampaignError("incomplete peer output")
            report["packets"] = bounded(json.loads(raw))
        finally:
            if child.poll() is None:
                child.kill()


def validate(report):
    mode = report.get("mode", "bfd-static")
    config = plan(mode)
    if report.get("worker_sha256") != hashlib.sha256(worker_source()).hexdigest():
        raise CampaignError("different packet engine")
    if report["started"] != list(PLAN) or list(report["states"]) != list(STABLE):
        raise CampaignError("missing phase")
    if report["accepted"] != [line for _, line in commands(mode)] or "rejected" in report:
        raise CampaignError("incomplete configuration")
    packets = bounded(report["packets"])
    if packets["status"] != "passed":
        raise CampaignError("failed packet check")
    verify(packets["series"])
    if not packets["series"]["withdrawn"]["expired"]:
        raise CampaignError("missing remote expiry diagnostic")
    expected = {
        (parent, line)
        for parent, commands_ in config.items()
        for line in commands_
        if line != "no shutdown"
    }
    initial = report["initial"]["config"]
    lines = initial["lines"]
    if project("\n".join(lines), mode) != initial or initial["unexpected"]:
        raise CampaignError("unexpected initial configuration")
    # Identity includes the physical parent. Counting lines alone could match
    # two copies of no switchport under one port while leaving the other empty.
    parents = []
    selected = []
    parent = ""
    for line in lines:
        if line.startswith("interface "):
            parents.append(line)
            parent = line
        elif line.startswith("   "):
            selected.append((parent, line.strip()))
        else:
            parent = ""
            selected.append((parent, planned_route(line, mode)))
    if (
        sorted(parents) != sorted(p for p in config if p)
        or len(selected) != len(expected)
        or set(selected) != expected
    ):
        raise CampaignError("initial scope mismatch")
    for name, reads in report["states"].items():
        if len(reads) != 2 or reads[0] != reads[1]:
            raise CampaignError("unstable readback")
        state = reads[0]
        if state["config"] != initial:
            raise CampaignError("running configuration mismatch")
        up = PLAN[name][2] == "up"
        main = [PRIMARY + ("/25" if mode == "bfd-distance" else "/1")]
        if (
            state["rib"]["connected"] is not True
            or state["neighbors"] != [PLAN[name][2]]
            or state["rib"]
            != {
                "connected": True,
                "static": {SINGLE: main if up else [], FLOATING: main if up else [BACKUP + "/200"]},
            }
        ):
            raise CampaignError("control-plane mismatch")


def run(cid, output, experiment):
    plan(experiment)
    if not re.fullmatch(r"[0-9a-f]{64}", cid) or output.exists():
        raise ValueError("expected immutable guest ID and new report path")
    verify_owned_container(cid)
    source = worker_source()
    report = {
        "mode": experiment,
        "worker_sha256": hashlib.sha256(source).hexdigest(),
        "accepted": [],
        "started": [],
        "states": {},
        "complete": False,
    }
    cli = CampaignCli(cid, time.monotonic() + 440)
    try:
        cli.command("terminal length 0", "exec")
        original = project(cli.command("show running-config", "exec"))
        if original["unexpected"] or any(
            not line.startswith("interface ") for line in original["lines"]
        ):
            raise CampaignError("preflight conflict")
        cli.command("configure", "global")
        try:
            for mode, line in commands(experiment):
                try:
                    cli.command(line, mode)
                except StepError as exc:
                    report["rejected"] = [line, exc.category, exc.reason]
                    raise
                report["accepted"].append(line)
        finally:
            cli.command("end", "exec")
        time.sleep(6)
        report["initial"] = sample(cli, experiment)
        measure(cli, cid, source, report)
        validate(report)
        report["complete"] = True
    finally:
        cli.close()
        with output.open("x", encoding="ascii") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(2)
    run(sys.argv[1], Path(sys.argv[2]), sys.argv[3])
