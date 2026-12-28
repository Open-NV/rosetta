#!/usr/bin/env python3
"""Bounded DNS forwarding probe on a guest-only VyOS bridge and veth."""

from __future__ import annotations

import ipaddress
import json
import os
import re
import shlex
import socket
import struct
import subprocess
import sys
import time
from pathlib import Path

NAMESPACE = "rosetta-dns-client"
BRIDGE = "br10"
PEER_IF = "dns-peer"
CLIENT_IF = "dns-client"
VYOS_IF = "eth0"
VYOS_MAC = "52:54:00:12:34:56"
CLIENT_MAC = "02:00:00:00:00:31"
LISTENER = "192.0.2.1"
ALLOWED_SOURCE = "192.0.2.20"
DENIED_SOURCE = "198.51.100.20"
UPSTREAM = "192.0.2.53"
ANSWER = "203.0.113.9"
ALLOWED_NAME = "net.lab.example.com"
DENIED_NAME = "denied.net.lab.example.com"
CONTROL_NAME = "again.net.lab.example.com"
CANDIDATE = """set interfaces bridge br10 address 192.0.2.1/24
set interfaces bridge br10 member interface eth0
set service dns forwarding listen-address 192.0.2.1
set service dns forwarding allow-from 192.0.2.0/24
set service dns forwarding name-server 192.0.2.53
"""
EXPECTED = tuple(tuple(shlex.split(line)) for line in CANDIDATE.splitlines() if line)
FAILURES = frozenset(
    {
        "preflight",
        "preflight_interfaces",
        "preflight_routes",
        "preflight_namespace",
        "configure",
        "commit",
        "readback",
        "bridge_validation",
        "namespace",
        "peer_setup",
        "stub_start",
        "allowed_query",
        "allowed_response",
        "upstream_not_seen",
        "denied_query",
        "denied_upstream_seen",
        "client_peer",
        "counter_validation",
        "cleanup",
        "internal",
    }
)
BOOT_PORT = ("set", "interfaces", "ethernet", VYOS_IF)


class Failed(Exception):
    def __init__(self, reason: str):
        self.reason = reason if reason in FAILURES else "internal"
        super().__init__(self.reason)


