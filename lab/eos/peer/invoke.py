#!/usr/bin/env python3
"""Orchestrate a peer in its own netns and query EOS in the original netns."""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import select
import subprocess
import sys
import time
from pathlib import Path

LAB_NAME = "opennv-rosetta-lab"
OWNER = "lab-eos"
EOS_IP = "192.0.2.101"
PEER_IP = "192.0.2.102"
LOCAL_PREFIX = "203.0.113.0/24"
EOS_PREFIX = "198.51.100.0/24"
WORKER_EVENTS = {
    "peer_listener_ready",
    "bgp_established",
    "peer_prefix_sent",
    "eos_prefix_received",
    "withdraw_sent",
    "completed",
}


class CheckError(RuntimeError):
    pass


def docker(*args: str, timeout: int = 12, **kwargs):
    return subprocess.run(["docker", *args], check=False, timeout=timeout, **kwargs)


def verify_container(cid: str) -> None:
    result = docker(
        "inspect",
        "--format",
        '{{.Name}}|{{.HostConfig.NetworkMode}}|{{ index .Config.Labels "opennv.rosetta.owner" }}',
        cid,
        capture_output=True,
        text=True,
    )
    if result.returncode or result.stdout.strip() != f"/{LAB_NAME}|none|{OWNER}":
        raise CheckError("refusing a container without the exact lab owner/name/network boundary")
    namespace = docker("exec", cid, "ip", "netns", "list", capture_output=True, text=True)
    if namespace.returncode or not any(
        line.split()[0] == "rosetta-peer" for line in namespace.stdout.splitlines() if line.split()
    ):
        raise CheckError("the dedicated rosetta-peer namespace is unavailable")
    address = docker(
        "exec",
        cid,
        "ip",
        "-n",
        "rosetta-peer",
        "-o",
        "addr",
        "show",
        "dev",
        "labdata0",
        capture_output=True,
        text=True,
    )
    link = docker(
        "exec",
        cid,
        "ip",
        "-n",
        "rosetta-peer",
        "-o",
        "link",
        "show",
        "dev",
        "labdata0",
        capture_output=True,
        text=True,
    )
    if (
        address.returncode
        or "192.0.2.102/30" not in address.stdout
        or link.returncode
        or "UP" not in link.stdout
    ):
        raise CheckError("the isolated labdata0 peer endpoint is not up at its pinned address")


def best_route_rows(output: str, prefix: str) -> list[str]:
    rows = []
    for line in output.splitlines():
        fields = line.split()
        if prefix not in fields:
            continue
        prefix_index = fields.index(prefix)
        status = "".join(fields[:prefix_index])
        if "*" in status and ">" in status:
            rows.append(line.strip())
    return rows


def peer_best_row(output: str) -> str | None:
    for row in best_route_rows(output, LOCAL_PREFIX):
        fields = row.split()
        index = fields.index(LOCAL_PREFIX)
        if index + 1 < len(fields) and fields[index + 1] == PEER_IP:
            return row
    return detailed_best_readback(output, LOCAL_PREFIX, PEER_IP)


def _affirmative_best_line(line: str) -> bool:
    lowered = line.lower()
    if not re.search(r"\bbest\b", lowered):
        return False
    if re.search(r"\b(?:not|no)\b.*\bbest\b", lowered):
        return False
    return bool(re.match(r"^\s*best\b", lowered)) or bool(
        re.search(r"\bvalid\b.*\bbest\b", lowered)
    )


