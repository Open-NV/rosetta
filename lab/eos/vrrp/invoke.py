"""Exercise one isolated EOS virtual gateway with two guest-local test endpoints."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from lab.eos.campaign import run as campaign
from lab.eos.peer import invoke as peer
from lab.eos.peer import prepare

CANDIDATE = Path(__file__).with_name("candidate.cfg")
DIGEST = "d0311d6202c133c97c9683a9193002110e96f99fe8bb2b1ef6ddc69e93eb8a62"
VIP = "192.0.2.100"
PHYSICAL = "192.0.2.101"
DESTINATION = "198.51.100.2"
STOP = "vrrp 42 disabled"
NAMESPACE = "rosetta-peer"
SECOND = "rosetta-sink"


class Failure(RuntimeError):
    """Fixed failure categories only."""


def checked(cid, *args):
    result = peer.docker("exec", cid, *args, capture_output=True, text=True, timeout=12)
    if result.returncode:
        raise Failure("endpoint command")
    return result.stdout


def endpoints(cid):
    prepare.prepare(cid)
    peer.verify_container(cid)
    if any(
        line.split() and line.split()[0] == SECOND
        for line in checked(cid, "ip", "netns", "list").splitlines()
    ):
        raise Failure("sink exists")
    if checked(cid, "ip", "-4", "-o", "address", "show", "dev", "labacl0").strip():
        raise Failure("sink address")
    commands = [
        ["-n", NAMESPACE, "addr", "del", "192.0.2.102/30", "dev", "labdata0"],
        ["-n", NAMESPACE, "addr", "add", "192.0.2.102/29", "dev", "labdata0"],
        ["netns", "add", SECOND],
        ["link", "set", "dev", "labacl0", "netns", SECOND],
        ["-n", SECOND, "link", "set", "lo", "up"],
        ["-n", SECOND, "addr", "add", DESTINATION + "/30", "dev", "labacl0"],
        ["-n", SECOND, "link", "set", "labacl0", "up"],
        ["-n", SECOND, "route", "add", "192.0.2.96/29", "via", "198.51.100.1", "dev", "labacl0"],
    ]
    for command in commands:
        checked(cid, "ip", *command)
    for ns, device, address in [
        (NAMESPACE, "labdata0", "192.0.2.102/29"),
        (SECOND, "labacl0", DESTINATION + "/30"),
    ]:
        rows = checked(
            cid, "ip", "-n", ns, "-4", "-o", "addr", "show", "scope", "global"
        ).splitlines()
        if len(rows) != 1 or device not in rows[0].split() or address not in rows[0].split():
            raise Failure("endpoint identity")
        if checked(cid, "ip", "-n", ns, "route", "show", "default").strip():
            raise Failure("unexpected default route")


def gateway(cid, via, namespace=NAMESPACE):
    if (namespace, via) not in {
        (NAMESPACE, VIP),
        (NAMESPACE, PHYSICAL),
        ("rosetta-client", VIP),
        ("rosetta-client", PHYSICAL),
        ("rosetta-client", "192.0.2.97"),
    }:
        raise Failure("unknown gateway")
    checked(
        cid,
        "ip",
        "-n",
        namespace,
        "route",
        "replace",
        DESTINATION + "/32",
        "via",
        via,
        "dev",
        "labdata0",
    )
    route = checked(cid, "ip", "-n", namespace, "route", "get", DESTINATION).split()
    if route[:5] != [DESTINATION, "via", via, "dev", "labdata0"]:
        raise Failure("unexpected route")
    checked(cid, "ip", "-n", namespace, "neigh", "flush", "to", via, "dev", "labdata0")


def replies(code, text):
    result = re.findall(
        r"(?m)^2 packets transmitted, ([0-2]) (?:packets )?received, (?:\+\d+ errors, )?\d+% packet loss",
        text,
    )
    if len(result) != 1 or code != (1 if result[0] == "0" else 0):
        raise Failure("unrecognized echo result")
    return int(result[0])


def ping(cid, via, namespace=NAMESPACE):
    gateway(cid, via, namespace)
    proc = peer.docker(
        "exec",
        cid,
        "ip",
        "netns",
        "exec",
        namespace,
        "ping",
        "-n",
        "-c",
        "2",
        "-W",
        "2",
        "-I",
        "labdata0",
        DESTINATION,
        capture_output=True,
        text=True,
        timeout=14,
    )
    return replies(proc.returncode, proc.stdout)


# Columns that are irrelevant to the assertion are retained as placeholders.
HEADER = "interface ? id ver pri time state ? ? ? ? ?".split()
MASTER = f"et1 ? 42 2 120 ? master ? ? {VIP}".split()
CELLS = (set(HEADER + MASTER) - {"?"}) | {
    "backup",
    "initialize",
    "stopped",
    "disabled",
    "3",
    "active",
    "ethernet1",
}


def selected_rows(text):
    """Preserve the shape of the complete table without disclosing arbitrary cells."""
    result = []
    for line in text.splitlines():
        words = line.lower().split()
        if not words or words == ["show", "vrrp", "brief"] or re.fullmatch(r"[-= +]+", line):
            continue
        result.append([word if word in CELLS else "?" for word in words[:14]])
    return result[:6]


def role(rows):
    """This build removes the row on shutdown. An empty CLI response is inconclusive."""
    if rows == [HEADER]:
        return "no-row"
    if rows == [HEADER, MASTER]:
        return "master"
    return "unknown"


def snapshot(cli, lines, disabled):
    text = cli.command("show running-config", "exec", retries=0)
    return validate_readback(text, lines, disabled)


def validate_readback(text, lines, disabled):
    lines = list(lines)
    if disabled:
        lines.insert(lines.index("interface Ethernet2"), "   " + STOP)
    found, missing = campaign.filter_readback(text, lines)
    if missing or len(found) != len(lines):
        raise Failure("candidate readback")
    selected = [
        path
        for path, _ in campaign._scoped_lines(text.splitlines())
        if path[0] == "interface Ethernet1" and path[-1].startswith("vrrp ")
    ]
    expected = [
        ("interface Ethernet1", line.strip()) for line in lines if line.strip().startswith("vrrp ")
    ]
    if sorted(selected) != sorted(expected):
        raise Failure("gateway readback")
    return found


def exercise(cid, record):
    campaign.verify_owned_container(cid)
    if hashlib.sha256(CANDIDATE.read_bytes()).hexdigest() != DIGEST:
        raise Failure("candidate digest")
    lines = CANDIDATE.read_text("ascii").splitlines()
    record["stage"] = "console"
    cli = campaign.CampaignCli(cid, time.monotonic() + 380)
    try:
        cli.command("terminal length 0", "exec", retries=0)
        initial = cli.command("show running-config", "exec", retries=0)
        if campaign.initial_config_conflict(initial, ("192.0.2.10", "198.51.100.", "vrrp 42")):
            raise Failure("preexisting state")
        record["stage"] = "configure"
        cli.command("configure", "global")
        for index, line in enumerate(lines):
            record["candidate_index"] = index
            if index == 1:
                # Both lab endpoints will be moved into private namespaces.
                record["stage"] = "endpoints"
                endpoints(cid)
                record["stage"] = "configure"
            if index and not line.startswith(" ") and index > 1:
                cli.command("exit", "global")
            cli.command(
                line.strip(),
                "global" if index == 0 else "interface",
                retries=6 if index == 0 else 2,
                retry_delay=12 if index == 0 else 3,
            )
        cli.command("end", "exec")
        for phase in ("active", "disabled", "restored"):
            record["stage"] = phase
            state = {}
            record["checks"][phase] = state
            if phase != "active":
                cli.command("configure", "global")
                cli.command("interface Ethernet1", "interface")
                cli.command(STOP if phase == "disabled" else "no " + STOP, "interface")
                cli.command("end", "exec")
            state["readback"] = snapshot(cli, lines, phase == "disabled")
            for i in range(16):
                response = cli.command("show vrrp brief", "exec", retries=0)
                state["role_cells"] = selected_rows(response)
                status = role(state["role_cells"])
                state["role"] = status
                if status == ("no-row" if phase == "disabled" else "master"):
                    break
                time.sleep(1)
            state["direct_before"] = ping(cid, PHYSICAL)
            state["virtual"] = ping(cid, VIP)
            state["direct_after"] = ping(cid, PHYSICAL)
        record["stage"] = "observed"
    finally:
        cli.close()


def complete(record):
    if (
        record.get("candidate_sha256") != DIGEST
        or hashlib.sha256(CANDIDATE.read_bytes()).hexdigest() != DIGEST
        or record.get("network_mode") != "none"
        or record.get("tests_peer_election") is not False
        or "failure" in record
        or record.get("stage") != "observed"
        or not isinstance(record.get("checks"), dict)
        or list(record["checks"]) != ["active", "disabled", "restored"]
    ):
        return False
    lines = CANDIDATE.read_text("ascii").splitlines()
    for phase, state in record["checks"].items():
        disabled = phase == "disabled"
        expected_role = "no-row" if disabled else "master"
        if (
            not isinstance(state, dict)
            or state.get("role") != expected_role
            or role(state.get("role_cells")) != expected_role
        ):
            return False
        readback = state.get("readback")
        try:
            if (
                not isinstance(readback, list)
                or validate_readback("\n".join(readback), lines, disabled) != readback
            ):
                return False
        except (TypeError, Failure, campaign.CampaignError, ValueError):
            return False
        counts = [state.get(k) for k in ("direct_before", "virtual", "direct_after")]
        if not all(type(n) is int for n in counts) or counts != [2, 0 if disabled else 2, 2]:
            return False
    return True


def main(cid, root):
    record = {
        "captured_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "candidate_sha256": DIGEST,
        "network_mode": "none",
        "tests_peer_election": False,
        "stage": "preflight",
        "checks": {},
    }
    try:
        exercise(cid, record)
    except (
        Failure,
        peer.CheckError,
        campaign.CampaignError,
        prepare.SetupError,
        subprocess.SubprocessError,
        OSError,
    ) as exc:
        record["failure"] = str(exc) if isinstance(exc, Failure) else type(exc).__name__
        if isinstance(exc, campaign.StepError):
            record["failure"] = exc.category
            record["reason"] = exc.reason
    record["matched"] = complete(record)
    with (root / "result.json").open("x", encoding="ascii") as stream:
        json.dump(record, stream, indent=2)
        stream.write("\n")
    return int(not record["matched"])


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) != 3:
        sys.exit(2)
    sys.exit(main(sys.argv[1], Path(sys.argv[2])))