def _env() -> dict[str, str]:
    return {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C", "HISTFILE": "/dev/null"}


def run(args, reason: str, *, stdin: bytes | None = None, timeout: float = 8.0) -> str:
    try:
        result = subprocess.run(
            args,
            input=stdin,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=timeout,
            check=False,
            env=_env(),
        )
        if result.returncode:
            raise Failed(reason)
        return result.stdout.decode("ascii", errors="strict")
    except (OSError, subprocess.TimeoutExpired, UnicodeError):
        raise Failed(reason) from None


def _json(args, reason: str):
    try:
        return json.loads(run(args, reason))
    except (ValueError, TypeError):
        raise Failed(reason) from None


def _all_set_lines(source: str) -> list[tuple[str, ...]]:
    rows = []
    for line in source.splitlines():
        if not line.strip().startswith("set "):
            continue
        try:
            words = tuple(shlex.split(line.strip()))
        except ValueError:
            raise Failed("readback") from None
        if not words or words[0] != "set":
            raise Failed("readback")
        rows.append(words)
    return rows


def _read_config() -> str:
    return run(
        ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"],
        "readback",
        stdin=b"unset HISTFILE\nsource /opt/vyatta/etc/functions/script-template\nrun show configuration commands\n",
        timeout=35,
    )


def _initial_config() -> list[tuple[str, ...]]:
    rows = _all_set_lines(_read_config())
    if len(rows) != len(set(rows)):
        raise Failed("readback")
    return rows


def encode_readback(source: str, initial: list[tuple[str, ...]]) -> str:
    baseline = list(initial)
    if len(baseline) != len(set(baseline)) or any(row in EXPECTED for row in baseline):
        raise Failed("readback")
    observed = []
    for row in _all_set_lines(source):
        if row in baseline:
            baseline.remove(row)
        elif row in EXPECTED and row not in observed:
            observed.append(row)
        else:
            raise Failed("readback")
    baseline = [row for row in baseline if row != BOOT_PORT]
    if baseline or set(observed) != set(EXPECTED) or len(observed) != len(EXPECTED):
        raise Failed("readback")
    return ",".join(str(EXPECTED.index(row)+1) for row in observed)


def verify_preflight() -> list[tuple[str, ...]]:
    if os.geteuid() != 0 or Path(__file__).resolve() != Path("/run/rosetta.py"):
        raise Failed("preflight")
    if not Path("/opt/vyatta/etc/functions/script-template").is_file():
        raise Failed("preflight")
    for name in ("ip", "python3", "sudo"):
        if not any((Path(directory) / name).exists() for directory in _env()["PATH"].split(":")):
            raise Failed("preflight")
    links = _json(["ip", "-j", "link", "show"], "preflight_interfaces")
    if not isinstance(links, list):
        raise Failed("preflight_interfaces")
    by_name = {row.get("ifname"): row for row in links if isinstance(row, dict)}
    eth = {name for name in by_name if isinstance(name, str) and name.startswith("eth")}
    if eth != {VYOS_IF} or by_name[VYOS_IF].get("address", "").lower() != VYOS_MAC:
        raise Failed("preflight_interfaces")
    routes = _json(["ip", "-j", "route", "show", "default"], "preflight_routes")
    if not isinstance(routes, list) or routes:
        raise Failed("preflight_routes")
    namespaces = run(["ip", "netns", "list"], "preflight_namespace")
    if any(line.split()[:1] == [NAMESPACE] for line in namespaces.splitlines()):
        raise Failed("preflight_namespace")
    if BRIDGE in by_name or PEER_IF in by_name:
        raise Failed("preflight_interfaces")
    return _initial_config()


def configure_and_readback(initial: list[tuple[str, ...]]) -> str:
    commands = [
        "unset HISTFILE",
        "set +o history",
        "source /opt/vyatta/etc/functions/script-template",
        "configure || exit 20",
        *(line + " || exit 21" for line in CANDIDATE.splitlines() if line),
        "printf '\\nROSETTA_CONFIGURED\\n'",
        "commit || exit 22",
        "printf '\\nROSETTA_COMMITTED\\n'",
        "exit",
    ]
    launch = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]
    output = run(
        launch, "configure", stdin=("\n".join(commands) + "\n").encode("ascii"), timeout=90
    )
    if "ROSETTA_CONFIGURED" not in output:
        raise Failed("configure")
    if "ROSETTA_COMMITTED" not in output:
        raise Failed("commit")
    return encode_readback(_read_config(), initial)


def _decode_name(packet: bytes, offset: int = 12) -> tuple[str, int]:
    labels, cursor = [], offset
    while cursor < len(packet):
        size = packet[cursor]
        cursor += 1
        if size == 0:
            return ".".join(labels).lower(), cursor
        if size & 0xC0 or size > 63 or cursor + size > len(packet):
            raise ValueError("invalid DNS label")
        labels.append(packet[cursor : cursor + size].decode("ascii", errors="strict"))
        cursor += size
    raise ValueError("truncated DNS name")


def _query(name: str, ident: int) -> bytes:
    labels = (
        b"".join(bytes([len(label)]) + label.encode("ascii") for label in name.split(".")) + b"\0"
    )
    return struct.pack("!HHHHHH", ident, 0x0100, 1, 0, 0, 0) + labels + struct.pack("!HH", 1, 1)


def _response_address(packet: bytes, ident: int, name: str) -> str | None:
    if len(packet) < 12:
        return None
    got_id, flags, qd, an, _, _ = struct.unpack("!HHHHHH", packet[:12])
    if got_id != ident or not (flags & 0x8000) or (flags & 0x000F) != 0 or qd != 1 or an != 1:
        return None
    got_name, cursor = _decode_name(packet)
    if got_name != name.lower() or cursor + 4 > len(packet):
        return None
    qtype, qclass = struct.unpack("!HH", packet[cursor : cursor + 4])
    if (qtype, qclass) != (1, 1):
        return None
    cursor += 4
    if cursor + 12 > len(packet):
        return None
    first = packet[cursor]
    cursor += 1
    if first & 0xC0 == 0xC0:
        if packet[cursor-1:cursor+1] != b"\xc0\x0c":
            return None
        cursor += 1
    else:
        owner, cursor = _decode_name(packet, cursor - 1)
        if owner != name.lower():
            return None
    if cursor + 10 > len(packet):
        return None
    rtype, rclass, _, width = struct.unpack("!HHIH", packet[cursor : cursor + 10])
    cursor += 10
    if (rtype, rclass, width) != (1, 1, 4) or cursor + 4 > len(packet):
        return None
    return str(ipaddress.IPv4Address(packet[cursor : cursor + 4]))


