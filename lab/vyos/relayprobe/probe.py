#!/usr/bin/env python3
"""Bounded DHCPv4 relay packet check inside an isolated VyOS guest."""

from __future__ import annotations

import ipaddress
import json
import os
import select
import shlex
import socket
import struct
import subprocess
import sys
import time
from pathlib import Path

CANDIDATE = """set interfaces ethernet eth0 address 198.51.100.1/24
set interfaces ethernet eth1 address 192.0.2.1/24
set service dhcp-relay listen-interface eth1
set service dhcp-relay upstream-interface eth0
set service dhcp-relay server 198.51.100.2
set service dhcp-relay relay-options relay-agents-packets discard
"""
EXPECTED = tuple(tuple(shlex.split(line)) for line in CANDIDATE.splitlines() if line)
FAILURES = frozenset(
    {
        "preflight",
        "configure",
        "commit",
        "readback",
        "topology",
        "server",
        "discover_timeout",
        "giaddr_invalid",
        "offer_invalid",
        "request_timeout",
        "ack_invalid",
        "cleanup",
        "internal",
    }
)
SERVER_NS, CLIENT_NS = "rosetta-relay-server", "rosetta-relay-client"
SERVER_IF, CLIENT_IF = "eth2", "eth3"
SERVER_IP, RELAY_IP, CLIENT_IP = "198.51.100.2", "192.0.2.1", "192.0.2.100"
CLIENT_MAC = bytes.fromhex("020000000031")
XID = 0x524F5354
SERVER_ID = ipaddress.IPv4Address(SERVER_IP).packed
RELAY_GIADDR = ipaddress.IPv4Address(RELAY_IP).packed


class Failed(Exception):
    def __init__(self, reason: str):
        self.reason = reason if reason in FAILURES else "internal"
        super().__init__(self.reason)