def detailed_best_readback(output: str, prefix: str, next_hop: str | None = None) -> str | None:
    header = f"BGP routing table entry for {prefix}"
    lines = output.splitlines()
    index = 0
    while index < len(lines):
        if header.lower() not in lines[index].lower():
            index += 1
            continue
        block = [lines[index].strip()]
        index += 1
        while index < len(lines) and "BGP routing table entry for " not in lines[index]:
            block.append(lines[index].strip())
            index += 1
        best_line = next((line for line in block if _affirmative_best_line(line)), None)
        if next_hop is None and best_line is not None:
            return "\n".join((block[0], best_line))
        hop_indices = [i for i, line in enumerate(block) if next_hop and next_hop in line.split()]
        for hop_index in hop_indices:
            hop_line = block[hop_index]
            # Arista details group a next-hop line and its path attributes together.
            # Stop at the next path's "from" line so a different path's best marker
            # cannot be combined with this next hop.
            next_path = next(
                (
                    i
                    for i in range(hop_index + 1, len(block))
                    if " from " in f" {block[i].lower()} "
                    and any(
                        re.fullmatch(r"\d{1,3}(?:\.\d{1,3}){3}", token)
                        for token in block[i].split()
                    )
                ),
                len(block),
            )
            path_best = next(
                (line for line in block[hop_index:next_path] if _affirmative_best_line(line)),
                None,
            )
            if path_best is None:
                continue
            selected = [block[0]]
            selected.append(hop_line)
            selected.append(path_best)
            return "\n".join(selected)
    return None


def selected_route_readback(output: str, prefix: str) -> str | None:
    rows = best_route_rows(output, prefix)
    if rows:
        return rows[0]
    return detailed_best_readback(output, prefix)


def eos_query(cid: str, prefix: str) -> str:
    result = docker(
        "exec",
        cid,
        "Cli",
        "-p",
        "15",
        "-c",
        "show ip bgp",
        capture_output=True,
        text=True,
        timeout=12,
    )
    if result.returncode:
        raise CheckError("targeted EOS BGP table query failed")
    if not valid_eos_response(result.stdout, prefix):
        raise CheckError("targeted EOS BGP query did not return a valid table response")
    return result.stdout


def confirmed_withdrawal(output: str) -> bool:
    # A blank result, CLI error or a lost local BGP process must not masquerade
    # as a withdrawal. Confirm the other synthetic network in the same table.
    return (
        valid_eos_response(output, EOS_PREFIX)
        and bool(selected_route_readback(output, EOS_PREFIX))
        and not any(LOCAL_PREFIX in line.split() for line in output.splitlines())
    )


def valid_eos_response(output: str, prefix: str) -> bool:
    lowered = output.lower()
    if any(
        token in lowered
        for token in ("invalid command", "invalid input", "unknown command", "error:")
    ):
        return False
    return (
        "bgp routing table information for vrf default" in lowered
        or f"bgp routing table entry for {prefix}" in lowered
        or f"no bgp route for {prefix}" in lowered
    )


