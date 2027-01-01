"""One lab-only VyOS router, two private BGP sessions and two prefixes each."""

from __future__ import annotations

import json
import re
import select
import shlex
import subprocess
import sys
import time
import zipfile
from pathlib import Path

from lab.vyos.bgp_limits import peer
from lab.vyos.bgp_transit import probe as base
from lab.vyos.bgp_transit.probe import IMAGE, NAMES, Failed, emit, require, run

PORTS = (
    "set interfaces ethernet eth0 address 192.0.2.101/30",
    "set interfaces ethernet eth0 address 2001:db8:1::1/64",
)
STATES = {
    "before": (False, False),
    "at-limit": (True, True),
    "repeat": (True, True),
    "over4": (False, True),
    "over6": (False, False),
}


def commands():
    path = "examples/vyos-bgp-limits-filtered.set"
    if sys.argv[0] == IMAGE:
        with zipfile.ZipFile(IMAGE) as archive:
            native = archive.read(path).decode("ascii")
    else:
        native = (Path(__file__).resolve().parents[3] / path).read_text("ascii")
    return [*PORTS, *native.splitlines()]


def readback(lines):
    """Return only verified command indexes and the device's quote positions."""
    expected = {tuple(shlex.split(row)): i for i, row in enumerate(commands())}
    result = []
    for line in lines:
        words = tuple(shlex.split(line))
        require(words in expected, "unknown-setting")
        index = expected.pop(words)
        mask = 0
        for i, (token, word) in enumerate(zip(line.split(" "), words, strict=True)):
            require(token in (word, "'" + word + "'"), "unknown-quoting")
            if token != word:
                mask |= 1 << i
        result.append(f"{index}-{mask}")
    require(not expected, "missing-setting")
    return ",".join(result)


def configure():
    rows = [
        "configure || exit 20",
        *(line + " || exit 21" for line in commands()),
        "commit || exit 22",
        "printf '\\nROSETTA_DONE\\n'",
        "exit",
    ]
    require("ROSETTA_DONE" in base.console(rows, "configure", 140), "commit")
    masks = readback(base.read()).split(",")
    for offset in range(0, len(masks), 8):
        emit("read", "initial", ",".join(masks[offset : offset + 8]))
    active = run(["vtysh", "-c", "show running-config"], "backend")
    count = {"4": 0, "6": 0}
    for line in active.splitlines():
        match = re.fullmatch(
            r"neighbor (192\.0\.2\.102|2001:db8:1::2) maximum-prefix 1(?: .*|)", line.strip()
        )
        if match:
            count["6" if ":" in match[1] else "4"] += 1
    emit("step", "backend", count["4"], count["6"])


def diagnostic(child):
    if child.poll() is not None:
        text = child.stdout.readline(80).decode("ascii").strip()
        if re.fullmatch(r"fail-[a-z0-9-]{1,52}", text):
            emit("step", text)
        else:
            emit("step", "peer-ended")
    for version, address in ((4, "192.0.2.102"), (6, "2001:db8:1::2")):
        try:
            table = json.loads(
                run(["vtysh", "-c", "show bgp neighbors " + address + " json"], "diag")
            )
            row = table[address]
            state = row["bgpState"].lower()
            allowed = {"connect", "active", "idle", "established", "opensent", "openconfirm"}
            af = row.get("addressFamilyInfo", {}).get(f"ipv{version}Unicast", {})
            received = int(row["messageStats"]["updatesRecv"])
            accepted = int(af.get("acceptedPrefixCounter", 0))
            emit(
                "step",
                "diag",
                version,
                state if state in allowed else "unknown",
                received,
                accepted,
            )
        except Exception:
            emit("step", "diag", version, "unavailable")


def expected(stage):
    result = []
    for present in STATES[stage]:
        result.extend(
            [
                "1000" if present else "0000",
                "peer" if present else "absent",
                "absent",
                "absent",
                "absent",
            ]
        )
    return result


def exercise(child):
    for stage in STATES:
        if stage != "before":
            child.stdin.write((stage + "\n").encode("ascii"))
            child.stdin.flush()
        require(select.select([child.stdout], [], [], 70)[0], "peer-timeout")
        reply = child.stdout.readline(80).decode("ascii").strip()
        require(re.fullmatch("[a-z0-9-]{1,45}", reply), "peer-message")
        emit("step", "peer-" + reply)
        require(reply == (stage + "-6-1" if stage.startswith("over") else stage), "peer-" + stage)
        deadline = time.monotonic() + 28
        previous = None
        while True:
            values = base.sample()
            if values == expected(stage) and previous == values:
                emit("state", stage, *values)
                break
            if time.monotonic() >= deadline:
                emit("state", stage, *values)
                diagnostic(child)
                raise Failed("routes-" + stage)
            previous = values
            time.sleep(1)
    base.signal(child, "finish")
    require(child.wait(timeout=10) == 0, "peer-exit")


def trial():
    base.preflight()
    require(not base.read(), "baseline")
    emit("step", "baseline")
    configure()
    created = []
    try:
        base.endpoint(
            NAMES[0],
            "eth2",
            "192.0.2.102",
            "2001:db8:1::2",
            "192.0.2.101",
            "2001:db8:1::1",
            created,
        )
        with subprocess.Popen(
            ["ip", "netns", "exec", NAMES[0], "python3", "-I", IMAGE, "peer"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        ) as child:
            try:
                exercise(child)
            finally:
                if child.poll() is None:
                    child.kill()
    finally:
        for name in reversed(created):
            run(["ip", "netns", "delete", name], "cleanup")
    emit("step", "cleanup")


def main():
    if sys.argv[1:]:
        if (
            sys.argv[1:] != ["peer"]
            or sys.argv[0] != IMAGE
            or not Path("/proc/self/ns/net").samefile("/run/netns/" + NAMES[0])
        ):
            return 2
        return peer.worker()
    print("\nROSETTA_STARTED", flush=True)
    try:
        trial()
        emit("pass")
        return 0
    except Failed as exc:
        reason = str(exc) if re.fullmatch(r"[a-z0-9-]{1,64}", str(exc)) else "internal"
    except Exception:
        reason = "internal"
    emit("fail", reason)
    return 1