def _env():
    return {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LC_ALL": "C", "HISTFILE": "/dev/null"}


def run(args, reason, *, stdin=None, timeout=10):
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
    except (OSError, subprocess.TimeoutExpired):
        raise Failed(reason) from None
    if result.returncode:
        raise Failed("commit" if reason == "configure" and result.returncode == 3 else reason)
    try:
        return result.stdout.decode("ascii", errors="strict")
    except UnicodeError:
        raise Failed(reason) from None


def _json(args, reason):
    try:
        return json.loads(run(args, reason))
    except (ValueError, TypeError):
        raise Failed(reason) from None


def _set_lines(text):
    rows = []
    for line in text.splitlines():
        if line.startswith("set "):
            try:
                rows.append(tuple(shlex.split(line)))
            except ValueError:
                raise Failed("readback") from None
    return rows


def verify_preflight():
    if (
        os.geteuid() != 0
        or str(Path(__file__))
        not in {
            "/run/rosetta.py",
            "/run/rosetta.py/base_probe.py",
        }
        or Path(sys.argv[0]).resolve() != Path("/run/rosetta.py")
    ):
        raise Failed("preflight")
    if not Path("/opt/vyatta/etc/functions/script-template").is_file():
        raise Failed("preflight")
    links = _json(["ip", "-j", "link", "show"], "preflight")
    if not isinstance(links, list):
        raise Failed("preflight")
    names = {row.get("ifname") for row in links if isinstance(row, dict)}
    if {name for name in names if name and name.startswith("eth")} != {
        "eth0",
        "eth1",
        SERVER_IF,
        CLIENT_IF,
    }:
        raise Failed("preflight")
    if _json(["ip", "-j", "-4", "route", "show", "default"], "preflight"):
        raise Failed("preflight")
    for ns in (SERVER_NS, CLIENT_NS):
        if any(
            line.split()[:1] == [ns]
            for line in run(["ip", "netns", "list"], "preflight").splitlines()
        ):
            raise Failed("preflight")
    return run(
        ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"],
        "readback",
        stdin=b"unset HISTFILE\nsource /opt/vyatta/etc/functions/script-template\nrun show configuration commands\n",
        timeout=45,
    )


def configure(initial, policy="discard", *, change_only=False):
    if policy not in ("discard", "forward"):
        raise Failed("configure")
    candidate = CANDIDATE.replace("packets discard", "packets " + policy)
    expected = tuple(tuple(shlex.split(line)) for line in candidate.splitlines())
    baseline = _set_lines(initial)
    if not baseline or len(set(baseline)) != len(baseline):
        raise Failed("preflight")
    if any(row[:3] == ("set", "service", "dhcp-relay") for row in baseline):
        raise Failed("preflight")
    interfaces = [row for row in baseline if row[:3] == ("set", "interfaces", "ethernet")]
    if any(len(row) not in (4, 6) or (len(row) == 6 and row[4] != "hw-id") for row in interfaces):
        raise Failed("preflight")
    if sorted(row[3] for row in interfaces) != ["eth0", "eth1", "eth2", "eth3"]:
        raise Failed("preflight")
    shell = [
        "unset HISTFILE",
        "set +o history",
        "source /opt/vyatta/etc/functions/script-template",
        "configure || exit 1",
    ]
    commands = candidate.splitlines()
    shell += [line + " || exit 2" for line in (commands[-1:] if change_only else commands)]
    shell += [
        "printf '\\nROSETTA_CONFIGURED\\n'",
        "commit || exit 3",
        "printf '\\nROSETTA_COMMITTED\\n'",
        "exit",
    ]
    launch = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]
    output = run(launch, "configure", stdin=("\n".join(shell) + "\n").encode("ascii"), timeout=120)
    if "ROSETTA_CONFIGURED" not in output:
        raise Failed("configure")
    if "ROSETTA_COMMITTED" not in output:
        raise Failed("commit")
    final = run(
        launch,
        "readback",
        stdin=b"unset HISTFILE\nsource /opt/vyatta/etc/functions/script-template\nrun show configuration commands\n",
        timeout=45,
    )
    remaining = list(baseline)
    masks = {}
    for line in final.splitlines():
        if not line.startswith("set "):
            continue
        try:
            words = tuple(shlex.split(line))
        except ValueError:
            raise Failed("readback") from None
        if words in remaining:
            remaining.remove(words)
            continue
        if words not in expected or words in masks or len(line.split()) != len(words):
            raise Failed("readback")
        mask = 0
        for i, (raw, word) in enumerate(zip(line.split(), words, strict=True)):
            if raw == "'" + word + "'":
                mask |= 1 << i
            elif raw != word:
                raise Failed("readback")
        masks[words] = mask
    # Empty ethernet parent rows may disappear after an address is assigned.
    remaining = [
        row
        for row in remaining
        if row
        not in (
            ("set", "interfaces", "ethernet", "eth0"),
            ("set", "interfaces", "ethernet", "eth1"),
        )
    ]
    if remaining or set(masks) != set(expected):
        raise Failed("readback")
    return ",".join(str(masks[row]) for row in expected)


def parse_options(packet):
    if len(packet) < 240 or packet[236:240] != b"\x63\x82\x53\x63":
        raise ValueError
    options, pos, ended = {}, 240, False
    while pos < len(packet):
        code = packet[pos]
        pos += 1
        if code == 0:
            continue
        if code == 255:
            ended = True
            break
        if pos >= len(packet):
            raise ValueError
        size = packet[pos]
        pos += 1
        if pos + size > len(packet) or code in options:
            raise ValueError
        options[code] = packet[pos : pos + size]
        pos += size
    if not ended:
        raise ValueError
    return options


def packet(msgtype, *, yiaddr=b"\0" * 4):
    bootp = struct.pack(
        "!BBBBIHH4s4s4s4s16s64s128s",
        2 if msgtype in (2, 5) else 1,
        1,
        6,
        0,
        XID,
        0,
        0x8000,
        b"\0" * 4,
        yiaddr,
        SERVER_ID if msgtype in (2, 5) else b"\0" * 4,
        RELAY_GIADDR if msgtype in (2, 5) else b"\0" * 4,
        CLIENT_MAC + b"\0" * 10,
        b"\0" * 64,
        b"\0" * 128,
    )
    opts = bytes((53, 1, msgtype))
    if msgtype in (2, 5):
        opts += bytes((54, 4)) + SERVER_ID
        opts += bytes((1, 4, 255, 255, 255, 0, 51, 4)) + struct.pack("!I", 3600)
    opts += bytes((255,))
    result = bootp + b"\x63\x82\x53\x63" + opts
    return result + b"\0" * max(0, 300 - len(result))


