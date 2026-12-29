"""One signed live guest, two Ethernet pairs and a Linux 802.3ad peer."""

from __future__ import annotations

import json
import os
import re
import shlex
import sys
import time
import traceback
import zipfile
from pathlib import Path

if __package__:
    from lab.vyos.failover import probe as base_probe
    from lab.vyos.lacp.projection import synchronized

    CANDIDATE = Path(__file__).with_name("candidate.set").read_text("ascii")
else:
    import base_probe
    from projection import synchronized

    with zipfile.ZipFile(Path(__file__).parent) as files:
        CANDIDATE = files.read("candidate.set").decode("ascii")

ALLOWED = """set interfaces bonding bond0 mode 802.3ad
set interfaces bonding bond0 member interface eth0
set interfaces bonding bond0 member interface eth1
set interfaces bonding bond0 address 192.0.2.10/30
set interfaces bonding bond0 lacp-rate fast
set interfaces bonding bond0 min-links 1
set interfaces bonding bond0 hash-policy layer2+3
set system config-management commit-revisions 25
"""
EXPECTED = tuple(tuple(shlex.split(line)) for line in ALLOWED.splitlines())
PEER = base_probe.NAMESPACE
run = base_probe.run
Failed = base_probe.Failed
PHASES = (
    ("both", (0, 1)),
    ("loss0", (1,)),
    ("restored0", (0, 1)),
    ("loss1", (0,)),
    ("restored1", (0, 1)),
)


class TrialError(Exception):
    pass


def preflight():
    if (
        os.geteuid() != 0
        or Path(__file__).parent != Path("/run/rosetta.py")
        or not Path("/opt/vyatta/etc/functions/script-template").is_file()
        or CANDIDATE != ALLOWED
        or not any(
            row.split()[1:3] == ["/run", "tmpfs"]
            for row in Path("/proc/mounts").read_text().splitlines()
        )
    ):
        raise Failed("preflight")
    base_probe.verify_preflight(
        json.loads(run(["ip", "-j", "link", "show"], "preflight_interfaces")),
        json.loads(run(["ip", "-j", "address", "show"], "preflight_addresses")),
        json.loads(run(["ip", "-j", "route", "show", "default"], "preflight_routes")),
        run(["ip", "netns", "list"], "preflight_namespace"),
        json.loads(run(["ip", "-d", "-j", "link", "show"], "preflight_bond")),
    )


def exact_readback(initial, final):
    remaining = base_probe.initial_defaults(initial)
    seen = set()
    for line, words in base_probe._words(final):
        if not base_probe._target(words):
            continue
        if words in remaining:
            remaining.remove(words)
        elif words in EXPECTED and words not in seen and line.isprintable():
            seen.add(words)
        else:
            raise Failed("readback")
    if remaining or seen != set(EXPECTED):
        raise Failed("readback")
    return ",".join("1" for _ in EXPECTED)


def configure():
    if CANDIDATE != ALLOWED:
        raise Failed("preflight")
    launch = ["sudo", "-n", "-u", "vyos", "-g", "vyattacfg", "/bin/vbash", "-s"]
    intro = "unset HISTFILE\nset +o history\nsource /opt/vyatta/etc/functions/script-template\n"
    show = (intro + "run show configuration commands\n").encode("ascii")
    before = run(launch, "readback", stdin=show, timeout=40).splitlines()
    base_probe.initial_defaults(before)
    commands = [
        intro,
        "configure || exit 20",
        *(c + " || exit 21" for c in ALLOWED.splitlines()),
        "commit || exit 22",
        "printf '\\nROSETTA_COMMITTED\\n'",
        "exit",
        "",
    ]
    lines = run(
        launch, "configure", stdin="\n".join(commands).encode("ascii"), timeout=90
    ).splitlines()
    if lines.count("ROSETTA_COMMITTED") != 1:
        raise Failed("commit")
    after = run(launch, "readback", stdin=show, timeout=40).splitlines()
    return exact_readback(before, after)


