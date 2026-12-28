#!/usr/bin/env python3
"""Secret-silent one-guest VyOS VXLAN packet-path probe; never touches host links."""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

NAMESPACE = "rosetta-vxlan-peer"
LOCAL_IF = "eth0"
PEER_IF = "eth1"
VXLAN_IF = "vxlan10"
PEER_VXLAN_IF = "vtep-peer"
LOCAL_MAC = "52:54:00:12:34:56"
PEER_MAC = "52:54:00:12:34:57"
LOCAL_OUTER = "192.0.2.1"
PEER_OUTER = "192.0.2.2"
LOCAL_INNER = "198.51.100.1"
PEER_INNER = "198.51.100.2"
PING_COUNT = 3
CANDIDATE = """set interfaces ethernet eth0 address 192.0.2.1/24
set interfaces vxlan vxlan10 vni 10120
set interfaces vxlan vxlan10 port 4789
set interfaces vxlan vxlan10 source-address 192.0.2.1
set interfaces vxlan vxlan10 remote 192.0.2.2
set interfaces vxlan vxlan10 address 198.51.100.1/30
"""
EXPECTED = tuple(tuple(line.split()) for line in CANDIDATE.splitlines())
TARGET_PREFIXES = {
    ("set", "interfaces", "ethernet", "eth0"),
    ("set", "interfaces", "ethernet", "eth1"),
    ("set", "interfaces", "vxlan", "vxlan10"),
}
FAILURES = frozenset(
    {
        "preflight",
        "preflight_interfaces",
        "preflight_routes",
        "preflight_namespace",
        "preflight_tunnel",
        "vtep_validation",
        "namespace",
        "peer_setup",
        "configure",
        "commit",
        "readback",
        "ping_forward",
        "ping_reverse",
        "counter_read",
        "counter_validation",
        "cleanup",
        "internal",
    }
)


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


def verify_preflight(links, routes, namespaces, detailed_links):
    by_name = {row.get("ifname"): row for row in links if isinstance(row, dict)}
    ethernet = {name for name in by_name if isinstance(name, str) and name.startswith("eth")}
    if ethernet != {LOCAL_IF, PEER_IF}:
        raise Failed("preflight_interfaces")
    if (
        by_name[LOCAL_IF].get("address", "").lower() != LOCAL_MAC
        or by_name[PEER_IF].get("address", "").lower() != PEER_MAC
    ):
        raise Failed("preflight_interfaces")
    if not isinstance(routes, list):
        raise Failed("preflight_routes")
    for route in routes:
        if (
            not isinstance(route, dict)
            or route.get("type")
            not in {
                "unreachable",
                "prohibit",
                "blackhole",
            }
            or {"dev", "gateway", "nexthops"} & route.keys()
        ):
            raise Failed("preflight_routes")
    if any(line.split()[:1] == [NAMESPACE] for line in namespaces.splitlines()):
        raise Failed("preflight_namespace")
    if not isinstance(detailed_links, list):
        raise Failed("preflight_tunnel")
    for row in detailed_links:
        if not isinstance(row, dict):
            raise Failed("preflight_tunnel")
        # Generic Linux tunnel devices can exist as kernel defaults. Reject only
        # the exact names this probe is about to claim, including stale VXLAN ones.
        if row.get("ifname") in {VXLAN_IF, PEER_VXLAN_IF}:
            raise Failed("preflight_tunnel")


def scoped_lines(lines):
    for line in lines:
        try:
            words = tuple(shlex.split(line))
        except ValueError:
            if tuple(line.split()[:4]) in TARGET_PREFIXES:
                raise Failed("readback") from None
            continue
        if words[:4] in TARGET_PREFIXES:
            yield line, words


def initial_defaults(lines):
    """Allow only bare boot-created ports or the known lab identities."""
    defaults = set()
    mac_by_port = {LOCAL_IF: LOCAL_MAC, PEER_IF: PEER_MAC}
    for _, words in scoped_lines(lines):
        mac = mac_by_port.get(words[3])
        if mac is None or words in defaults or words[4:] not in ((), ("hw-id", mac)):
            raise Failed("preflight_interfaces")
        defaults.add(words)
    return defaults


def encode_readback(lines, initial=()) -> str:
    """Transmit quote positions only after checking all six native commands."""
    defaults = initial_defaults(initial)
    observed = {}
    for line, words in scoped_lines(lines):
        if words in defaults:
            defaults.remove(words)
            continue
        if words not in EXPECTED or words in observed or len(line.split()) != len(words):
            raise Failed("readback")
        mask = 0
        for pos, (raw, word) in enumerate(zip(line.split(), words, strict=True)):
            if raw == "'" + word + "'":
                mask |= 1 << pos
            elif raw != word:
                raise Failed("readback")
        observed[words] = mask
    # A bare eth0 node can be replaced by its new address child.
    defaults.discard(("set", "interfaces", "ethernet", LOCAL_IF))
    if defaults or len(observed) != len(EXPECTED):
        raise Failed("readback")
    return ",".join(str(observed[words]) for words in EXPECTED)