def _refused(response: bytes, ident: int) -> bool:
    if len(response) < 12:
        return False
    msg_id, flags, questions, answers, _, _ = struct.unpack("!HHHHHH", response[:12])
    if msg_id != ident or flags & 0xFA0F != 0x8005 or answers or questions != 1:
        return False
    try:
        name, cursor = _decode_name(response)
    except ValueError:
        return False
    return name == DENIED_NAME and response[cursor:cursor+4] == struct.pack("!HH", 1, 1)


def _stub_main(counter: Path) -> int:
    server = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    server.bind((UPSTREAM, 53))
    server.settimeout(2.0)
    allowed_count, denied_count = 0, 0
    _write_counter(counter, 0, 0)
    while True:
        try:
            packet, peer = server.recvfrom(2048)
        except socket.timeout:
            continue
        if len(packet) < 17:
            continue
        try:
            _, flags, qd, _, _, _ = struct.unpack("!HHHHHH", packet[:12])
            name, cursor = _decode_name(packet)
            qtype, qclass = struct.unpack("!HH", packet[cursor : cursor + 4])
        except (ValueError, struct.error):
            continue
        if (
            flags & 0x8000
            or qd != 1
            or (qtype, qclass) != (1, 1)
            or peer[0] != LISTENER
            or not 1 <= peer[1] <= 65535
        ):
            continue
        # The forwarder selects its own transaction ID. Match the stub-side
        # question, then echo the received ID and verify the client ID separately.
        if name in {ALLOWED_NAME, CONTROL_NAME}:
            allowed_count += 1
        elif name == DENIED_NAME:
            denied_count += 1
        else:
            continue
        _write_counter(counter, allowed_count, denied_count)
        response = (
            packet[:2]
            + struct.pack("!HHHHH", 0x8180, 1, 1, 0, 0)
            + packet[12 : cursor + 4]
            + b"\xc0\x0c"
            + struct.pack("!HHIH", 1, 1, 30, 4)
            + socket.inet_aton(ANSWER)
        )
        server.sendto(response, peer)


def _write_counter(path: Path, allowed: int, denied: int) -> None:
    temporary = path.with_suffix(".tmp")
    temporary.write_text(f"ready {allowed} {denied}\n", encoding="ascii")
    temporary.replace(path)


def _client_main(source: str, name: str, ident: int, timeout: float) -> int:
    client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    client.settimeout(timeout)
    try:
        client.bind((source, 0))
        client.sendto(_query(name, ident), (LISTENER, 53))
        try:
            response, peer = client.recvfrom(2048)
        except socket.timeout:
            print("timeout")
            return 0
        if peer != (LISTENER, 53):
            print("peer-invalid")
            return 0
        if len(response) > 4096:
            print("response-invalid")
            return 0
        print("response " + response.hex())
        return 0
    finally:
        client.close()


def _client_query(source: str, name: str, ident: int, timeout: float = 2.0) -> bytes | None:
    output = run(
        [
            "ip",
            "netns",
            "exec",
            NAMESPACE,
            sys.executable,
            "-I",
            "/run/rosetta.py",
            "--dns-client",
            source,
            name,
            str(ident),
            str(timeout),
        ],
        "allowed_query",
        timeout=timeout + 2.0,
    )
    if output == "timeout\n":
        return None
    if output.startswith("peer-invalid"):
        raise Failed("client_peer")
    if not output.startswith("response ") or not re.fullmatch(
        r"response [0-9a-f]{24,4096}\n", output
    ):
        raise Failed("allowed_response")
    try:
        return bytes.fromhex(output[9:-1])
    except ValueError:
        raise Failed("allowed_response") from None


def _wait_stub(counter: Path, process: subprocess.Popen) -> tuple[int, int]:
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise Failed("stub_start")
        try:
            return _counter(counter)
        except Failed:
            pass
        time.sleep(0.05)
    raise Failed("stub_start")


def _counter(path: Path) -> tuple[int, int]:
    try:
        fields = path.read_text(encoding="ascii").split()
        if (
            len(fields) != 3
            or fields[0] != "ready"
            or not fields[1].isdigit()
            or not fields[2].isdigit()
            or str(int(fields[1])) != fields[1]
            or str(int(fields[2])) != fields[2]
        ):
            raise ValueError
        return int(fields[1]), int(fields[2])
    except (OSError, UnicodeError, ValueError):
        raise Failed("counter_validation") from None


