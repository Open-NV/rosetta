"""Observe a fixed prefix boundary with one synthetic peer in a private cEOS namespace."""

from __future__ import annotations

import datetime as dt
import json
import re
import subprocess
import sys
import time
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.cli_session import CliPty
from lab.eos.limits.worker import PREFIXES, STEPS
from lab.eos.peer import invoke as peer
from lab.eos.peer.prepare import prepare

HOST = "ROSETTA-EOS-BGP"
MODES = {
    "limit-hard": "3",
    "limit-count": "3 warning-limit 2",
    "limit-percent": "3 warning-limit 50 percent",
    "limit-warning": "3 warning-only",
    "limit-combined": "3 warning-limit 2 warning-only",
    "limit-unlimited": "0",
}


def limit_line(mode):
    return f"neighbor {peer.PEER_IP} maximum-routes {MODES[mode]}"


def scoped_bgp(running, mode):
    """Keep exact BGP lines with their actual CLI hierarchy in device order."""
    wanted = {
        "router bgp 64512",
        "   router-id 192.0.2.101",
        "   neighbor 192.0.2.102 remote-as 64513",
        "   " + limit_line(mode),
        "   address-family ipv4",
        "      neighbor 192.0.2.102 activate",
        "      network 198.51.100.0/24",
    }
    seen = []
    inside = False
    family = False
    for raw in running.splitlines():
        line = raw.rstrip()
        if not line.strip() or line.strip().startswith("!"):
            continue
        if line.lstrip().startswith("router bgp ") and line != "router bgp 64512":
            raise peer.CheckError("unexpected BGP process")
        if not line[0].isspace():
            inside = line.startswith("router bgp ")
            family = False
        if not inside:
            continue
        if line not in wanted or line in seen:
            raise peer.CheckError("unexpected, misplaced or duplicate BGP command")
        if line.startswith("      ") and not family:
            raise peer.CheckError("missing IPv4 address family")
        if not line.startswith("      "):
            family = line == "   address-family ipv4"
        seen.append(line)
    if set(seen) != wanted:
        raise peer.CheckError("incomplete scoped BGP block")
    return "\n".join(seen) + "\n"


def configure(cid, root, mode):
    plan = [
        ("configure", "global"),
        ("router bgp 64512", "bgp"),
        (limit_line(mode), "bgp"),
        ("end", "exec"),
    ]
    session = CliPty(cid)
    try:
        prompt, _ = session.wait_prompt(timeout=90)
        if prompt != HOST + "#":
            raise peer.CheckError("expected the verified routing baseline")
        session.command("terminal length 0", "exec", HOST)
        for line, level in plan:
            session.command(line, level, HOST)
        raw = session.command("show running-config", "exec", HOST)
        observed = scoped_bgp(raw, mode)
        (root / "limit-commands.txt").write_text(
            "".join(line + "\n" for line, _ in plan), encoding="ascii"
        )
        (root / "observed.cfg").write_text(observed, encoding="ascii")
    finally:
        session.close()


def selected(output):
    """An empty or malformed table is never evidence of route removal."""
    if (
        not peer.valid_eos_response(output, peer.EOS_PREFIX)
        or len(re.findall(r"(?im)^\s*bgp routing table information for vrf\s+\S+", output)) != 1
        or not re.search(r"(?im)^\s*bgp routing table information for vrf default(?:\s|$)", output)
    ):
        raise peer.CheckError("no default IPv4 table")
    sentinel = peer.best_route_rows(output, peer.EOS_PREFIX)
    if (
        len(sentinel) != 1
        or output.count(peer.EOS_PREFIX) != 1
        or not re.match(r"^\*\s*>\s+198\.51\.100\.0/24\s+-\s+", sentinel[0])
    ):
        raise peer.CheckError("missing local control route")
    active = []
    for line in output.splitlines():
        fields = line.split()
        if "203.0.113." not in line:
            continue
        values = [field for field in fields if field in PREFIXES]
        if len(values) != 1:
            raise peer.CheckError("unrecognized synthetic prefix")
        prefix = values[0]
        i = fields.index(prefix)
        if (
            prefix in active
            or "".join(fields[:i]) != "*>"
            or line.count("203.0.113.") != 1
            or fields[i + 1 : i + 2] != [peer.PEER_IP]
            or fields[-2:] != ["64513", "i"]
        ):
            raise peer.CheckError("ambiguous peer path")
        active.append(prefix)
    return tuple(sorted(active, key=PREFIXES.index))


def stable(query, allowed, timeout=13):
    previous = None
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        current = selected(query())
        if current in allowed and current == previous:
            return list(current)
        previous = current
        time.sleep(0.5)
    raise peer.CheckError("peer table did not reach expected state")


def worker_source():
    path = Path(__file__).resolve()
    codec = (path.parents[1] / "peer/peer_worker.py").read_text()
    codec, separator, _ = codec.partition('\nif __name__ == "__main__":')
    if not separator:
        raise peer.CheckError("missing codec entry point")
    return (
        codec
        + "\nfrom types import SimpleNamespace\ncodec=SimpleNamespace(**globals())\n"
        + path.with_name("worker.py").read_text()
        + "\nexercise(codec)\n"
    )


