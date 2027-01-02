"""Run inside a disposable cEOS switch. Only return selected settings and port numbers."""

import json
import re
import secrets
import select
import socket
import subprocess
import time
from pathlib import Path

PEERS = ("labdata0", "labsw2", "labsw3", "labsw4")
PORTS = range(1, len(PEERS) + 1)


def cli(*lines):
    result = subprocess.run(
        ["Cli", "-p", "15"],
        input="\n".join(lines) + "\n",
        capture_output=True,
        text=True,
        timeout=15,
    )
    if result.returncode or result.stderr or re.search(r"(?m)^\s*%", result.stdout):
        raise RuntimeError("cEOS CLI failed")
    return result.stdout


def check_links():
    def value(name, field):
        return Path("/sys/class/net", name, field).read_text().strip()

    indexes = cli("show snmp mib ifmib ifindex")
    for number, peer in enumerate(PEERS, 1):
        eth = f"eth{number}"
        if (
            value(eth, "iflink") != value(peer, "ifindex")
            or value(peer, "iflink") != value(eth, "ifindex")
            or not re.search(rf"(?m)^Ethernet{number}: Ifindex = {number}\s*$", indexes)
        ):
            raise RuntimeError("unexpected peer or SNMP interface number")


def readback():
    """Keep only the two relevant interface settings on the four test ports."""
    config = cli("show running-config")
    result = {}
    for number in PORTS:
        name = f"Ethernet{number}"
        block = re.search(rf"(?m)^interface {name}\n((?:[ \t]+[^\n]*\n)*)", config)
        if not block:
            raise RuntimeError("missing test interface")
        result[name] = sorted(
            line.strip()
            for line in block[1].splitlines()
            if "logging event link-status" in line or "snmp trap link-change" in line
        )
    return result


def states(direction):
    data = json.loads(cli("show interfaces | json"))["interfaces"]
    return [i for i in PORTS if data[f"Ethernet{i}"]["lineProtocolStatus"] == direction]


def receive(listeners, seconds):
    events = {"syslog": [], "snmp": []}
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        ready, _, _ = select.select(list(listeners), [], [], max(0, end - time.monotonic()))
        for sock in ready:
            packet, source = sock.recvfrom(65535)
            channel, decode = listeners[sock]
            if source[0] != "127.0.0.1":
                raise RuntimeError("unexpected source")
            event = decode(packet)
            if event is not None:
                events[channel].append(event)
    return events


def udp_errors():
    rows = [
        line.split()
        for line in Path("/proc/net/snmp").read_text().splitlines()
        if line.startswith("Udp:")
    ]
    return rows[1][rows[0].index("InErrors")]


def measure(commands, decode_trap, decode_log, seconds):
    key = secrets.token_hex(16)
    with (
        socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as traps,
        socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as logs,
    ):
        traps.bind(("127.0.0.1", 162))
        logs.bind(("127.0.0.1", 5514))
        listeners = {
            traps: ("snmp", lambda packet: decode_trap(packet, key.encode())),
            logs: ("syslog", decode_log),
        }
        cli(
            "configure",
            "snmp-server community " + key + " ro",
            "snmp-server host 127.0.0.1 traps version 2c " + key,
            "snmp-server enable traps snmp link-up link-down",
            "logging host 127.0.0.1 5514 protocol udp",
            "logging trap informational",
            "logging event link-status global",
            "end",
        )
        time.sleep(6)
        check_links()
        if states("up") != list(PORTS):
            raise RuntimeError("all links must start up")
        receive(listeners, 1)  # Discard startup notifications only.
        errors = udp_errors()
        result = {}
        for phase, lines in commands.items():
            if lines:
                cli("configure", *lines, "end")
                time.sleep(2)
            sample = {"settings": readback()}
            if any(receive(listeners, 1).values()):
                raise RuntimeError("delayed link notification between phases")
            for direction in ("down", "up"):
                for peer in PEERS:
                    subprocess.run(
                        ["ip", "link", "set", "dev", peer, direction],
                        check=True,
                        capture_output=True,
                        timeout=3,
                    )
                events = receive(listeners, seconds)
                sample[direction] = {"confirmed": states(direction)}
                for channel, messages in events.items():
                    if any(state != direction for _, state in messages):
                        raise RuntimeError("unexpected notification direction")
                    sample[direction][channel] = sorted(port for port, _ in messages)
            result[phase] = sample
        if any(receive(listeners, 1).values()) or udp_errors() != errors:
            raise RuntimeError("delayed notification or UDP receive error")
        return result
