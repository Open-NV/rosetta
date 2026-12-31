#!/usr/bin/env python3
"""Run and capture only the isolated IPv6 unicast peer qualification."""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

EOS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EOS_DIR.parents[1]))

from lab.eos.cli_session import CliPty  # noqa: E402
from lab.eos.ipv6.prepare import SetupError, check_identity, pinned_address_ready  # noqa: E402
from lab.eos.ipv6.session import (  # noqa: E402
    ALLOWED_IN,
    ALLOWED_OUT,
    DENIED_IN,
    DENIED_OUT,
    HOSTNAME,
    PEER_IP,
    WITHDRAW_STEPS,
)
from lab.eos.peer import invoke as peer  # noqa: E402

PREFIXES = (ALLOWED_IN, DENIED_IN, ALLOWED_OUT, DENIED_OUT)
CHECK_EVENTS = {
    "peer_listener_ready",
    "ipv6_unicast_established",
    "peer_prefixes_sent",
    "export_policy_verified",
    "withdraw_sent",
    "export_retained_before_removal",
    "export_withdrawal_verified",
    "completed",
}


def verify_namespace(cid: str) -> list[str]:
    check_identity(cid)
    namespace = peer.docker("exec", cid, "ip", "netns", "list", capture_output=True, text=True)
    if namespace.returncode or not any(
        line.split() and line.split()[0] == "rosetta-peer" for line in namespace.stdout.splitlines()
    ):
        raise peer.CheckError("dedicated peer namespace unavailable")
    addr = peer.docker(
        "exec",
        cid,
        "ip",
        "-n",
        "rosetta-peer",
        "-6",
        "-o",
        "addr",
        "show",
        "dev",
        "labdata0",
        capture_output=True,
        text=True,
    )
    if addr.returncode or not pinned_address_ready(addr.stdout):
        raise peer.CheckError("IPv6 peer endpoint unavailable at its pinned address")
    check = (
        "import socket; s=socket.socket(socket.AF_INET6); "
        "s.bind(('2001:db8:1::2', 0)); s.close(); print('peer-address-ok')"
    )
    for launcher in (
        ["ip", "netns", "exec", "rosetta-peer"],
        ["nsenter", "--net=/run/netns/rosetta-peer", "--"],
    ):
        result = peer.docker(
            "exec",
            cid,
            *launcher,
            "python3",
            "-c",
            check,
            capture_output=True,
            text=True,
            timeout=10,
        )
        if not result.returncode and result.stdout.strip() == "peer-address-ok":
            return launcher
    raise peer.CheckError("could not bind the isolated IPv6 peer address")


def snapshot(output: str) -> dict[str, dict[str, bool]]:
    """Require a live default-VRF BGP table and reduce it to synthetic route facts."""
    if (
        not peer.valid_eos_response(output, ALLOWED_IN)
        or "BGP routing table information for VRF default" not in output
        or "Network" not in output
        or "Next Hop" not in output
    ):
        raise peer.CheckError("IPv6 BGP table query did not return the expected live table")
    result = {}
    for prefix in PREFIXES:
        rows = peer.best_route_rows(output, prefix)
        present = any(prefix in line.split() for line in output.splitlines())
        via_peer = False
        for row in rows:
            fields = row.split()
            index = fields.index(prefix)
            if index + 1 < len(fields) and fields[index + 1] == PEER_IP:
                via_peer = True
        result[prefix] = {"present": present, "selected": bool(rows), "via_pinned_peer": via_peer}
    return result


def expected_snapshot(stage: str) -> dict[str, dict[str, bool]]:
    if stage not in {"initial", "after_peer_withdrawal", "after_eos_withdrawal"}:
        raise ValueError("unknown IPv6 qualification stage")
    selected = {DENIED_OUT}
    if stage != "after_eos_withdrawal":
        selected.add(ALLOWED_OUT)
    if stage == "initial":
        selected.add(ALLOWED_IN)
    return {
        prefix: {
            "present": prefix in selected,
            "selected": prefix in selected,
            "via_pinned_peer": stage == "initial" and prefix == ALLOWED_IN,
        }
        for prefix in PREFIXES
    }


def query(cid: str) -> dict:
    result = peer.docker(
        "exec",
        cid,
        "Cli",
        "-p",
        "15",
        "-c",
        "show ipv6 bgp",
        capture_output=True,
        text=True,
        timeout=12,
    )
    if result.returncode:
        raise peer.CheckError("targeted EOS IPv6 BGP table query failed")
    return snapshot(result.stdout)


def poll(cid: str, stage: str) -> dict:
    deadline = time.monotonic() + 22
    required = expected_snapshot(stage)
    while time.monotonic() < deadline:
        actual = query(cid)
        if actual == required:
            return actual
        time.sleep(1)
    raise peer.CheckError("EOS IPv6 BGP route facts did not match stage " + stage)


def checked_prompt(cli, timeout):
    """Pin the configuration identity even if a restart changes the displayed prompt."""
    prompt, _ = cli.wait_prompt(timeout=timeout)
    if not re.fullmatch(r"[A-Za-z0-9_.:-]+#", prompt):
        raise peer.CheckError("Expected privileged EXEC on the isolated switch")
    name = prompt[:-1]
    cli.command("terminal length 0", "exec", name)
    running = cli.command("show running-config", "exec", name)
    configured = [line for line in running.splitlines() if line.startswith("hostname ")]
    if configured != ["hostname " + HOSTNAME]:
        raise peer.CheckError("Expected the configured IPv6 lab hostname")
    return name