def client_discover():
    # This client runs only in CLIENT_NS on the isolated downstream hub.
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE, (CLIENT_IF + "\0").encode())
        s.bind(("0.0.0.0", 68))
        s.settimeout(5)
        discover = packet(1)
        s.sendto(discover, ("255.255.255.255", 67))
        try:
            offer, source = s.recvfrom(1500)
            if source[1] != 67:
                raise Failed("offer_invalid")
        except socket.timeout:
            raise Failed("discover_timeout") from None
        _validate_client_response(offer, 2)
        request_options = (
            bytes((53, 1, 3, 50, 4))
            + ipaddress.IPv4Address(CLIENT_IP).packed
            + bytes((54, 4))
            + SERVER_ID
            + bytes((255,))
        )
        req = packet(3)[:240] + request_options
        req += b"\0" * max(0, 300 - len(req))
        s.sendto(req, ("255.255.255.255", 67))
        s.settimeout(5)
        try:
            ack, source = s.recvfrom(1500)
            if source[1] != 67:
                raise Failed("ack_invalid")
        except socket.timeout:
            raise Failed("request_timeout") from None
        _validate_client_response(ack, 5)
    return {"discover": 1, "offer": 1, "request": 1, "ack": 1, "xid": 1, "chaddr": 1}


def _validate_client_response(raw, wanted):
    try:
        opts = parse_options(raw)
        if (
            raw[0:3] != bytes((2, 1, 6))
            or struct.unpack_from("!I", raw, 4)[0] != XID
            or raw[28:34] != CLIENT_MAC
        ):
            raise ValueError
        if (
            opts.get(53) != bytes((wanted,))
            or opts.get(54) != SERVER_ID
            or opts.get(1) != b"\xff\xff\xff\0"
            or opts.get(51) != struct.pack("!I", 3600)
        ):
            raise ValueError
        if raw[16:20] != ipaddress.IPv4Address(CLIENT_IP).packed or raw[24:28] != RELAY_GIADDR:
            raise ValueError
    except (ValueError, struct.error):
        raise Failed("offer_invalid" if wanted == 2 else "ack_invalid") from None


def server():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((SERVER_IP, 67))
        s.settimeout(8)
        print("READY", flush=True)
        for expected, response in ((1, 2), (3, 5)):
            try:
                raw, peer = s.recvfrom(1500)
            except socket.timeout:
                raise Failed("server") from None
            try:
                opts = parse_options(raw)
                if (
                    raw[0:3] != bytes((1, 1, 6))
                    or struct.unpack_from("!I", raw, 4)[0] != XID
                    or raw[28:34] != CLIENT_MAC
                    or opts.get(53) != bytes((expected,))
                ):
                    raise ValueError
                if raw[3] != 1 or peer[1] != 67 or raw[10:12] != b"\x80\x00":
                    raise ValueError
                giaddr = raw[24:28]
                if giaddr != RELAY_GIADDR:
                    raise Failed("giaddr_invalid")
                if expected == 3 and (
                    opts.get(50) != ipaddress.IPv4Address(CLIENT_IP).packed
                    or opts.get(54) != SERVER_ID
                ):
                    raise Failed("request_timeout")
            except Failed:
                raise
            except (ValueError, struct.error):
                raise Failed("offer_invalid" if expected == 1 else "ack_invalid") from None
            reply = packet(response, yiaddr=ipaddress.IPv4Address(CLIENT_IP).packed)
            # Server replies are addressed to giaddr; relay delivers to client broadcast.
            s.sendto(reply, (RELAY_IP, 67))
    return {"server": 1}