def _wait_counts(
    counter: Path, process: subprocess.Popen, expected: tuple[int, int]
) -> tuple[int, int]:
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise Failed("stub_start")
        current = _counter(counter)
        if current == expected:
            return current
        if current[0] > expected[0] or current[1] > expected[1]:
            return current
        time.sleep(0.05)
    return _counter(counter)


def _configure_peer() -> None:
    run(["ip", "link", "add", PEER_IF, "type", "veth", "peer", "name", CLIENT_IF], "peer_setup")
    run(["ip", "link", "set", PEER_IF, "master", BRIDGE], "peer_setup")
    run(["ip", "link", "set", PEER_IF, "up"], "peer_setup")
    run(["ip", "netns", "add", NAMESPACE], "namespace")
    run(["ip", "link", "set", CLIENT_IF, "netns", NAMESPACE], "peer_setup")
    run(["ip", "-n", NAMESPACE, "link", "set", "lo", "up"], "peer_setup")
    run(["ip", "-n", NAMESPACE, "link", "set", CLIENT_IF, "address", CLIENT_MAC], "peer_setup")
    run(
        ["ip", "-n", NAMESPACE, "addr", "add", ALLOWED_SOURCE + "/24", "dev", CLIENT_IF],
        "peer_setup",
    )
    run(["ip", "-n", NAMESPACE, "addr", "add", UPSTREAM + "/24", "dev", CLIENT_IF], "peer_setup")
    run(
        ["ip", "-n", NAMESPACE, "addr", "add", DENIED_SOURCE + "/32", "dev", CLIENT_IF],
        "peer_setup",
    )
    run(["ip", "-n", NAMESPACE, "link", "set", CLIENT_IF, "up"], "peer_setup")
    run(
        ["ip", "-n", NAMESPACE, "route", "add", "default", "via", LISTENER, "dev", CLIENT_IF],
        "peer_setup",
    )
    run(["ip", "route", "add", DENIED_SOURCE + "/32", "dev", BRIDGE], "peer_setup")


def _bridge_ready() -> None:
    links = _json(["ip", "-d", "-j", "link", "show", "dev", BRIDGE], "bridge_validation")
    if not isinstance(links, list) or len(links) != 1 or not isinstance(links[0], dict):
        raise Failed("bridge_validation")
    linkinfo = links[0].get("linkinfo")
    if not isinstance(linkinfo, dict) or linkinfo.get("info_kind") != "bridge":
        raise Failed("bridge_validation")
    addresses = _json(["ip", "-j", "address", "show", "dev", BRIDGE], "bridge_validation")
    if not isinstance(addresses, list) or len(addresses) != 1:
        raise Failed("bridge_validation")
    infos = addresses[0].get("addr_info", [])
    if not any(
        isinstance(row, dict)
        and row.get("family") == "inet"
        and row.get("local") == LISTENER
        and row.get("prefixlen") == 24
        for row in infos
    ):
        raise Failed("bridge_validation")
    ports = _json(["ip", "-j", "link", "show", "master", BRIDGE], "bridge_validation")
    if not isinstance(ports, list) or {
        row.get("ifname") for row in ports if isinstance(row, dict)
    } != {VYOS_IF}:
        raise Failed("bridge_validation")


def _cleanup(stub: subprocess.Popen | None) -> bool:
    ok = True
    if stub is not None and stub.poll() is None:
        try:
            stub.terminate()
            stub.wait(timeout=2)
        except (OSError, subprocess.TimeoutExpired):
            try:
                stub.kill()
                stub.wait(timeout=2)
            except (OSError, subprocess.TimeoutExpired):
                ok = False
    try:
        routes = _json(["ip", "-j", "route", "show"], "cleanup")
        if any(isinstance(row, dict) and row.get("dst") == DENIED_SOURCE + "/32" for row in routes):
            run(["ip", "route", "del", DENIED_SOURCE + "/32", "dev", BRIDGE], "cleanup")
        links = _json(["ip", "-j", "link", "show"], "cleanup")
        names = {row.get("ifname") for row in links if isinstance(row, dict)}
        if PEER_IF in names:
            run(["ip", "link", "del", "dev", PEER_IF], "cleanup")
    except Failed:
        ok = False
    try:
        namespaces = run(["ip", "netns", "list"], "cleanup")
        if any(line.split()[:1] == [NAMESPACE] for line in namespaces.splitlines()):
            run(["ip", "netns", "del", NAMESPACE], "cleanup")
        namespaces = run(["ip", "netns", "list"], "cleanup")
        links = _json(["ip", "-j", "link", "show"], "cleanup")
        names = {row.get("ifname") for row in links if isinstance(row, dict)}
        routes = _json(["ip", "-j", "route", "show"], "cleanup")
        if (
            PEER_IF in names
            or any(
                isinstance(row, dict) and row.get("dst") == DENIED_SOURCE + "/32" for row in routes
            )
            or any(line.split()[:1] == [NAMESPACE] for line in namespaces.splitlines())
        ):
            ok = False
    except Failed:
        ok = False
    return ok