def parse_ping(output: str) -> tuple[int, int]:
    match = re.search(r"(?m)^([0-9]+) packets transmitted, ([0-9]+) received,", output)
    if not match:
        raise ValueError("ping-summary-unavailable")
    return int(match[1]), int(match[2])


def parse_counters(output: str) -> tuple[int, int]:
    rows = json.loads(output)
    if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
        raise ValueError("invalid-link-counters")
    stats = rows[0].get("stats64", rows[0].get("stats"))
    if not isinstance(stats, dict):
        raise ValueError("missing-link-counters")
    tx, rx = stats.get("tx"), stats.get("rx")
    if not isinstance(tx, dict) or not isinstance(rx, dict):
        raise ValueError("missing-link-counters")
    out = (tx.get("packets"), rx.get("packets"))
    if any(type(value) is not int or value < 0 for value in out):
        raise ValueError("invalid-link-counters")
    return out


def preflight() -> None:
    if os.geteuid() != 0 or Path(__file__).resolve() != Path("/run/rosetta.py"):
        raise Failed("preflight")
    if not Path("/opt/vyatta/etc/functions/script-template").is_file():
        raise Failed("preflight")
    if not any(
        row.split()[1:3] == ["/run", "tmpfs"]
        for row in Path("/proc/mounts").read_text().splitlines()
    ):
        raise Failed("preflight")
    for name in ("ip", "ping", "sudo"):
        if not any((Path(directory) / name).exists() for directory in _env()["PATH"].split(":")):
            raise Failed("preflight")
    rows = json.loads(run(["ip", "-j", "link", "show"], "preflight_interfaces"))
    routes = json.loads(run(["ip", "-j", "route", "show", "default"], "preflight_routes"))
    namespaces = run(["ip", "netns", "list"], "preflight_namespace")
    detailed = json.loads(run(["ip", "-d", "-j", "link", "show"], "preflight_tunnel"))
    verify_preflight(rows, routes, namespaces, detailed)


def configure_and_readback() -> str:
    commands = [
        "unset HISTFILE",
        "set +o history",
        "source /opt/vyatta/etc/functions/script-template",
        "configure || exit 20",
        *(line + " || exit 21" for line in CANDIDATE.splitlines()),
        "printf '\\nROSETTA_SETUP_OK\\n'",
        "commit || exit 22",
        "printf '\\nROSETTA_COMMIT_OK\\n'",
        "exit",
    ]
    launch = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]
    show = b"unset HISTFILE\nsource /opt/vyatta/etc/functions/script-template\nrun show configuration commands\n"
    initial = run(launch, "readback", stdin=show, timeout=40).splitlines()
    initial_defaults(initial)
    result = run(
        launch, "configure", stdin=("\n".join(commands) + "\n").encode("ascii"), timeout=120
    )
    if "ROSETTA_SETUP_OK" not in result:
        raise Failed("configure")
    if "ROSETTA_COMMIT_OK" not in result:
        raise Failed("commit")
    output = run(launch, "readback", stdin=show, timeout=40)
    return encode_readback(output.splitlines(), initial)


def _counters(ns: str | None, interface: str) -> tuple[int, int]:
    command = ["ip"]
    if ns:
        command += ["-n", ns]
    command += ["-s", "-j", "link", "show", "dev", interface]
    try:
        return parse_counters(run(command, "counter_read"))
    except (ValueError, TypeError, KeyError, json.JSONDecodeError):
        raise Failed("counter_read") from None


def _ping(args, reason: str) -> tuple[int, int]:
    try:
        result = subprocess.run(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=12,
            check=False,
            env=_env(),
        )
        output = result.stdout.decode("ascii", errors="strict")
        tx, rx = parse_ping(output)
        if result.returncode or tx != PING_COUNT or rx != PING_COUNT:
            raise Failed(reason)
        return tx, rx
    except (OSError, subprocess.TimeoutExpired, UnicodeError, ValueError):
        raise Failed(reason) from None


def _cleanup(namespace_created: bool) -> bool:
    if not namespace_created:
        return True
    try:
        result = subprocess.run(
            ["ip", "netns", "del", NAMESPACE],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=8,
            check=False,
            env=_env(),
        )
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def verify_vtep(detail, name, source):
    """Both interfaces must actually be VXLAN endpoints on the planned VNI and port."""
    try:
        (row,) = json.loads(detail)
        link = row["linkinfo"]
        info = link["info_data"]
        if (
            row["ifname"] != name
            or link["info_kind"] != "vxlan"
            or info["id"] != 10120
            or info["port"] != 4789
            or info["local"] != source
        ):
            raise Failed("vtep_validation")
    except (TypeError, ValueError, KeyError):
        raise Failed("vtep_validation") from None