def peer_setup():
    def ip(*words):
        run(["ip", "-n", PEER, *words], "peer_setup")

    ip("link", "set", "lo", "up")
    ip(
        "link",
        "add",
        "bond0",
        "type",
        "bond",
        "mode",
        "802.3ad",
        "miimon",
        "100",
        "lacp_rate",
        "fast",
    )
    ip("link", "set", "bond0", "address", "02:00:00:20:01:89")
    for dev in base_probe.PEER_PORTS:
        run(["ip", "link", "set", dev, "down"], "peer_setup")
        run(["ip", "link", "set", dev, "netns", PEER], "peer_setup")
        ip("link", "set", dev, "master", "bond0")
        ip("link", "set", dev, "up")
    ip("link", "set", "bond0", "up")
    ip("address", "add", base_probe.PEER_IP + "/30", "dev", "bond0")


def matched(wanted, *, final=False, withdrawn=None):
    status = "/proc/net/bonding/bond0"
    local = run(["cat", status], "bond_baseline")
    peer = run(["ip", "netns", "exec", PEER, "cat", status], "bond_baseline")
    try:
        return synchronized(local, peer, wanted, paired=True, withdrawn=withdrawn)
    except ValueError as exc:
        if final:
            # Export only an assertion line, member counts and two-bit carrier masks.
            lines = [
                frame.lineno
                for frame in traceback.extract_tb(exc.__traceback__)
                if frame.filename.endswith("/projection.py") and frame.name != "_need"
            ]
            values = [lines[-1] if lines else 0]
            for text in (local, peer):
                count = re.search(r"Number of ports:\s*([012])\s", text)
                values.append(int(count[1]) if count else 9)
                states = re.findall(r"MII Status:\s*(up|down)", text)[1:]
                values.append(sum(1 << i for i, state in enumerate(states[:2]) if state == "up"))
            print("ROSETTA_LACP diag", *values, flush=True)
        # A partial LACP exchange can leave one side without an aggregator.
        return False


def sample(wanted):
    states = []
    deadline = time.monotonic() + 45
    while not matched(wanted, withdrawn=states):
        if time.monotonic() >= deadline:
            if matched(wanted, final=True, withdrawn=states):
                break
            raise TrialError("negotiation")
        time.sleep(1)
    for prefix, address in (
        ([], base_probe.PEER_IP),
        (["ip", "netns", "exec", PEER], base_probe.LOCAL_IP),
    ):
        output = run(
            [*prefix, "ping", "-I", "bond0", "-n", "-c", "3", "-W", "2", address],
            "counter_validation",
            timeout=14,
        )
        if base_probe.parse_ping(output) != (3, 3):
            raise TrialError("traffic")
    if not matched(wanted, final=True, withdrawn=states):
        raise TrialError("negotiation")
    return states


def probe():
    created = False
    try:
        preflight()
        mask = configure()
        print("ROSETTA_LACP readback " + mask, flush=True)
        run(["ip", "netns", "add", PEER], "namespace")
        created = True
        peer_setup()
        for stage, wanted in PHASES:
            if stage != "both":
                print("ROSETTA_LACP carrier " + stage, flush=True)
            states = sample(wanted)
            print("ROSETTA_LACP " + stage + " 3 3", *states, flush=True)
    finally:
        if not base_probe._cleanup(created):
            raise TrialError("peer_cleanup")


def main():
    print("\nROSETTA_STARTED", flush=True)
    try:
        probe()
    except Failed as error:
        reason = error.reason
    except TrialError as error:
        reason = (
            str(error) if str(error) in {"negotiation", "traffic", "peer_cleanup"} else "internal"
        )
    except Exception:  # noqa: BLE001 - never emit guest errors on the serial channel
        reason = "internal"
    else:
        print("ROSETTA_LACP pass", flush=True)
        return 0
    print("ROSETTA_LACP fail " + reason, flush=True)
    return 1


if __name__ == "__main__":
    sys.exit(main())