def run_probe() -> str:
    initial = verify_preflight()
    readback = configure_and_readback(initial)
    _bridge_ready()
    stub: subprocess.Popen | None = None
    result_reason = None
    try:
        _configure_peer()
        counter = Path("/run/rosetta-dns-stub.state")
        stub = subprocess.Popen(
            [
                "ip",
                "netns",
                "exec",
                NAMESPACE,
                sys.executable,
                "-I",
                "/run/rosetta.py",
                "--dns-stub",
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=_env(),
        )
        initial_counts = _wait_stub(counter, stub)
        if initial_counts != (0, 0):
            raise Failed("counter_validation")
        answer = _client_query(ALLOWED_SOURCE, ALLOWED_NAME, 0x4521)
        if answer is None:
            raise Failed("allowed_query")
        if _response_address(answer, 0x4521, ALLOWED_NAME) != ANSWER:
            raise Failed("allowed_response")
        after_allowed = _wait_counts(counter, stub, (initial_counts[0] + 1, initial_counts[1]))
        if after_allowed != (initial_counts[0] + 1, initial_counts[1]):
            raise Failed("upstream_not_seen")
        denied = _client_query(DENIED_SOURCE, DENIED_NAME, 0x4522, timeout=1.5)
        deadline = time.monotonic() + 0.5
        while time.monotonic() < deadline:
            if _counter(counter)[1] != after_allowed[1]:
                raise Failed("denied_upstream_seen")
            time.sleep(0.05)
        if denied is not None and not _refused(denied, 0x4522):
            raise Failed("denied_query")
        control = _client_query(ALLOWED_SOURCE, CONTROL_NAME, 0x4523)
        if control is None or _response_address(control, 0x4523, CONTROL_NAME) != ANSWER:
            raise Failed("allowed_response")
        after_control = _wait_counts(counter, stub, (after_allowed[0] + 1, after_allowed[1]))
        if after_control != (after_allowed[0] + 1, after_allowed[1]):
            raise Failed("upstream_not_seen")
    except Failed as exc:
        result_reason = exc.reason
    except (OSError, ValueError, struct.error, subprocess.SubprocessError):
        result_reason = "internal"
    finally:
        if not _cleanup(stub):
            result_reason = result_reason or "cleanup"
        Path("/run/rosetta-dns-stub.state").unlink(missing_ok=True)
    if result_reason:
        raise Failed(result_reason)
    return readback


def main() -> int:
    print("\nROSETTA_STARTED", flush=True)
    try:
        readback = run_probe()
        print("ROSETTA_DNS_READBACK " + readback, flush=True)
        print(
            "ROSETTA_DNS status=PASS accepted=2 answer=2 upstream_seen=2 denied=1 denied_upstream=0 cleanup=1",
            flush=True,
        )
        return 0
    except Failed as exc:
        print(f"ROSETTA_DNS status=FAIL reason={exc.reason}", flush=True)
        return 1
    except Exception:
        print("ROSETTA_DNS status=FAIL reason=internal", flush=True)
        return 1


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--dns-stub":
        raise SystemExit(_stub_main(Path("/run/rosetta-dns-stub.state")))
    if len(sys.argv) == 6 and sys.argv[1] == "--dns-client":
        try:
            raise SystemExit(
                _client_main(sys.argv[2], sys.argv[3], int(sys.argv[4]), float(sys.argv[5]))
            )
        except (ValueError, OSError):
            print("response-invalid")
            raise SystemExit(0)
    raise SystemExit(main())
