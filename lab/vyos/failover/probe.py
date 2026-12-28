#!/usr/bin/env python3
"""Bounded active-backup failover probe inside one isolated VyOS guest."""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

NAMESPACE = "rosetta-failover-peer"
BRIDGE = "rosetta-peer-br"
BOND = "bond0"
MEMBERS = ("eth0", "eth1")
PEER_PORTS = ("eth2", "eth3")
ETHERNET = MEMBERS + PEER_PORTS
MACS = {
    "eth0": "52:54:00:12:34:56",
    "eth1": "52:54:00:12:34:57",
    "eth2": "52:54:00:12:34:58",
    "eth3": "52:54:00:12:34:59",
}
PEER_IP = "192.0.2.9"
LOCAL_IP = "192.0.2.10"
PING_COUNT = 3
CANDIDATE = """set interfaces bonding bond0 mode active-backup
set interfaces bonding bond0 member interface eth0
set interfaces bonding bond0 member interface eth1
set interfaces bonding bond0 address 192.0.2.10/30
set interfaces bonding bond0 description 'OpenNV isolated active-backup bond'
set system config-management commit-revisions 25
set system config-management commit-confirm action reload
"""
EXPECTED = tuple(tuple(shlex.split(line)) for line in CANDIDATE.splitlines())
FAILURES = frozenset(
    {
        "preflight",
        "preflight_interfaces",
        "preflight_addresses",
        "preflight_routes",
        "preflight_namespace",
        "preflight_bond",
        "namespace",
        "peer_setup",
        "configure",
        "commit",
        "readback",
        "bond_baseline",
        "ping_base",
        "member_down",
        "switch_timeout",
        "ping_down",
        "member_restore",
        "ping_restore",
        "cleanup",
        "counter_validation",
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
            if reason == "configure" and result.returncode == 22:
                raise Failed("commit")
            raise Failed(reason)
        return result.stdout.decode("ascii", errors="strict")
    except (OSError, subprocess.TimeoutExpired, UnicodeError):
        raise Failed(reason) from None


def verify_preflight(links, addresses, routes, namespaces, detailed_links) -> None:
    names = [row.get("ifname") for row in links if isinstance(row, dict)]
    if len(names) != len(links) or len(names) != len(set(names)):
        raise Failed("preflight_interfaces")
    by_name = {row.get("ifname"): row for row in links if isinstance(row, dict)}
    ethernet = {name for name in by_name if isinstance(name, str) and name.startswith("eth")}
    if ethernet != set(ETHERNET):
        raise Failed("preflight_interfaces")
    for name in ETHERNET:
        mac = by_name[name].get("address", "")
        if not isinstance(mac, str) or mac.lower() != MACS[name]:
            raise Failed("preflight_interfaces")
    if not isinstance(addresses, list):
        raise Failed("preflight_addresses")
    for row in addresses:
        if not isinstance(row, dict) or row.get("ifname") not in ETHERNET:
            continue
        addr_info = row.get("addr_info", [])
        if not isinstance(addr_info, list):
            raise Failed("preflight_addresses")
        for item in addr_info:
            if not isinstance(item, dict):
                raise Failed("preflight_addresses")
            if item.get("family") == "inet" or (
                item.get("family") == "inet6" and item.get("scope") != "link"
            ):
                raise Failed("preflight_addresses")
    if not isinstance(routes, list):
        raise Failed("preflight_routes")
    for route in routes:
        if (
            not isinstance(route, dict)
            or route.get("type") not in {"unreachable", "prohibit", "blackhole"}
            or {"dev", "gateway", "nexthops"} & route.keys()
        ):
            raise Failed("preflight_routes")
    if any(line.split()[:1] == [NAMESPACE] for line in namespaces.splitlines()):
        raise Failed("preflight_namespace")
    if not isinstance(detailed_links, list):
        raise Failed("preflight_bond")
    detailed_names = [row.get("ifname") for row in detailed_links if isinstance(row, dict)]
    if len(detailed_names) != len(set(detailed_names)):
        raise Failed("preflight_bond")
    for row in detailed_links:
        if not isinstance(row, dict):
            raise Failed("preflight_bond")
        if row.get("ifname") in {BOND, BRIDGE}:
            raise Failed("preflight_bond")
        info = row.get("linkinfo", {})
        if isinstance(info, dict) and info.get("info_kind") == "bond":
            raise Failed("preflight_bond")


def _target(words: tuple[str, ...]) -> bool:
    return (
        words[:3] == ("set", "interfaces", "bonding")
        or (words[:3] == ("set", "interfaces", "ethernet") and len(words) >= 4)
        or words[:3] == ("set", "system", "config-management")
    )


def _words(lines):
    for line in lines:
        try:
            yield line, tuple(shlex.split(line))
        except ValueError:
            if line.lstrip().startswith(
                (
                    "set interfaces bonding ",
                    "set interfaces ethernet ",
                    "set system config-management ",
                )
            ):
                raise Failed("readback") from None


def initial_defaults(lines) -> set[tuple[str, ...]]:
    defaults: set[tuple[str, ...]] = set()
    ports: set[str] = set()
    revision_defaults = 0
    for _, words in _words(lines):
        if not _target(words):
            continue
        if words[:3] == ("set", "system", "config-management"):
            if (
                len(words) == 5
                and words[3] == "commit-revisions"
                and words[4].isdigit()
                and 1 <= int(words[4]) <= 65535
            ):
                revision_defaults += 1
                if revision_defaults > 1:
                    raise Failed("preflight_interfaces")
                continue
            raise Failed("preflight_interfaces")
        if words[:3] != ("set", "interfaces", "ethernet") or len(words) < 4:
            raise Failed("preflight_interfaces")
        name = words[3]
        if name not in ETHERNET or name in ports:
            raise Failed("preflight_interfaces")
        if len(words) == 4:
            pass
        elif len(words) == 6 and words[4] == "hw-id" and words[5].lower() == MACS[name]:
            pass
        else:
            raise Failed("preflight_interfaces")
        ports.add(name)
        defaults.add(words)
    if ports != set(ETHERNET) or len({len(item) for item in defaults}) != 1:
        raise Failed("preflight_interfaces")
    return defaults


def encode_readback(lines, initial=()) -> str:
    defaults = initial_defaults(initial)
    observed: set[tuple[str, ...]] = set()
    for line, words in _words(lines):
        if not _target(words):
            continue
        if words in defaults:
            defaults.remove(words)
            continue
        if words not in EXPECTED or words in observed or not line.isprintable():
            raise Failed("readback")
        observed.add(words)
    if defaults or observed != set(EXPECTED):
        raise Failed("readback")
    return ",".join("1" for _ in EXPECTED)


def parse_ping(output: str) -> tuple[int, int]:
    match = re.search(r"(?m)^([0-9]+) packets transmitted, ([0-9]+) received,", output)
    if not match:
        raise ValueError("ping-summary-unavailable")
    return int(match[1]), int(match[2])


def parse_bond_status(output: str) -> tuple[str, dict[str, str]]:
    modes = re.findall(r"(?m)^Bonding Mode:.*\(active-backup\)\s*$", output)
    active = re.findall(r"(?m)^Currently Active Slave: (eth[0-9]+)\s*$", output)
    sections = re.split(r"(?m)(?=^Slave Interface: )", output)
    slaves = []
    for section in sections:
        if not section.startswith("Slave Interface: "):
            continue
        name = re.search(r"(?m)^Slave Interface: (eth[0-9]+)\s*$", section)
        mii = re.search(r"(?m)^MII Status: (up|down)\s*$", section)
        if not name or not mii:
            raise ValueError("invalid-bond-status")
        slaves.append((name[1], mii[1]))
    states = dict(slaves)
    if (
        len(modes) != 1
        or len(active) != 1
        or len(slaves) != len(MEMBERS)
        or set(states) != set(MEMBERS)
        or active[0] not in MEMBERS
    ):
        raise ValueError("invalid-bond-status")
    return active[0], states


def _link_flags(interface: str, namespace: str | None = None) -> set[str]:
    command = ["ip"]
    if namespace:
        command += ["-n", namespace]
    command += ["-j", "link", "show", "dev", interface]
    try:
        rows = json.loads(run(command, "peer_setup"))
    except (ValueError, TypeError, json.JSONDecodeError):
        raise Failed("peer_setup") from None
    if not isinstance(rows, list) or len(rows) != 1 or rows[0].get("ifname") != interface:
        raise Failed("peer_setup")
    flags = rows[0].get("flags")
    if not isinstance(flags, list) or not all(isinstance(item, str) for item in flags):
        raise Failed("peer_setup")
    return set(flags)


def _bond_status() -> tuple[str, dict[str, str]]:
    try:
        return parse_bond_status(Path("/proc/net/bonding/bond0").read_text(encoding="ascii"))
    except (OSError, UnicodeError, ValueError):
        raise Failed("bond_baseline") from None


def _wait_active(
    expected: str | None = None, different_from: str | None = None
) -> tuple[str, dict[str, str]]:
    deadline = time.monotonic() + 8.0
    while time.monotonic() < deadline:
        try:
            active, states = _bond_status()
        except Failed:
            time.sleep(0.2)
            continue
        if (
            expected is not None
            and active == expected
            and all(states[name] == "up" for name in MEMBERS)
        ):
            return active, states
        if (
            expected is None
            and different_from is None
            and all(states[name] == "up" for name in MEMBERS)
        ):
            return active, states
        if different_from is not None and active in MEMBERS and active != different_from:
            if states.get(active) == "up" and states.get(different_from) == "down":
                return active, states
        time.sleep(0.2)
    raise Failed("switch_timeout")


def _ping(reason: str) -> tuple[int, int]:
    try:
        result = subprocess.run(
            ["ping", "-I", BOND, "-n", "-c", str(PING_COUNT), "-W", "2", PEER_IP],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=12,
            check=False,
            env=_env(),
        )
        tx, rx = parse_ping(result.stdout.decode("ascii", errors="strict"))
        if result.returncode or tx != PING_COUNT or rx != PING_COUNT:
            raise Failed(reason)
        return tx, rx
    except (OSError, subprocess.TimeoutExpired, UnicodeError, ValueError):
        raise Failed(reason) from None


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
    links = json.loads(run(["ip", "-j", "link", "show"], "preflight_interfaces"))
    addresses = json.loads(run(["ip", "-j", "address", "show"], "preflight_addresses"))
    routes = json.loads(run(["ip", "-j", "route", "show", "default"], "preflight_routes"))
    namespaces = run(["ip", "netns", "list"], "preflight_namespace")
    detailed = json.loads(run(["ip", "-d", "-j", "link", "show"], "preflight_bond"))
    verify_preflight(links, addresses, routes, namespaces, detailed)


def configure_and_readback() -> str:
    launch = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]
    initial_script = (
        "unset HISTFILE\nsource /opt/vyatta/etc/functions/script-template\n"
        "run show configuration commands\n"
    )
    initial = run(launch, "readback", stdin=initial_script.encode("ascii"), timeout=40).splitlines()
    initial_defaults(initial)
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
    result = run(
        launch, "configure", stdin=("\n".join(commands) + "\n").encode("ascii"), timeout=90
    )
    if result.splitlines().count("ROSETTA_SETUP_OK") != 1:
        raise Failed("configure")
    if result.splitlines().count("ROSETTA_COMMIT_OK") != 1:
        raise Failed("commit")
    output = run(launch, "readback", stdin=initial_script.encode("ascii"), timeout=40)
    return encode_readback(output.splitlines(), initial)


def setup_peer(namespace_created: list[bool]) -> None:
    run(["ip", "netns", "add", NAMESPACE], "namespace")
    namespace_created[0] = True
    for interface in PEER_PORTS:
        run(["ip", "link", "set", "dev", interface, "netns", NAMESPACE], "namespace")
    run(["ip", "-n", NAMESPACE, "link", "set", "lo", "up"], "peer_setup")
    run(
        ["ip", "-n", NAMESPACE, "link", "add", "name", BRIDGE, "type", "bridge", "stp_state", "0"],
        "peer_setup",
    )
    for interface in PEER_PORTS:
        run(
            ["ip", "-n", NAMESPACE, "link", "set", "dev", interface, "master", BRIDGE], "peer_setup"
        )
        run(["ip", "-n", NAMESPACE, "link", "set", "dev", interface, "up"], "peer_setup")
    run(["ip", "-n", NAMESPACE, "address", "add", PEER_IP + "/30", "dev", BRIDGE], "peer_setup")
    run(["ip", "-n", NAMESPACE, "link", "set", "dev", BRIDGE, "up"], "peer_setup")
    rows = json.loads(run(["ip", "-n", NAMESPACE, "-j", "link", "show"], "peer_setup"))
    by_name = {row.get("ifname"): row for row in rows if isinstance(row, dict)}
    if set(by_name) != {"lo", BRIDGE, *PEER_PORTS}:
        raise Failed("peer_setup")
    bridge_index = by_name[BRIDGE].get("ifindex")
    if not isinstance(bridge_index, int) or any(
        by_name[name].get("master") not in {BRIDGE, bridge_index} for name in PEER_PORTS
    ):
        raise Failed("peer_setup")
    if any("UP" not in _link_flags(name, NAMESPACE) for name in (BRIDGE, *PEER_PORTS)):
        raise Failed("peer_setup")
    addrs = json.loads(
        run(["ip", "-n", NAMESPACE, "-j", "address", "show", "dev", BRIDGE], "peer_setup")
    )
    found = [
        f"{item.get('local')}/{item.get('prefixlen')}"
        for row in addrs
        for item in row.get("addr_info", [])
        if item.get("family") == "inet"
    ]
    if found != [PEER_IP + "/30"]:
        raise Failed("peer_setup")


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


def probe() -> tuple[str, dict[str, int] | str]:
    created = [False]
    failed_member = None
    reason = None
    metrics = None
    try:
        preflight()
        readback = configure_and_readback()
        print("ROSETTA_FAILOVER_READBACK " + readback, flush=True)
        setup_peer(created)
        active, states = _wait_active()
        if set(states) != set(MEMBERS) or any(states[name] != "up" for name in MEMBERS):
            raise Failed("bond_baseline")
        base = _ping("ping_base")
        print(f"ROSETTA_FAILOVER_STAGE base {base[0]} {base[1]}", flush=True)
        standby = next(name for name in MEMBERS if name != active)
        failed_member = active
        run(["ip", "link", "set", "dev", failed_member, "down"], "member_down")
        new_active, changed_states = _wait_active(different_from=failed_member)
        if new_active != standby:
            raise Failed("switch_timeout")
        down = _ping("ping_down")
        print(f"ROSETTA_FAILOVER_STAGE down {down[0]} {down[1]}", flush=True)
        print("ROSETTA_FAILOVER_SWITCHED", flush=True)
        run(["ip", "link", "set", "dev", failed_member, "up"], "member_restore")
        _wait_active(expected=new_active)
        _, restored_states = _bond_status()
        if any(restored_states[name] != "up" for name in MEMBERS):
            raise Failed("member_restore")
        if "UP" not in _link_flags(failed_member):
            raise Failed("member_restore")
        restored = _ping("ping_restore")
        print(f"ROSETTA_FAILOVER_STAGE restore {restored[0]} {restored[1]}", flush=True)
        failed_member = None
        metrics = {
            "base_tx": base[0],
            "base_rx": base[1],
            "down_tx": down[0],
            "down_rx": down[1],
            "restore_tx": restored[0],
            "restore_rx": restored[1],
            "switched": 1,
            "restored": 1,
        }
        if any(
            metrics[key] != PING_COUNT
            for key in ("base_tx", "base_rx", "down_tx", "down_rx", "restore_tx", "restore_rx")
        ):
            raise Failed("counter_validation")
    except Failed as exc:
        reason = exc.reason
    except Exception:
        reason = "internal"
    finally:
        if failed_member:
            try:
                run(["ip", "link", "set", "dev", failed_member, "up"], "member_restore")
            except Failed:
                reason = "member_restore"
        if not _cleanup(created[0]):
            reason = "cleanup"
    return ("FAIL", reason or "internal") if reason else ("PASS", metrics or {})


def marker(status: str, details: dict[str, int] | str) -> str:
    keys = (
        "base_tx",
        "base_rx",
        "down_tx",
        "down_rx",
        "restore_tx",
        "restore_rx",
        "switched",
        "restored",
    )
    if status == "PASS" and isinstance(details, dict) and set(details) == set(keys):
        if (
            all(type(details[key]) is int for key in keys)
            and all(details[key] == PING_COUNT for key in keys[:6])
            and details["switched"] == details["restored"] == 1
        ):
            return "ROSETTA_FAILOVER status=PASS " + " ".join(
                f"{key}={details[key]}" for key in keys
            )
    reason = details if isinstance(details, str) and details in FAILURES else "internal"
    return f"ROSETTA_FAILOVER status=FAIL reason={reason}"


def main() -> int:
    # A serial shell can end its redraw with CR and no LF. Start a distinct line
    # so the terminal reader never needs to match within an echoed command.
    print("\nROSETTA_STARTED", flush=True)
    status, details = probe()
    print("\n" + marker(status, details), flush=True)
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