def endpoint(ns, iface, created, address=None):
    run(["ip", "netns", "add", ns], "topology")
    created.append(ns)
    run(["ip", "link", "set", iface, "netns", ns], "topology")
    run(["ip", "-n", ns, "link", "set", "lo", "up"], "topology")
    if ns == CLIENT_NS:
        run(
            [
                "ip",
                "-n",
                ns,
                "link",
                "set",
                iface,
                "address",
                ":".join(f"{b:02x}" for b in CLIENT_MAC),
            ],
            "topology",
        )
    run(["ip", "-n", ns, "link", "set", iface, "up"], "topology")
    if address:
        run(["ip", "-n", ns, "address", "add", address + "/24", "dev", iface], "topology")


def cleanup(created):
    good = True
    for ns in reversed(created):
        try:
            result = subprocess.run(
                ["ip", "netns", "del", ns],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=8,
                check=False,
                env=_env(),
            )
            good = good and result.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            good = False
    return good


def worker(mode):
    # A helper can only run in its designated ephemeral guest namespace.
    ns = {"client": CLIENT_NS, "server": SERVER_NS}.get(mode)
    if not ns or Path(__file__).resolve() != Path("/run/rosetta.py") or os.geteuid() != 0:
        return 2
    if not os.path.samefile("/proc/self/ns/net", Path("/run/netns") / ns):
        return 2
    try:
        print(json.dumps(server() if mode == "server" else client_discover(), sort_keys=True))
        return 0
    except (OSError, Failed) as e:
        reason = e.reason if isinstance(e, Failed) else "topology"
        print(json.dumps({"failure": reason}, sort_keys=True))
        return 0


def main():
    print("\nROSETTA_STARTED", flush=True)
    created, failure = [], None
    try:
        initial = verify_preflight()
        print("ROSETTA_RELAYPROBE_READBACK " + configure(initial), flush=True)
        endpoint(SERVER_NS, SERVER_IF, created, SERVER_IP)
        run(
            [
                "ip",
                "-n",
                SERVER_NS,
                "route",
                "add",
                "192.0.2.0/24",
                "via",
                "198.51.100.1",
                "dev",
                SERVER_IF,
            ],
            "topology",
        )
        endpoint(CLIENT_NS, CLIENT_IF, created)
        time.sleep(3.0)
        server_cmd = [
            "ip",
            "netns",
            "exec",
            SERVER_NS,
            sys.executable,
            "-I",
            "/run/rosetta.py",
            "--worker",
            "server",
        ]
        child = subprocess.Popen(
            server_cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=_env()
        )
        try:
            if (
                not select.select([child.stdout], [], [], 4)[0]
                or child.stdout.readline() != b"READY\n"
            ):
                raise Failed("server")
            client_cmd = [
                "ip",
                "netns",
                "exec",
                CLIENT_NS,
                sys.executable,
                "-I",
                "/run/rosetta.py",
                "--worker",
                "client",
            ]
            output = run(client_cmd, "discover_timeout", timeout=16)
            client = json.loads(output)
            server_output = child.communicate(timeout=10)[0].decode("ascii", errors="strict")
            server_result = json.loads(server_output)
            if child.returncode or not isinstance(server_result, dict):
                raise Failed("server")
            if server_result.get("failure") in FAILURES - {"server"}:
                raise Failed(server_result["failure"])
            if isinstance(client, dict) and client.get("failure") in FAILURES:
                raise Failed(client["failure"])
            if "failure" in server_result:
                raise Failed("server")
            if client != {
                "ack": 1,
                "chaddr": 1,
                "discover": 1,
                "offer": 1,
                "request": 1,
                "xid": 1,
            } or server_result != {"server": 1}:
                raise Failed("ack_invalid")
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=3)
            if child.stdout:
                child.stdout.close()
    except Failed as exc:
        failure = exc.reason
    except Exception:
        failure = "internal"
    finally:
        if not cleanup(created):
            failure = "cleanup"
    if failure:
        print(f"ROSETTA_RELAYPROBE status=FAIL reason={failure}", flush=True)
        return 1
    print(
        "ROSETTA_RELAYPROBE status=PASS discover=1 offer=1 request=1 ack=1 giaddr=1 xid=1 chaddr=1 cleanup=1",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        sys.exit(worker(sys.argv[2]))
    sys.exit(main())
