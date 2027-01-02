"""Elect two private cEOS gateways, withdraw each and restore them in reverse order."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
from pathlib import Path

from lab.eos.campaign import run as campaign
from lab.eos.vrrp import invoke as single
from lab.eos.vrrp.invoke import Failure, checked

RUNNER = Path(__file__).resolve().parents[1] / "run.sh"
CLIENT = "rosetta-client"
SIDES = ("left", "right")
ROUTERS = (single.PHYSICAL, "192.0.2.97")
PRIORITIES = (120, 110)
PHASES = {
    "election": ("master", "backup"),
    "takeover": ("no-row", "master"),
    "both-disabled": ("no-row", "no-row"),
    "right-restored": ("no-row", "master"),
    "preemption": ("master", "backup"),
}


def candidate(index):
    if hashlib.sha256(single.CANDIDATE.read_bytes()).hexdigest() != single.DIGEST:
        raise Failure("candidate digest")
    return (
        single.CANDIDATE.read_text("ascii")
        .replace(single.PHYSICAL, ROUTERS[index])
        .replace("priority-level 120", f"priority-level {PRIORITIES[index]}")
        .splitlines()
    )


def verify(cid, side):
    if not re.fullmatch(r"[a-f0-9]{64}", cid) or side not in SIDES:
        raise Failure("container id")
    info = json.loads(subprocess.check_output(["docker", "inspect", cid], timeout=12))[0]
    if (
        info["Id"] != cid
        or info["Name"] != "/opennv-rosetta-lab-vrrp-" + side
        or info["Config"]["Labels"].get("opennv.rosetta.owner") != "lab-eos"
        or info["Config"]["Image"] != "opennv-rosetta-eos:4.35.8M"
        or not info["State"]["Running"]
        or info["HostConfig"]["NetworkMode"] != "none"
        or info["HostConfig"]["Privileged"]
        or info["HostConfig"]["Binds"]
    ):
        raise Failure("container boundary")


@contextmanager
def guest(directory, side):
    directory.mkdir(mode=0o700)
    with (directory / "session.log").open("xb") as log:
        process = subprocess.Popen(
            ["bash", str(RUNNER), "vrrp-" + side],
            stdin=subprocess.PIPE,
            stdout=log,
            stderr=subprocess.STDOUT,
            env={**os.environ, "ROSETTA_CACHE_DIR": str(directory)},
        )
        try:
            yield process
        finally:
            try:
                process.communicate(input=b"stop\n", timeout=45)
            except subprocess.TimeoutExpired:
                process.terminate()
                process.wait(timeout=45)
            if process.returncode != 0 or (directory / "container.id").exists():
                raise Failure(f"inspect private {side} log and cleanup status")


def boot(stack, root):
    capacity = subprocess.check_output(["docker", "info", "--format", "{{.MemTotal}}"], timeout=15)
    if int(capacity) < 7 * (1 << 30):
        raise Failure("insufficient Docker memory")
    procs = [stack.enter_context(guest(root / side, side)) for side in SIDES]
    deadline = time.monotonic() + 410
    while time.monotonic() < deadline:
        if any(p.poll() is not None for p in procs):
            raise Failure("boot")
        if all((root / side / "ready").exists() for side in SIDES):
            ids = []
            for side in SIDES:
                cid = (root / side / "ready").read_text().strip()
                if cid != (root / side / "container.id").read_text().strip():
                    raise Failure("stale id")
                verify(cid, side)
                ids.append(cid)
            return ids
        time.sleep(2)
    raise Failure("guest readiness")


def endpoints(cid, index):
    for ns, port, address in (
        (CLIENT, "labdata0", ("192.0.2.102/29", "192.0.2.98/29")[index]),
        (single.SECOND, "labacl0", single.DESTINATION + "/30"),
    ):
        if ns == CLIENT:
            checked(cid, "ip", "addr", "del", "192.0.2.102/30", "dev", port)
        checked(cid, "ip", "netns", "add", ns)
        checked(cid, "ip", "link", "set", port, "netns", ns)
        checked(cid, "ip", "-n", ns, "link", "set", "lo", "up")
        checked(cid, "ip", "-n", ns, "addr", "add", address, "dev", port)
        checked(cid, "ip", "-n", ns, "link", "set", port, "up")
        rows = checked(
            cid, "ip", "-n", ns, "-4", "-o", "addr", "show", "scope", "global"
        ).splitlines()
        if len(rows) != 1 or address not in rows[0].split() or port not in rows[0].split():
            raise Failure("endpoint identity")
        if checked(cid, "ip", "-n", ns, "route", "show", "default").strip():
            raise Failure("unexpected route")
    checked(
        cid,
        "ip",
        "-n",
        single.SECOND,
        "route",
        "add",
        "192.0.2.96/29",
        "via",
        "198.51.100.1",
        "dev",
        "labacl0",
    )


def configure(cli, cid, index):
    cli.command("terminal length 0", "exec", retries=0)
    initial = cli.command("show running-config", "exec", retries=0)
    if campaign.initial_config_conflict(initial, ("192.0.2.", "198.51.100.", "vrrp 42")):
        raise Failure("existing configuration")
    lines = candidate(index)
    cli.command("configure", "global")
    cli.command(lines[0], "global", retries=6, retry_delay=12)
    endpoints(cid, index)
    for line in lines[1:]:
        if line == "interface Ethernet2":
            cli.command("exit", "global")
        cli.command(line.strip(), "interface")
    cli.command("end", "exec")


def set_disabled(cli, disabled):
    cli.command("configure", "global")
    cli.command("interface Ethernet1", "interface")
    cli.command(("" if disabled else "no ") + single.STOP, "interface")
    cli.command("end", "exec")


def cells(cli):
    response = cli.command("show vrrp brief", "exec", retries=0)
    allowed = single.CELLS | {"110", *ROUTERS}
    rows = []
    for line in response.lower().splitlines():
        words = line.split()
        if words and words != ["show", "vrrp", "brief"] and not re.fullmatch(r"[-= +]+", line):
            rows.append([word if word in allowed else "?" for word in words])
    return rows


def role(rows, index):
    if rows == [single.HEADER]:
        return "no-row"
    if len(rows) == 2 and rows[0] == single.HEADER:
        row = rows[1]
        if (
            len(row) == 10
            and row[:5] == ["et1", "?", "42", "2", str(PRIORITIES[index])]
            and row[-1] == single.VIP
        ):
            if row[6] in ("master", "backup") and row[7:9] == ["?", "?"]:
                return row[6]
    return "unknown"


HOST = "rosetta-host"
VMAC = "00:00:5e:00:01:2a"


def prepare_host(ids):
    # The single client lives on a separate private link in the left guest.
    for cid in ids:
        checked(cid, "ip", "-n", CLIENT, "link", "set", "labdata0", "promisc", "on")
    for command in (
        ["netns", "add", HOST],
        ["-n", CLIENT, "link", "add", "switch0", "type", "veth", "peer", "name", "client0"],
        ["-n", CLIENT, "link", "set", "client0", "netns", HOST],
        ["-n", CLIENT, "link", "set", "switch0", "up"],
        ["-n", HOST, "link", "set", "lo", "up"],
        ["-n", HOST, "link", "set", "client0", "address", "02:00:00:00:00:99"],
        ["-n", HOST, "addr", "add", "192.0.2.99/29", "dev", "client0"],
        ["-n", HOST, "link", "set", "client0", "up"],
        [
            "-n",
            HOST,
            "route",
            "add",
            single.DESTINATION + "/32",
            "via",
            single.VIP,
            "dev",
            "client0",
        ],
    ):
        checked(ids[0], "ip", *command)


def shared_probe(cid, wire, learn):
    """Keep the same gateway MAC after its first successful ARP resolution."""
    route = checked(cid, "ip", "-n", HOST, "route", "get", single.DESTINATION).split()
    if route[:5] != [single.DESTINATION, "via", single.VIP, "dev", "client0"]:
        raise Failure("shared route")
    before = wire.returned()
    ping = single.peer.docker(
        "exec",
        cid,
        "ip",
        "netns",
        "exec",
        HOST,
        "ping",
        "-n",
        "-c",
        "2",
        "-W",
        "2",
        "-s",
        "56",
        "-I",
        "client0",
        single.DESTINATION,
        capture_output=True,
        text=True,
        timeout=12,
    )
    count = single.replies(ping.returncode, ping.stdout)
    after = wire.returned()
    neighbor = checked(
        cid, "ip", "-n", HOST, "neigh", "show", "to", single.VIP, "dev", "client0"
    ).split()
    if (
        "lladdr" not in neighbor
        or VMAC not in neighbor
        or (not learn and "PERMANENT" not in neighbor)
    ):
        raise Failure("virtual MAC lookup")
    if learn:
        checked(
            cid,
            "ip",
            "-n",
            HOST,
            "neigh",
            "replace",
            single.VIP,
            "lladdr",
            VMAC,
            "nud",
            "permanent",
            "dev",
            "client0",
        )
    return {
        "gateway_mac": VMAC,
        "resolution": "learned" if learn else "pinned",
        "replies": count,
        "via": [after[k] - before[k] for k in SIDES],
    }


def probe(cid, index):
    return [single.ping(cid, via, CLIENT) for via in (ROUTERS[index], single.VIP, ROUTERS[index])]


def exercise(ids, clis, pool, wire, record, save):
    prior = (None, None)
    for phase, desired in PHASES.items():
        state = record["checks"][phase] = {}
        for i, side in enumerate(SIDES):
            disabled = desired[i] == "no-row"
            if prior[i] and disabled != (prior[i] == "no-row"):
                set_disabled(clis[i], disabled)
            state[side] = {"readback": single.snapshot(clis[i], candidate(i), disabled)}
        prior = desired
        samples = 0
        for _ in range(24):
            rows = [cells(cli) for cli in clis]
            for i, side in enumerate(SIDES):
                state[side]["before"] = rows[i]
            samples = samples + 1 if tuple(role(r, i) for i, r in enumerate(rows)) == desired else 0
            if samples >= 3:
                break
            time.sleep(1)
        save()
        if samples < 3:
            raise Failure("roles at " + phase)
        start = wire.counts()
        record["client"][phase] = shared_probe(ids[0], wire, phase == "election")
        save()
        results = list(pool.map(probe, ids, range(2)))
        end = wire.counts()
        for i, side in enumerate(SIDES):
            state[side]["replies"] = results[i]
            state[side]["advertisements"] = end[side] - start[side]
            state[side]["after"] = cells(clis[i])
        save()
        print(phase, results, record["client"][phase]["via"], flush=True)


def complete(record, *, require_client=True):
    """Verify the whole ordered experiment, including the all-disabled control."""
    try:
        if (
            record["image"] != "cEOSarm-lab-4.35.8M"
            or set(record) not in ({"image", "utc", "checks"}, {"image", "utc", "checks", "client"})
            or (require_client and "client" not in record)
            or ("client" in record and list(record["client"]) != list(PHASES))
            or list(record["checks"]) != list(PHASES)
        ):
            return False
        for phase, desired in PHASES.items():
            if "client" in record:
                via = [2 if role_name == "master" else 0 for role_name in desired]
                probe = record["client"][phase]
                if (
                    type(probe["replies"]) is not int
                    or any(type(n) is not int for n in probe["via"])
                    or probe
                    != {
                        "replies": sum(via),
                        "via": via,
                        "gateway_mac": VMAC,
                        "resolution": "learned" if phase == "election" else "pinned",
                    }
                ):
                    return False
            state = record["checks"][phase]
            if set(state) != set(SIDES):
                return False
            for i, side in enumerate(SIDES):
                result = state[side]
                master = desired[i] == "master"
                count = result["advertisements"]
                replies = result["replies"]
                lines = result["readback"]
                if (
                    set(result) != {"before", "after", "advertisements", "replies", "readback"}
                    or role(result["before"], i) != desired[i]
                    or role(result["after"], i) != desired[i]
                    or type(count) is not int
                    or (count < 2 if master else count != 0)
                    or replies != [2, 2 if master else 0, 2]
                    or any(type(n) is not int for n in replies)
                    or single.validate_readback(
                        "\n".join(lines), candidate(i), desired[i] == "no-row"
                    )
                    != lines
                ):
                    return False
        return True
    except (KeyError, TypeError, ValueError, IndexError, Failure, campaign.CampaignError):
        return False


def main():
    from lab.eos.vrrp.wire import Wire

    base = Path(os.environ.get("ROSETTA_CACHE_DIR", Path.home() / "Library/Caches/opennv-rosetta"))
    base.mkdir(parents=True, exist_ok=True, mode=0o700)
    root = Path(tempfile.mkdtemp(prefix="vrrp-pair-", dir=base))
    print(root, flush=True)
    record = {
        "image": "cEOSarm-lab-4.35.8M",
        "utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "checks": {},
        "client": {},
    }

    def save():
        (root / "observations.json").write_text(json.dumps(record, indent=2) + "\n")

    with ExitStack() as stack:
        ids = boot(stack, root)
        print("ready", flush=True)
        clis = []
        for cid in ids:
            cli = campaign.CampaignCli(cid, time.monotonic() + 460)
            stack.callback(cli.close)
            clis.append(cli)
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(configure, clis, ids, range(2)))
            prepare_host(ids)
            print("configured", flush=True)
            with Wire(*ids) as wire:
                exercise(ids, clis, pool, wire, record, save)
    if not complete(record):
        raise Failure("incomplete or inconsistent election evidence")


if __name__ == "__main__":
    main()
