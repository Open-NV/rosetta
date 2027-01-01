"""Isolate eBGP policy activation from prefix-limit enforcement on one VyOS guest."""

from __future__ import annotations

import json
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

from lab.vyos.bgp_limits import policy_peer, probe
from lab.vyos.bgp_transit import probe as base
from lab.vyos.bgp_transit.probe import IMAGE, NAMES, Failed, emit, require, run

REQUIRE_POLICY = "set protocols bgp parameters ebgp-requires-policy"
PHASES = ("default", "required", "import4", "import46")
PEERS = {4: "192.0.2.102", 6: "2001:db8:1::2"}


def phases():
    """Use only the two real import filters from the verified IOS XE translation."""
    rows = probe.commands()
    baseline = [
        line for line in rows if not line.startswith("set policy ") and " route-map " not in line
    ]
    imports = {
        version: [
            line for line in rows if f"CUSTOMER-V{version} " in line or f"IN-V{version}" in line
        ]
        for version in (4, 6)
    }
    require(len(baseline) == 8 and all(len(part) == 7 for part in imports.values()), "inputs")
    required = [*baseline, REQUIRE_POLICY]
    ipv4 = required + imports[4]
    return dict(zip(PHASES, (baseline, required, ipv4, ipv4 + imports[6]), strict=True))


def configure(phase, before, planned):
    require(planned[: len(before)] == before, "unexpected-change")
    rows = [
        "configure || exit 20",
        *(line + " || exit 21" for line in planned[len(before) :]),
        "commit || exit 22",
        "printf '\\nROSETTA_DONE\\n'",
        "exit",
    ]
    require("ROSETTA_DONE" in base.console(rows, "configure", 140), "commit")
    expected = {tuple(shlex.split(row)): i for i, row in enumerate(planned)}
    saved = []
    for line in base.read():
        words = tuple(shlex.split(line))
        require(words in expected, "unknown-setting")
        mask = 0
        for i, (word, token) in enumerate(zip(words, line.split(" "), strict=True)):
            require(token in (word, "'" + word + "'"), "unknown-quoting")
            if token != word:
                mask |= 1 << i
        saved.append(f"{expected.pop(words)}-{mask}")
    require(not expected, "missing-setting")
    for i in range(0, len(saved), 8):
        emit("read", phase, ",".join(saved[i : i + 8]))
    active = run(["vtysh", "-c", "show running-config"], "backend")
    settings = [line.strip() for line in active.splitlines()]
    flags = [settings.count(s) for s in ("bgp ebgp-requires-policy", "no bgp ebgp-requires-policy")]
    limits = [
        sum(
            bool(re.fullmatch(f"neighbor {re.escape(address)} maximum-prefix 1(?: .*)?", line))
            for line in settings
        )
        for address in PEERS.values()
    ]
    emit("step", "backend", phase, *flags, *limits)


def counters(row, version):
    """Expose only fixed flags and numbers from the known lab address family."""
    af = row.get("addressFamilyInfo", {}).get(f"ipv{version}Unicast", {})
    return (
        int(row.get("bgpState") == "Established"),
        int(row.get("messageStats", {}).get("updatesRecv", -1)),
        int(af.get("acceptedPrefixCounter", -1)),
        int("inboundEbgpRequiresPolicy" in af),
        int("outboundEbgpRequiresPolicy" in af),
        int(af.get("routeMapForIncomingAdvertisements") == f"IN-V{version}"),
        int("routeMapForOutgoingAdvertisements" in af),
    )


def observe(stage):
    for version, address in PEERS.items():
        data = json.loads(run(["vtysh", "-c", f"show bgp neighbors {address} json"], "neighbor"))
        emit("counts", stage, version, *counters(data.get(address, {}), version))
    emit("state", stage, *base.sample())


def settle_empty():
    deadline = time.monotonic() + 30
    while base.sample() != probe.expected("before"):
        require(time.monotonic() < deadline, "withdrawal")
        time.sleep(1)


def session(phase, child):
    base.signal(child, "before")
    observe("before")
    base.signal(child, "at-limit")
    # Always wait, even when we expect no route. An empty table at t=0 proves nothing.
    time.sleep(10)
    observe("at-limit")
    base.signal(child, "repeat")
    time.sleep(8)
    observe("repeat")
    output, _ = child.communicate(b"finish\n", timeout=15)
    events = output.decode("ascii").splitlines()
    require(child.returncode == 0 and len(events) == 3 and events[-1] == "finish", "peer-exit")
    for version, line in zip((4, 6), events[:2], strict=True):
        require(re.fullmatch(f"replies-{version}-[a-z0-9,-]{{1,138}}", line), "reply-format")
        emit("step", line)
    emit("step", "peer-finish")
    settle_empty()
    emit("step", "disconnected", phase)


def trial(selected):
    base.preflight()
    require(not base.read(), "baseline")
    emit("step", "baseline")
    created = []
    try:
        previous = []
        inputs = phases()
        for phase in selected:
            planned = inputs[phase]
            emit("step", "phase", phase)
            configure(phase, previous, planned)
            if not previous:
                base.endpoint(
                    NAMES[0], "eth2", PEERS[4], PEERS[6], "192.0.2.101", "2001:db8:1::1", created
                )
            previous = planned
            time.sleep(3)
            with subprocess.Popen(
                ["ip", "netns", "exec", NAMES[0], "python3", "-I", IMAGE, "peer"],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            ) as child:
                try:
                    session(phase, child)
                finally:
                    if child.poll() is None:
                        child.kill()
    finally:
        for name in reversed(created):
            run(["ip", "netns", "delete", name], "cleanup")
    emit("step", "cleanup")


def main(selected=PHASES):
    if sys.argv[1:]:
        if (
            sys.argv[1:] != ["peer"]
            or sys.argv[0] != IMAGE
            or not Path("/proc/self/ns/net").samefile("/run/netns/" + NAMES[0])
        ):
            return 2
        return policy_peer.worker()
    print("\nROSETTA_STARTED", flush=True)
    try:
        trial(selected)
        emit("pass")
        return 0
    except Failed as exc:
        reason = str(exc) if re.fullmatch(r"[a-z0-9-]{1,64}", str(exc)) else "internal"
    except Exception:
        reason = "internal"
    emit("fail", reason)
    return 1