def probe() -> tuple[str, dict[str, int] | str]:
    namespace_created = False
    reason = None
    metrics = None
    try:
        preflight()
        readback = configure_and_readback()
        print("\nROSETTA_VXLAN_READBACK " + readback, flush=True)
        run(["ip", "netns", "add", NAMESPACE], "namespace")
        namespace_created = True
        run(["ip", "link", "set", "dev", PEER_IF, "netns", NAMESPACE], "namespace")
        run(["ip", "-n", NAMESPACE, "link", "set", "lo", "up"], "peer_setup")
        run(
            ["ip", "-n", NAMESPACE, "address", "add", PEER_OUTER + "/24", "dev", PEER_IF],
            "peer_setup",
        )
        run(["ip", "-n", NAMESPACE, "link", "set", "dev", PEER_IF, "up"], "peer_setup")
        run(
            [
                "ip",
                "-n",
                NAMESPACE,
                "link",
                "add",
                PEER_VXLAN_IF,
                "type",
                "vxlan",
                "id",
                "10120",
                "dev",
                PEER_IF,
                "dstport",
                "4789",
                "local",
                PEER_OUTER,
                "remote",
                LOCAL_OUTER,
            ],
            "peer_setup",
        )
        run(
            ["ip", "-n", NAMESPACE, "address", "add", PEER_INNER + "/30", "dev", PEER_VXLAN_IF],
            "peer_setup",
        )
        run(["ip", "-n", NAMESPACE, "link", "set", "dev", PEER_VXLAN_IF, "up"], "peer_setup")
        for ns, device, source in (
            ([], VXLAN_IF, LOCAL_OUTER),
            (["-n", NAMESPACE], PEER_VXLAN_IF, PEER_OUTER),
        ):
            detail = run(["ip", *ns, "-d", "-j", "link", "show", "dev", device], "vtep_validation")
            verify_vtep(detail, device, source)
        local_before = _counters(None, VXLAN_IF)
        peer_before = _counters(NAMESPACE, PEER_VXLAN_IF)
        forward = _ping(
            ["ping", "-I", VXLAN_IF, "-n", "-c", str(PING_COUNT), "-W", "2", PEER_INNER],
            "ping_forward",
        )
        reverse = _ping(
            [
                "ip",
                "netns",
                "exec",
                NAMESPACE,
                "ping",
                "-I",
                PEER_VXLAN_IF,
                "-n",
                "-c",
                str(PING_COUNT),
                "-W",
                "2",
                LOCAL_INNER,
            ],
            "ping_reverse",
        )
        local_after = _counters(None, VXLAN_IF)
        peer_after = _counters(NAMESPACE, PEER_VXLAN_IF)
        metrics = {
            "forward_ping_tx": forward[0],
            "forward_ping_rx": forward[1],
            "reverse_ping_tx": reverse[0],
            "reverse_ping_rx": reverse[1],
            "vyos_vxlan_tx_delta": local_after[0] - local_before[0],
            "vyos_vxlan_rx_delta": local_after[1] - local_before[1],
            "peer_vxlan_tx_delta": peer_after[0] - peer_before[0],
            "peer_vxlan_rx_delta": peer_after[1] - peer_before[1],
        }
        if (
            metrics["forward_ping_tx"] != PING_COUNT
            or metrics["forward_ping_rx"] != PING_COUNT
            or metrics["reverse_ping_tx"] != PING_COUNT
            or metrics["reverse_ping_rx"] != PING_COUNT
            or any(
                value < 2 * PING_COUNT for key, value in metrics.items() if key.endswith("_delta")
            )
        ):
            raise Failed("counter_validation")
    except Failed as exc:
        reason = exc.reason
    except Exception:
        reason = "internal"
    finally:
        if not _cleanup(namespace_created):
            reason = "cleanup"
    return ("FAIL", reason or "internal") if reason else ("PASS", metrics or {})


def marker(status: str, details: dict[str, int] | str) -> str:
    keys = (
        "forward_ping_tx",
        "forward_ping_rx",
        "reverse_ping_tx",
        "reverse_ping_rx",
        "vyos_vxlan_tx_delta",
        "vyos_vxlan_rx_delta",
        "peer_vxlan_tx_delta",
        "peer_vxlan_rx_delta",
    )
    if status == "PASS" and isinstance(details, dict) and set(details) == set(keys):
        if (
            all(type(details[key]) is int for key in keys)
            and all(details[key] == PING_COUNT for key in keys[:4])
            and all(2 * PING_COUNT <= details[key] < 10**10 for key in keys[4:])
        ):
            return "ROSETTA_VXLAN status=PASS " + " ".join(f"{key}={details[key]}" for key in keys)
    reason = details if isinstance(details, str) and details in FAILURES else "internal"
    return f"ROSETTA_VXLAN status=FAIL reason={reason}"


def main() -> int:
    print("\nROSETTA_STARTED", flush=True)
    status, details = probe()
    print("\n" + marker(status, details), flush=True)
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
