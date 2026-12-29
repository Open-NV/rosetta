"""Two internal namespaces test a routed port-channel in a single owned cEOS guest."""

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

PLAN = "eos-lacp-peer-v1"
NEAR = "rosetta-lacp"
FAR = "rosetta-far"
PORTS = ("labsw2", "labsw3")
BOND_MAC = "02:00:00:17:00:01"


def execute(cid, *args, allow_loss=False):
    p = peer.docker("exec", cid, *args, text=True, capture_output=True, timeout=14)
    if p.returncode and not (allow_loss and p.returncode == 1):
        raise peer.CheckError(f"guest step {args[0]} failed ({p.returncode})")
    return p.stdout


def setup(cid):
    campaign.verify_owned_container(cid)
    if any(
        line.split()[0] in {NEAR, FAR}
        for line in execute(cid, "ip", "netns", "list").splitlines()
        if line.strip()
    ):
        raise peer.CheckError("peer namespace already present")
    for dev in (*PORTS, "labsw4"):
        detail = execute(cid, "ip", "-d", "-o", "link", "show", "dev", dev)
        if dev + "@" not in detail or "veth" not in detail or " master " in detail:
            raise peer.CheckError("expected a dedicated peer veth")
    for ns in (NEAR, FAR):
        execute(cid, "ip", "netns", "add", ns)
        execute(cid, "ip", "-n", ns, "link", "set", "lo", "up")
    execute(
        cid,
        "ip",
        "-n",
        NEAR,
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
    execute(cid, "ip", "-n", NEAR, "link", "set", "bond0", "address", BOND_MAC)
    for dev in (*PORTS, "labsw4"):
        ns = NEAR if dev in PORTS else FAR
        execute(cid, "ip", "link", "set", dev, "down")
        execute(cid, "ip", "link", "set", dev, "netns", ns)
        if ns == NEAR:
            execute(cid, "ip", "-n", ns, "link", "set", dev, "master", "bond0")
        execute(cid, "ip", "-n", ns, "link", "set", dev, "up")
    execute(cid, "ip", "-n", NEAR, "link", "set", "bond0", "up")
    for ns, dev, address, subnet, via in (
        (NEAR, "bond0", "192.0.2.106/30", "198.51.100.0/30", "192.0.2.105"),
        (FAR, "labsw4", "198.51.100.2/30", "192.0.2.104/30", "198.51.100.1"),
    ):
        execute(cid, "ip", "-n", ns, "addr", "add", address, "dev", dev)
        execute(cid, "ip", "-n", ns, "route", "add", subnet, "via", via, "dev", dev)
    campaign.verify_owned_container(cid)


def bond_text(cid):
    return execute(cid, "ip", "netns", "exec", NEAR, "cat", "/proc/net/bonding/bond0")


PHASES = (
    ("both", (), (2, 3)),
    ("loss-2", ((2, "down"),), (3,)),
    ("rejoin-2", ((2, "up"),), (2, 3)),
    ("loss-3", ((3, "down"),), (2,)),
    ("all-down", ((2, "down"),), ()),
    ("restored", ((2, "up"), (3, "up")), (2, 3)),
)
STATE = dict(
    activity=True,
    timeout=True,
    aggregation=True,
    synchronization=True,
    collecting=True,
    distributing=True,
    defaulted=False,
    expired=False,
)
PRIORITY = {2: 4096, 3: 8192}


def require(ok, reason):
    if not ok:
        raise peer.CheckError(reason)


def project_eos(internal, partner, link, wanted):
    """Return selected, mutually consistent state only. Never retain chassis identifiers."""
    try:
        status = link["interfaceStatuses"]["Port-Channel17"]
        require(
            status["vlanInformation"]["interfaceMode"] == "routed", "port channel is not routed"
        )
        state = status["lineProtocolStatus"]
        require(
            state == ("up" if wanted else "lowerLayerDown"), "unexpected aggregate line protocol"
        )
        require(
            status["linkStatus"] == ("connected" if wanted else "notconnect"),
            "unexpected aggregate link status",
        )
        require(
            bool(re.fullmatch(r"6000,(?:[0-9a-f]{2}-){5}[0-9a-f]{2}", internal["systemId"], re.I)),
            "unexpected actor priority",
        )
        selected = {}
        for role, output in [("actor", internal), ("partner", partner)]:
            groups = output["portChannels"]
            require(set(groups) == {"Port-Channel17"}, "unexpected LACP group")
            rows = groups["Port-Channel17"]["interfaces"]
            require(set(rows) <= {"Ethernet2", "Ethernet3"}, "unexpected LACP member")
            up = []
            for key, item in rows.items():
                n = int(key[-1])
                bits = item[role + "PortState"]
                require(
                    isinstance(bits, dict) and all(type(bits[k]) is bool for k in STATE),
                    "invalid state bits",
                )
                if n not in wanted:
                    require(
                        item["actorPortStatus"] != "bundled"
                        and not (bits["collecting"] or bits["distributing"]),
                        "inactive port is still forwarding",
                    )
                    continue
                require(
                    item["actorPortStatus"] == "bundled" and bits == STATE,
                    "LACP member not synchronized",
                )
                require(
                    item["partnerSystemId"] == "FFFF," + BOND_MAC.replace(":", "-"),
                    "wrong LACP peer",
                )
                require(
                    item[role + "PortId"] == (n if role == "actor" else n - 1),
                    "unexpected member identity",
                )
                require(
                    item[role + "PortPriority"] == (PRIORITY[n] if role == "actor" else 255),
                    "unexpected member priority",
                )
                require(
                    item[role + "OperKey"] == ("0x0011" if role == "actor" else "0x000f"),
                    "unexpected LACP key",
                )
                up.append(n)
            require(sorted(up) == list(wanted), "unexpected synchronized member set")
            selected[role] = sorted(up)
        return {
            "line_protocol": state,
            "actor_collecting_distributing": selected["actor"],
            "partner_collecting_distributing": selected["partner"],
        }
    except (KeyError, TypeError, AttributeError, ValueError) as exc:
        raise peer.CheckError("unexpected LACP JSON shape") from exc


def project_bond(text, wanted):
    prefix, *parts = text.split("Slave Interface: ")
    require(
        "Bonding Mode: IEEE 802.3ad Dynamic link aggregation" in prefix
        and "LACP rate: fast" in prefix,
        "bond mode",
    )
    require("System MAC address: " + BOND_MAC in prefix, "bond identity")
    require(len(parts) == 2 and {p.splitlines()[0] for p in parts} == set(PORTS), "bond membership")
    require(("MII Status: " + ("up" if wanted else "down")) in prefix, "bond carrier")
    if wanted:
        require(
            f"Number of ports: {len(wanted)}\n" in prefix and "Partner Key: 17\n" in prefix,
            "bond aggregator",
        )
    active = []
    for part in parts:
        name = part.splitlines()[0]
        n = int(name[-1])
        if n not in wanted:
            require("MII Status: down\n" in part, "withdrawn member still up")
            continue
        require("MII Status: up\n" in part, "active member has no carrier")
        require(
            re.findall(r"port state: (\d+)", part) == ["63", "63"],
            "Linux collecting and distributing",
        )
        require(
            re.findall(r"system priority: (\d+)", part) == ["65535", "24576"],
            "Linux system priorities",
        )
        require(
            re.findall(r"port number: (\d+)", part) == [str(n - 1), str(n)], "Linux port linkage"
        )
        require(
            re.findall(r"port priority: (\d+)", part) == ["255", str(PRIORITY[n])],
            "Linux port priorities",
        )
        active.append(n)
    return sorted(active)


def snapshot(cid, wanted):
    def query(name):
        try:
            return json.loads(execute(cid, "Cli", "-p", "15", "-c", name + " | json"))
        except ValueError:
            raise peer.CheckError("invalid operational response") from None

    state = project_eos(
        query("show lacp internal"),
        query("show lacp peer"),
        query("show interfaces Port-Channel17 status"),
        wanted,
    )
    state["linux_collecting_distributing"] = project_bond(bond_text(cid), wanted)
    return state


def wait_for(cid, wanted, deadline=42):
    end = time.monotonic() + deadline
    while True:
        try:
            return snapshot(cid, wanted)
        except peer.CheckError:
            if time.monotonic() >= end:
                raise
            time.sleep(2)


def ping(cid, ns, dev, address):
    text = execute(
        cid,
        "ip",
        "netns",
        "exec",
        ns,
        "ping",
        "-n",
        "-c",
        "3",
        "-W",
        "1",
        "-I",
        dev,
        address,
        allow_loss=True,
    )
    hits = re.findall(r"^3 packets transmitted, (\d+) (?:packets )?received,", text, re.M)
    require(len(hits) == 1 and hits[0] in ("0", "1", "2", "3"), "missing ICMP result")
    return int(hits[0])


def exercise(cid):
    observations = []
    for phase, changes, wanted in PHASES:
        print("phase", phase, flush=True)
        campaign.verify_owned_container(cid)
        for n, status in changes:
            execute(cid, "ip", "-n", NEAR, "link", "set", f"labsw{n}", status)
        before = wait_for(cid, wanted)
        state = dict(before)
        state["phase"] = phase
        state["far_to_bond"] = ping(cid, FAR, "labsw4", "192.0.2.106")
        if wanted:
            state["bond_to_far"] = ping(cid, NEAR, "bond0", "198.51.100.2")
        else:
            state["far_to_gateway"] = ping(cid, FAR, "labsw4", "198.51.100.1")
        print(json.dumps(state, sort_keys=True), flush=True)
        require(state["far_to_bond"] == (3 if wanted else 0), "unexpected far-to-bond packet count")
        require(
            state.get("bond_to_far", state.get("far_to_gateway")) == 3,
            "missing reverse or control replies",
        )
        require(snapshot(cid, wanted) == before, "state changed during probe")
        observations.append(state)
    return observations


def run(cid, root):
    code, config = campaign.run_campaign(cid, PLAN)
    if code or not config:
        raise peer.CheckError("LACP configuration did not match")
    setup(cid)
    observed = exercise(cid)
    report = {
        "case_set_id": PLAN,
        "config_sha256": hashlib.sha256(config.read_bytes()).hexdigest(),
        "worker_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "captured_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "network_mode": "none",
        "peer_namespaces": [NEAR, FAR],
        "peer_bond": "802.3ad",
        "actor_priority": 24576,
        "member_priorities": [4096, 8192],
        "observations": observed,
        "pings_per_direction": 3,
        "raw_cli_retained": False,
    }
    with (root / (config.stem + "-lacp.json")).open("x", encoding="utf8") as f:
        json.dump(report, f, indent=2)
        f.write("\n")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(2)
    os.umask(0o077)
    try:
        sys.exit(run(sys.argv[1], Path(sys.argv[2])))
    except (peer.CheckError, campaign.CampaignError, subprocess.TimeoutExpired) as exc:
        print(
            str(exc) if not isinstance(exc, subprocess.TimeoutExpired) else "guest step timed out",
            file=sys.stderr,
        )
        sys.exit(1)
