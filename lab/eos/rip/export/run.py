#!/usr/bin/env python3
"""Active, fixed cEOS RIPv2 static redistribution export trial."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EOS_DIR = Path(__file__).resolve().parents[2]
for path in (ROOT, EOS_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from campaign.run import verify_owned_container  # noqa: E402

from lab.eos.peer import invoke as peer  # noqa: E402
from lab.eos.peer import prepare  # noqa: E402
from lab.eos.rip.invoke import read_table  # noqa: E402
from lab.eos.rip.static_probe import CliAdapter, ProbeError  # noqa: E402

PREFIXES = ("203.0.113.0/24", "198.51.100.128/25")
CONFIG_SHA256 = "de4c4e831f4b74cd3f68fdcaa41e5f6c151b0cb0914cd5a9ad2f8d3a9a85887f"
CONFIG_PATH = Path(__file__).with_name("static-redistribution.cfg")
DEADLINE_SECONDS = 540


class ExportError(RuntimeError):
    pass


def checked_config() -> tuple[list[str], list[str]]:
    try:
        config = CONFIG_PATH.read_text(encoding="utf-8")
    except OSError as exc:
        raise ExportError("fixed_input_unavailable") from exc
    if hashlib.sha256(config.encode()).hexdigest() != CONFIG_SHA256:
        raise ExportError("fixed_input_digest_mismatch")
    raw = [line for line in config.splitlines() if line.strip()]
    return raw, [line for line in raw if line != " no shutdown"]


def worker_source() -> str:
    base = (ROOT / "lab/eos/rip/peer_worker.py").read_text(encoding="utf-8")
    observer = Path(__file__).with_name("peer_worker.py").read_text(encoding="utf-8")
    return (
        "import types\nrip=types.ModuleType('rip')\n"
        + f"exec({base!r},rip.__dict__)\n"
        + "ns={'rip':rip,'__name__':'__main__'}\n"
        + f"exec({observer!r},ns)\n"
    )


def apply(cli: CliAdapter, lines: list[str], deadline: float) -> None:
    cli.command("configure", "global")
    mode = "global"
    for raw in lines:
        line = raw.strip()
        if time.monotonic() >= deadline:
            raise ExportError("deadline_expired")
        if not raw[:1].isspace() and mode != "global":
            cli.command("exit", "global")
            mode = "global"
        if line.startswith("route-map "):
            mode = "route-map"
        elif line.startswith("interface "):
            mode = "interface"
        elif line == "router rip":
            mode = "rip"
        cli.command(line.strip(), mode)
    cli.command("end", "exec")


def enable_routing_when_explicitly_disabled(
    cli: CliAdapter, routing_state: str, deadline: float
) -> None:
    if routing_state != "no ip routing":
        return
    from lab.eos.rip.static_probe import _run_steps

    rows = _run_steps(cli, [("ip routing", "global")], deadline)
    if not rows or rows[0]["status"] != "accepted":
        raise ExportError("ip_routing_setup_failed")


def readback(cli: CliAdapter, expected: list[str]) -> str:
    actual = cli.command("show running-config", "exec")
    from campaign.run import filter_readback

    matched, _ = filter_readback(actual, expected)
    if len(matched) != len(expected) or set(matched) != set(expected):
        raise ExportError("fixed_config_readback_mismatch")
    return actual


def selected_routes(cid: str, report: dict, label: str) -> tuple[dict, dict]:
    routes = read_table(cid)
    result = peer.docker(
        "exec",
        cid,
        "Cli",
        "-p",
        "15",
        "-c",
        "show ip route static | json",
        capture_output=True,
        text=True,
        timeout=10,
    )
    if result.returncode:
        raise ExportError("static_query_failed")
    try:
        static = json.loads(result.stdout)["vrfs"]["default"]["routes"]
    except (KeyError, TypeError, ValueError):
        raise ExportError("static_query_invalid") from None
    if not isinstance(static, dict) or not isinstance(routes, dict):
        raise ExportError("route_table_readback_invalid")
    # The filtered RIB is authoritative for discard routes. Keep a bounded
    # representation of the unfiltered protocol label for diagnostics.
    known = {
        "static",
        "staticDrop",
        "staticDiscard",
        "staticBlackhole",
        "drop",
        "discard",
        "blackhole",
        "connected",
        "RIP",
    }

    def protocol(prefix):
        if prefix not in routes:
            return "absent"
        token = routes[prefix].get("routeType")
        return token if token in known else "other"

    report[label] = [
        {"prefix": p, "route_type": protocol(p), "in_static_table": p in static}
        for p in (*PREFIXES, report["denied_prefix"])
    ]
    return routes, static


def verify_static_routes(routes: dict, static: dict) -> list[str]:
    if not isinstance(routes, dict):
        raise ExportError("route_table_readback_invalid")
    link = routes.get("192.0.2.100/30", {})
    if link.get("routeType") != "connected" or [
        v.get("interface") for v in link.get("vias", [])
    ] != ["Ethernet1"]:
        raise ExportError("transit_not_connected")
    required = (*PREFIXES, "198.18.5.0/24")
    for prefix in required:
        row = routes.get(prefix)
        if (
            not isinstance(row, dict)
            or not isinstance(static.get(prefix), dict)
            or row.get("routeType") in {"connected", "RIP"}
            or not row.get("routeType")
            or row.get("routeType") != static[prefix].get("routeType")
        ):
            raise ExportError("static_route_not_installed")
    return list(required)


def export_collides(config: str) -> bool:
    from campaign.run import _scoped_lines

    targets = {
        "ip route 203.0.113.0/24 Null0",
        "ip route 198.51.100.128/25 Null0",
        "ip route 198.18.5.0/24 Null0",
    }
    for path, _ in _scoped_lines(config.splitlines()):
        root = path[0]
        if root == "interface Ethernet1":
            if len(path) == 1:
                continue
            return True
        if root == "router rip" or root.startswith("route-map RIP-EXPORT"):
            return True
        if root.startswith(("ip prefix-list RIP-EXPORT-24", "ip prefix-list RIP-EXPORT-25")):
            return True
        if root in targets:
            return True
    return False


def result(reader: peer.EventReader, name: str, timeout: int) -> tuple[str, set[str], int]:
    line = reader.line(timeout)
    if line == "ERROR unexpected_live_prefix":
        raise ExportError("unexpected_live_prefix")
    fields = line.split()
    if (
        len(fields) != 5
        or fields[0] != "RESULT"
        or fields[1] != name
        or fields[2] not in {"00", "01", "10", "11"}
    ):
        raise ExportError("invalid_peer_observation")
    poison = set() if fields[3] == "none" else set(fields[3].split(","))
    if not poison.issubset(PREFIXES) or not fields[4].isdigit() or int(fields[4]) > 1000:
        raise ExportError("invalid_peer_observation")
    return fields[2], poison, int(fields[4])


def passed_observations(
    shutdown_mask: str, active_mask: str, withdrawn_mask: str, poisons: set[str]
) -> bool:
    return (
        shutdown_mask == "00"
        and active_mask == "11"
        and withdrawn_mask == "00"
        and set(PREFIXES).issubset(poisons)
    )


def cleanup(cli: CliAdapter, routing_state: str) -> bool:
    try:
        cli.command("configure", "global")
        for command in (
            "no router rip",
            "no ip route 203.0.113.0/24 Null0",
            "no ip route 198.51.100.128/25 Null0",
            "no ip route 198.18.5.0/24 Null0",
            "no route-map RIP-EXPORT",
            "no ip prefix-list RIP-EXPORT-24",
            "no ip prefix-list RIP-EXPORT-25",
            "default interface Ethernet1",
        ):
            cli.command(command, "global")
        if routing_state == "no ip routing":
            cli.command("no ip routing", "global")
        cli.command("end", "exec")
        from lab.eos.rip.static_probe import explicit_ip_routing

        after = cli.command("show running-config", "exec")
        return not export_collides(after) and explicit_ip_routing(after) == routing_state
    except Exception:
        return False


def run(cid: str, evidence_dir: Path) -> int:
    started = time.monotonic()
    deadline = started + DEADLINE_SECONDS
    raw_config, expected = checked_config()
    verify_owned_container(cid)
    prepare.prepare(cid)
    peer.verify_container(cid)
    cli = CliAdapter(cid)
    proc = None
    report = {
        "case_set_id": "eos-rip-static-export-behavior-v1",
        "network_mode": "none",
        "candidate_sha256": CONFIG_SHA256,
        "prefix_order": list(PREFIXES),
        "denied_prefix": "198.18.5.0/24",
        "raw_cli_retained": False,
        "data_forwarding_asserted": False,
        "observation_order": [],
        "stages": [],
    }
    routing_state = "default-unspecified"
    config_touched = False
    try:
        cli.command("terminal length 0", "exec")
        baseline = cli.command("show running-config", "exec")
        from lab.eos.rip.static_probe import explicit_ip_routing

        if export_collides(baseline):
            raise ExportError("preflight_collision")
        routing_state = explicit_ip_routing(baseline)
        config_touched = True
        cli.command("configure", "global")
        enable_routing_when_explicitly_disabled(cli, routing_state, deadline)
        cli.command("end", "exec")
        apply(cli, raw_config, deadline)
        from campaign.run import filter_readback

        _, missing = filter_readback(cli.command("show running-config", "exec"), expected)
        report["missing_candidate_indices"] = [expected.index(x) for x in missing]
        readback(cli, expected)
        report["config_readback_status"] = "matched_exact_scopes"
        report["config_readback_lines"] = expected
        for attempt in range(12):
            try:
                report["installed_static_prefixes"] = verify_static_routes(
                    *selected_routes(cid, report, "initial_route_state")
                )
                break
            except ExportError:
                if attempt == 11:
                    raise
                time.sleep(2)
        code = worker_source()
        proc = subprocess.Popen(
            peer.peer_command(cid, code),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=0,
        )
        reader = peer.EventReader(proc)
        line = reader.line(10)
        if line != "EVENT peer_listener_ready":
            raise ExportError("peer_not_ready")
        peer.control(proc, "WINDOW shutdown 35")
        down_mask, _, down_updates = result(reader, "shutdown", 45)
        report["observation_order"].append("shutdown")
        report["stages"].append(
            {
                "name": "shutdown",
                "live_mask": down_mask,
                "updates": down_updates,
                "denied_prefix_reachable": False,
            }
        )
        if down_mask != "00":
            raise ExportError("rip_shutdown_exported_route")
        cli.command("configure", "global")
        cli.command("router rip", "rip")
        cli.command("no shutdown", "rip")
        cli.command("end", "exec")
        active_config = cli.command("show running-config", "exec")
        from campaign.run import _scoped_lines

        rip_paths = [
            path for path, _ in _scoped_lines(active_config.splitlines()) if path[0] == "router rip"
        ]
        if ("router rip", "no shutdown") not in rip_paths or (
            "router rip",
            "shutdown",
        ) in rip_paths:
            raise ExportError("rip_no_shutdown_readback_mismatch")
        report["explicit_no_shutdown_readback"] = True
        peer.control(proc, "WINDOW active 75")
        live_mask, _, live_updates = result(reader, "active", 85)
        report["observation_order"].append("active")
        report["stages"].append(
            {
                "name": "active",
                "live_mask": live_mask,
                "updates": live_updates,
                "denied_prefix_reachable": False,
            }
        )
        if live_mask != "11":
            raise ExportError("exact_policy_export_mismatch")
        if live_updates < 2:
            raise ExportError("insufficient_live_update_observations")
        cli.command("configure", "global")
        cli.command("no ip route 203.0.113.0/24 Null0", "global")
        cli.command("no ip route 198.51.100.128/25 Null0", "global")
        cli.command("end", "exec")
        peer.control(proc, "WINDOW withdrawn 35")
        withdrawn_mask, poisons, withdrawn_updates = result(reader, "withdrawn", 45)
        report["observation_order"].append("withdrawn")
        report["stages"].append(
            {
                "name": "withdrawn",
                "live_mask": withdrawn_mask,
                "updates": withdrawn_updates,
                "poison_prefixes": sorted(poisons),
                "denied_prefix_reachable": False,
            }
        )
        if not passed_observations(down_mask, live_mask, withdrawn_mask, poisons):
            raise ExportError("route_withdrawal_not_observed")
        routes, static = selected_routes(cid, report, "final_route_state")
        if (
            set(PREFIXES).intersection(routes)
            or set(PREFIXES).intersection(static)
            or report["denied_prefix"] not in static
            or report["denied_prefix"] not in routes
            or routes[report["denied_prefix"]].get("routeType")
            != static[report["denied_prefix"]].get("routeType")
        ):
            raise ExportError("withdrawal_table_mismatch")
        report["denied_prefix_exported"] = False
        report["denied_static_retained"] = True
        final_line = reader.line(5)
        if final_line != "EVENT completed" or proc.wait(timeout=5) != 0:
            raise ExportError("peer_worker_incomplete")
        report.update(
            shutdown_window_seconds=35,
            shutdown_live_mask=down_mask,
            shutdown_updates=down_updates,
            active_window_seconds=75,
            active_live_mask=live_mask,
            active_updates=live_updates,
            withdrawn_window_seconds=35,
            withdrawn_live_mask=withdrawn_mask,
            withdrawn_updates=withdrawn_updates,
            withdrawn_poison_prefixes=sorted(poisons),
            worker_sha256=hashlib.sha256(code.encode()).hexdigest(),
            status="passed",
        )
    except Exception as exc:
        report["status"] = "failed"
        report["failure_category"] = (
            exc.args[0] if isinstance(exc, (ExportError, ProbeError)) else type(exc).__name__
        )
        if proc is not None and proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)
    finally:
        if proc is not None and proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)
        report["cleanup_verified"] = cleanup(cli, routing_state) if config_touched else True
        if not report["cleanup_verified"]:
            report["status"] = (
                "cleanup_mismatch"
                if report.get("status") == "passed"
                else report.get("status", "failed")
            )
        cli.close()
    report["elapsed_seconds"] = round(time.monotonic() - started, 3)
    evidence_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(evidence_dir, 0o700)
    target = evidence_dir / "static-redistribution-export.json"
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2)
        stream.write("\n")
    print("rip_export_status=" + report["status"])
    print("sanitized_rip_export_evidence=" + str(target))
    return 0 if report["status"] == "passed" and report.get("cleanup_verified") else 1


def main() -> int:
    if len(sys.argv) != 3:
        return 2
    try:
        return run(sys.argv[1], Path(sys.argv[2]))
    except Exception as exc:
        print(
            "RIPv2 export trial failed: "
            + (exc.args[0] if isinstance(exc, ExportError) else type(exc).__name__),
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