def peer_command(cid: str, guest_worker: str) -> list[str]:
    # ip netns exec may also attempt to unshare the mount namespace. Check the
    # guest Python can bind *only* the lab peer address before running the worker.
    check = (
        "import socket; s=socket.socket(); "
        "s.bind(('192.0.2.102', 0)); s.close(); print('peer-address-ok')"
    )
    for launcher in (
        ["ip", "netns", "exec", "rosetta-peer"],
        ["nsenter", "--net=/run/netns/rosetta-peer", "--"],
    ):
        result = docker(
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
            return ["docker", "exec", "-i", cid, *launcher, "python3", "-c", guest_worker]
    raise CheckError("unable to bind the isolated namespace address with guest Python")


def worker_outcome(data: bytes) -> str:
    # Do not relay unexpected Docker/guest diagnostics, host paths or traces.
    reasons = {
        b"OPEN lacked IPv6 unicast capability": "IPv6 unicast capability missing",
        b"negotiated hold time": "unexpected negotiated hold time",
        b"unexpected IPv4 withdrawn routes": "unexpected IPv4 withdrawal",
        b"unexpected IPv4 NLRI": "unexpected IPv4 NLRI",
        b"unexpected multiprotocol family": "unexpected multiprotocol family",
        b"invalid IPv6 next-hop length": "IPv6 next-hop length mismatch",
        b"unexpected IPv6 next hop": "IPv6 next-hop mismatch",
        b"outbound IPv6 prefix violated": "unexpected IPv6 export",
        b"outbound IPv6 prefix set": "missing expected IPv6 export",
        b"unexpected IPv6 withdrawal before EOS network removal": "premature IPv6 withdrawal",
        b"unexpected withdrawn IPv6 prefix": "unexpected IPv6 withdrawal prefix",
        b"IPv6 export reappeared after withdrawal": "IPv6 export reappeared",
        b"outbound IPv6 prefix was not retained": "expected IPv6 export missing before removal",
        b"missing EOS IPv6 MP_UNREACH": "missing explicit IPv6 withdrawal",
        b"outbound IPv6 withdrawal state changed": "IPv6 withdrawal changed",

        b"could not accept the configured local EOS peer": "connection did not arrive",
        b"BGP TCP session closed": "TCP session ended",
        b"EOS rejected the BGP OPEN": "OPEN rejected",
        b"EOS sent a BGP NOTIFICATION": "BGP notification",
        b"BGP OPEN did not match the pinned EOS ASN and router ID": "peer identity mismatch",
        b"unexpected BGP message": "unexpected BGP message",
        b"EOS did not advertise the configured synthetic prefix": "missing EOS advertisement",
        b"SyntaxError": "guest Python syntax",
        b"Permission denied": "guest file access",
        b"ModuleNotFoundError": "guest Python module missing",
        b"timeout": "worker timeout",
        b"TimeoutError": "worker timeout",
        b"local orchestration control timed out": "control timeout",
        b"can't open file": "guest worker file unavailable",
        b"Operation not permitted": "guest namespace permissions",
        b"NameError": "guest Python name error",
        b"TypeError": "guest Python type error",
        b"ValueError": "guest Python value error",
        b"AttributeError": "guest Python attribute error",
    }
    return next(
        (meaning for key, meaning in reasons.items() if key in data), "unclassified failure"
    )


class EventReader:
    def __init__(self, proc: subprocess.Popen[bytes]):
        if proc.stdout is None:
            raise CheckError("peer event channel is unavailable")
        self.proc = proc
        self.stream = proc.stdout
        self.buffer = bytearray()

    def line(self, timeout: int) -> str:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            marker = self.buffer.find(b"\n")
            if marker >= 0:
                line = bytes(self.buffer[:marker])
                del self.buffer[: marker + 1]
                return line.decode("utf-8", errors="strict").strip()
            ready, _, _ = select.select(
                [self.stream], [], [], min(1, max(0, deadline - time.monotonic()))
            )
            if not ready:
                if self.proc.poll() is not None:
                    raise CheckError("peer process exited before the expected milestone")
                continue
            chunk = os.read(self.stream.fileno(), 4096)
            if not chunk:
                error = b""
                if self.proc.stderr and select.select([self.proc.stderr], [], [], 1)[0]:
                    error = os.read(self.proc.stderr.fileno(), 4096)
                raise CheckError("peer process closed its event channel: " + worker_outcome(error))
            self.buffer.extend(chunk)
        raise CheckError("peer process exceeded its milestone deadline")


def next_event(reader: EventReader, wanted: str, timeout: int) -> None:
    try:
        line = reader.line(timeout)
    except CheckError as exc:
        raise CheckError(f"before {wanted}: {exc}") from exc
    if not line.startswith("EVENT "):
        raise CheckError("peer process returned a malformed milestone")
    event = line[6:]
    if event not in WORKER_EVENTS:
        raise CheckError("peer process returned an unknown milestone")
    if event != wanted:
        raise CheckError("peer process milestones arrived out of order")


def control(proc: subprocess.Popen[bytes], command: str) -> None:
    if proc.stdin is None:
        raise CheckError("peer control channel is unavailable")
    proc.stdin.write((command + "\n").encode())
    proc.stdin.flush()


def save_evidence(readback: dict[str, str]) -> Path:
    cache_root = Path(
        os.environ.get(
            "ROSETTA_CACHE_DIR",
            str(Path.home() / "Library" / "Caches" / "opennv-rosetta" / "eos"),
        )
    )
    cache = cache_root / "peer"
    cache.mkdir(parents=True, exist_ok=True)
    cache.chmod(0o700)
    now = dt.datetime.now(dt.timezone.utc)
    evidence = {
        "captured_utc": now.isoformat(),
        "container_name": LAB_NAME,
        "container_network_mode": "none",
        "peer_namespace": "rosetta-peer",
        "bgp_peer": {"eos": EOS_IP, "peer": PEER_IP, "remote_as": 64512, "local_as": 64513},
        "vrf": "default",
        "checks": [
            "OPEN and KEEPALIVE exchange completed",
            "EOS best path for 203.0.113.0/24 used next hop 192.0.2.102",
            "peer received EOS advertisement 198.51.100.0/24",
            "EOS withdrew its best path for 203.0.113.0/24 after peer withdrawal",
        ],
        "sanitized_eos_readback": readback,
        "raw_cli_output_retained": False,
    }
    path = cache / ("readback-" + now.strftime("%Y%m%dT%H%M%SZ") + ".json")
    temporary = path.with_suffix(".json.part")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as file:
        json.dump(evidence, file, indent=2)
        file.write("\n")
    temporary.replace(path)
    path.chmod(0o600)
    return path


def run(cid: str) -> int:
    verify_container(cid)
    worker_path = Path(__file__).with_name("peer_worker.py")
    guest_worker = worker_path.read_text(encoding="utf-8")
    proc: subprocess.Popen[bytes] | None = None
    try:
        try:
            proc = subprocess.Popen(
                peer_command(cid, guest_worker),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                bufsize=0,
            )
        except OSError as exc:
            raise CheckError("could not start the isolated peer process") from exc
        events = EventReader(proc)
        next_event(events, "peer_listener_ready", 10)
        next_event(events, "bgp_established", 55)
        next_event(events, "peer_prefix_sent", 5)

        learned = False
        learned_row = None
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            output = eos_query(cid, LOCAL_PREFIX)
            learned_row = peer_best_row(output)
            if learned_row:
                learned = True
                break
            time.sleep(1)
        if not learned or learned_row is None:
            raise CheckError("EOS did not select the synthetic peer route")
        control(proc, "CHECK_PEER_DONE")
        next_event(events, "eos_prefix_received", 30)

        local_row = selected_route_readback(eos_query(cid, EOS_PREFIX), EOS_PREFIX)
        if not local_row:
            raise CheckError("EOS did not show its synthetic BGP network in the default VRF")
        control(proc, "WITHDRAW")
        next_event(events, "withdraw_sent", 5)

        withdrawn = False
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            output = eos_query(cid, LOCAL_PREFIX)
            if confirmed_withdrawal(output):
                withdrawn = True
                break
            time.sleep(1)
        if not withdrawn:
            raise CheckError("EOS retained a best BGP path for the peer prefix after withdrawal")

        control(proc, "FINISH")
        next_event(events, "completed", 5)
        if proc.wait(timeout=5) != 0:
            raise CheckError("isolated peer process did not exit cleanly")
        readback = {
            "peer_learned_prefix": learned_row,
            "eos_advertised_prefix": local_row,
            "peer_prefix_after_withdrawal": "no best BGP route for " + LOCAL_PREFIX,
        }
        saved = save_evidence(readback)
        print("bgp_established")
        print("eos_learned_203_0_113_0_24")
        print("peer_received_198_51_100_0_24")
        print("eos_withdrew_203_0_113_0_24")
        print(f"sanitized_readback_saved {saved}")
        return 0
    finally:
        if proc is not None and proc.stdin is not None:
            try:
                control(proc, "ABORT")
            except Exception:
                pass
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=3)


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: invoke.py CONTAINER_ID", file=sys.stderr)
        return 2
    try:
        return run(sys.argv[1])
    except (CheckError, OSError, subprocess.SubprocessError) as exc:
        detail = str(exc) if isinstance(exc, CheckError) else type(exc).__name__
        print(f"Local BGP peer check failed: {detail}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