def event(reader, *allowed, timeout=12):
    line = reader.line(timeout)
    if line not in {"EVENT " + label for label in allowed}:
        raise peer.CheckError("unexpected synthetic peer event")
    return line[6:]


def peer_log_counts(output):
    """Return only the event codes and counts from this synthetic BGP peer."""
    counts = {}
    for line in output.splitlines():
        event = re.search(r"%(BGP[A-Z0-9_]{0,24}-[0-7]-[A-Z0-9_]{1,56}):\s*(.*)", line)
        if not event or not re.search(r"(?<![0-9.])192\.0\.2\.102(?![0-9.])", event[2]):
            continue
        if re.search(r"max(?:imum)?[\s_-]*(?:prefix|route)|threshold|limit", event[0], re.I):
            code = event[1]
            counts[code] = counts.get(code, 0) + 1
    return counts


def log_sample(cid):
    """A missing line in a buffered log cannot establish that no warning was sent."""
    try:
        result = peer.docker(
            "exec",
            cid,
            "Cli",
            "-p",
            "15",
            "-c",
            "show logging",
            capture_output=True,
            text=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return None
    if result.returncode or not result.stdout.strip() or "invalid input" in result.stdout.lower():
        return None
    return peer_log_counts(result.stdout)


def observe(mode, query, reader, send, results, sample=None):
    """Use one connection from the first accepted route until Cease or the last withdrawal."""
    event(reader, "peer_listener_ready")
    event(reader, "bgp_established", timeout=50)
    event(reader, "control_prefix", timeout=40)
    results["control_prefix_received"] = True
    table = results["selected"] = {}
    table["baseline"] = stable(query, {()})
    if sample:
        results["peer_log_samples"] = {"baseline": sample()}
    for label, index in STEPS:
        send(label)
        event(reader, label)
        if label != "excess":
            table[label] = stable(query, {PREFIXES[: index + 1]})
            if sample:
                results["peer_log_samples"][label] = sample()
    signal = event(reader, "maximum_cease", "generic_cease", "no_cease_in_window", timeout=18)
    results["signal"] = signal
    if sample:
        results["peer_log_samples"]["excess"] = sample()
    if signal != "no_cease_in_window":
        table["excess"] = stable(query, {()})
    else:
        table["excess"] = stable(query, {PREFIXES[:3], PREFIXES})
        for label, possibilities in [
            ("remove_one", {(PREFIXES[0], PREFIXES[2]), (PREFIXES[0], PREFIXES[2], PREFIXES[3])}),
            ("drain", {()}),
            ("retry", {(PREFIXES[3],)}),
            ("empty", {()}),
        ]:
            send(label)
            event(reader, label)
            table[label] = stable(query, possibilities)
        send("finish")
    event(reader, "completed")
    if mode in {"limit-hard", "limit-count", "limit-percent"}:
        return signal == "maximum_cease"
    if signal != "no_cease_in_window":
        return False
    expected = PREFIXES if mode == "limit-unlimited" else PREFIXES[:3]
    return tuple(table["excess"]) == expected and tuple(table["remove_one"]) == tuple(
        x for x in expected if x != PREFIXES[1]
    )


def run(cid, root, mode):
    path = root / "exchange.json"
    if mode not in MODES or path.exists() or not root.is_dir():
        raise peer.CheckError("use a new limits capture directory and a fixed mode")
    report = {
        "mode": mode,
        "scope": "isolated-ipv4-ebgp",
        "network": "none",
        "namespace": "rosetta-peer",
        "max_command": limit_line(mode),
        "result": "incomplete",
        "stage": "namespace",
        "forwarding_tested": False,
        "warning_timing_verified": False,
        "persistence_tested": False,
    }
    proc = None
    try:
        prepare(cid)
        peer.verify_container(cid)
        report["stage"] = "configuration"
        configure(cid, root, mode)
        report["stage"] = "exchange"
        proc = subprocess.Popen(
            peer.peer_command(cid, worker_source()),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=0,
        )
        passed = observe(
            mode,
            lambda: peer.eos_query(cid, peer.EOS_PREFIX),
            peer.EventReader(proc),
            lambda cmd: peer.control(proc, cmd),
            report,
            lambda: log_sample(cid),
        )
        if proc.wait(timeout=7) != 0:
            raise peer.CheckError("peer failed to finish")
        report["stage"] = "finished"
        report["result"] = "matched" if passed else "different"
        return 0 if passed else 1
    finally:
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=3)
        report["captured_utc"] = dt.datetime.now(dt.timezone.utc).isoformat()
        with path.open("x", encoding="ascii") as output:
            json.dump(report, output, indent=2)
            output.write("\n")
        path.chmod(0o600)


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[3] not in MODES:
        raise SystemExit(2)
    raise SystemExit(run(sys.argv[1], Path(sys.argv[2]), sys.argv[3]))