def withdraw_export(
    cid: str, capture_dir: Path, proc: subprocess.Popen[bytes], events: peer.EventReader
) -> None:
    check_identity(cid)
    cli = CliPty(cid)
    try:
        name = checked_prompt(cli, timeout=10)
        for command, mode in WITHDRAW_STEPS:
            if command == "no network " + ALLOWED_OUT:
                peer.control(proc, "CHECK_PRE_REMOVAL")
                peer.next_event(events, "export_retained_before_removal", 10)
            cli.command(command, mode, name)
        output = cli.command("show running-config", "exec", name)
        lines = {line.strip() for line in output.splitlines()}
        if "network " + ALLOWED_OUT in lines or "network " + DENIED_OUT not in lines:
            raise peer.CheckError("IPv6 network withdrawal configuration did not match")
        path = capture_dir / "withdraw-candidate.txt"
        path.write_text("\n".join(command for command, _ in WITHDRAW_STEPS) + "\n")
        path.chmod(0o600)
    finally:
        cli.close()


def source() -> str:
    base = (EOS_DIR / "peer" / "peer_worker.py").read_text(encoding="utf-8")
    return (
        base.split('\nif __name__ == "__main__":', 1)[0]
        + "\n"
        + Path(__file__).with_name("peer_worker.py").read_text(encoding="utf-8")
    )


def make_report(snapshots: dict, schema_version: int = 2) -> dict:
    if snapshots != {
        stage: expected_snapshot(stage)
        for stage in ("initial", "after_peer_withdrawal", "after_eos_withdrawal")
    }:
        raise ValueError("IPv6 snapshots failed qualification")
    if type(schema_version) is not int or schema_version not in (1, 2):
        raise ValueError("unsupported IPv6 report schema")
    report = {
        "schema_version": schema_version,
        "captured_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "container_network_mode": "none",
        "peer_namespace": "rosetta-peer",
        "eos_endpoint": "2001:db8:1::1",
        "peer_endpoint": PEER_IP,
        "eos_as": 64512,
        "peer_as": 64513,
        "afi": 2,
        "safi": 1,
        "vrf": "default",
        "checks": {
            "ipv6_unicast_capability_negotiated": True,
            "peer_mp_reach_announced": [ALLOWED_IN, DENIED_IN],
            "peer_mp_unreach_withdrew": [ALLOWED_IN, DENIED_IN],
            "eos_mp_reach_exact_ever_announced": [ALLOWED_OUT],
            "eos_mp_unreach_allowed_observed": [ALLOWED_OUT],
            "eos_export_set_after_withdrawal": [],
        },
        "observed_bgp_table": snapshots,
        "raw_cli_output_retained": False,
    }
    if schema_version == 2:
        report["checks"].update(
            {
                "eos_export_exact_set_before_network_removal": [ALLOWED_OUT],
                "eos_mp_unreach_exact_observed_after_checkpoint": [ALLOWED_OUT],
                "no_eos_prefix_withdrawal_before_checkpoint": True,
            }
        )
    return report


def run(cid: str, capture_dir: Path, *, measure=None) -> None:
    launcher = verify_namespace(cid)
    original_events = peer.WORKER_EVENTS
    peer.WORKER_EVENTS = CHECK_EVENTS
    proc = subprocess.Popen(
        ["docker", "exec", "-i", cid, *launcher, "python3", "-c", source()],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        bufsize=0,
    )
    try:
        events = peer.EventReader(proc)
        peer.next_event(events, "peer_listener_ready", 10)
        peer.next_event(events, "ipv6_unicast_established", 55)
        peer.next_event(events, "peer_prefixes_sent", 5)
        initial = poll(cid, "initial")
        peer.control(proc, "CHECK_EXPORT")
        peer.next_event(events, "export_policy_verified", 15)
        if measure is not None:
            measure(True)
        peer.control(proc, "WITHDRAW_INBOUND")
        peer.next_event(events, "withdraw_sent", 5)
        after_peer = poll(cid, "after_peer_withdrawal")
        if measure is not None:
            measure(False)
        withdraw_export(cid, capture_dir, proc, events)
        after_eos = poll(cid, "after_eos_withdrawal")
        peer.control(proc, "CHECK_OUTBOUND_WITHDRAWAL")
        peer.next_event(events, "export_withdrawal_verified", 25)
        peer.control(proc, "FINISH")
        peer.next_event(events, "completed", 5)
        if proc.wait(timeout=5):
            raise peer.CheckError("IPv6 peer did not exit cleanly")
        report = make_report(
            {
                "initial": initial,
                "after_peer_withdrawal": after_peer,
                "after_eos_withdrawal": after_eos,
            }
        )
        path = capture_dir / "readback.json"
        temporary = path.with_suffix(".json.part")
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")
        temporary.replace(path)
        print("IPv6 capability, bidirectional prefix policy and MP_UNREACH withdrawal verified.")
    finally:
        peer.WORKER_EVENTS = original_events
        try:
            peer.control(proc, "ABORT")
        except (OSError, peer.CheckError):
            pass
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=3)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("Usage: invoke.py OWNED_CONTAINER_ID CAPTURE_DIR")
    try:
        run(sys.argv[1], Path(sys.argv[2]))
    except (SetupError, peer.CheckError, OSError, RuntimeError, subprocess.SubprocessError) as exc:
        detail = str(exc) if isinstance(exc, (SetupError, peer.CheckError)) else type(exc).__name__
        print("EOS IPv6 BGP qualification failed: " + detail, file=sys.stderr)
        raise SystemExit(1)
