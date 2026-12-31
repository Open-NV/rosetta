"""One isolated, disposable cEOS router. Only synthetic configuration and counters leave the lab."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
if not __package__:
    sys.path.insert(0, str(ROOT))

from lab.eos.campaign.run import CampaignCli, CampaignError, StepError, verify_owned_container  # noqa: E402
from lab.eos.rip.tagged.worker import COUNT, STAGES  # noqa: E402
from lab.eos.vrf_health import check_stack, stack_snapshot  # noqa: E402

CONFIG_SHA = "aa5d2f7a9ac2541616eb424632fd70c588a031bfb187dac2596795d25e5199e3"
SUB = "Ethernet2.17"
TRANSIT, LAN, PERMIT, DENY = "192.0.2.0/24", "203.0.113.0/24", "198.51.100.0/24", "198.18.5.0/24"
MARKERS = ("PARTNER", "192.0.2.2/", "203.0.113.", "198.51.100.", "198.18.5.", "router rip", SUB)
MODES = {"vrf": "vrf", "interface": "interface", "route-map": "route-map", "router": "rip-partner"}
COUNTERS = {
    "sent",
    "updates",
    "requests",
    "exports",
    "connected",
    "permit",
    "deny",
    "wrong_l2",
    "duplicates",
    "reverse",
    "unexpected_udp520",
    "wrong_vlan",
}
SCOPED = "distribute-list in route-map PARTNER-IN Ethernet2.17"


def candidate(global_only=False):
    data = (HERE / "candidate.cfg").read_bytes()
    if hashlib.sha256(data).hexdigest() != CONFIG_SHA:
        raise CampaignError("tagged lab input drift")
    text = data.decode("ascii")
    if global_only:
        # Same two ports, wire tag, addresses and filters, without a separate VRF.
        return (
            text.replace("vrf instance PARTNER\n!\nip routing vrf PARTNER", "ip routing")
            .replace(" vrf PARTNER\n ip address", " ip address")
            .replace("router rip vrf PARTNER", "router rip")
        )
    return text


def plan(global_only=False):
    mode = "global"
    for line in candidate(global_only).splitlines():
        if line == "!":
            if mode != "global":
                mode = "global"
                yield "exit", mode
            continue
        if not line.startswith(" "):
            mode = "rip" if line == "router rip" else MODES.get(line.split()[0], "global")
        yield line.strip(), mode
        if line.startswith("interface Ethernet") and "." not in line:
            yield "no shutdown", mode


def worker_source():
    parts = ["import sys,types"]
    for name, path in (
        ("lab.c8000v.rip_peer", "lab/c8000v/rip_peer.py"),
        ("lab.eos.mtu.worker", "lab/eos/mtu/worker.py"),
    ):
        parts.extend(
            [
                f"mod=types.ModuleType({name!r})",
                "sys.modules[mod.__name__]=mod",
                f"exec({(ROOT / path).read_text()!r},mod.__dict__)",
            ]
        )
    parts.append((HERE / "worker.py").read_text())
    return "\n".join(parts).encode()


def readback(raw, global_only=False):
    """Keep only the candidate's exact headers and their allowed direct children."""
    allowed = {}
    children = set()
    for line in candidate(global_only).splitlines():
        if line.startswith(" "):
            children.add(line.strip())
        elif line != "!":
            children = allowed.setdefault(line, set())
    allowed["ip routing"] = set()
    allowed["router rip" if global_only else "router rip vrf PARTNER"].add(SCOPED)
    selected, unmatched = [], 0
    children = None
    for line in raw.splitlines():
        if not line.strip():
            continue
        if not line.startswith(" "):
            children = allowed.get(line.strip())
            if children is not None:
                selected.append(line.strip())
        elif children is not None:
            if line.strip() in children:
                selected.append(" " + line.strip())
            else:
                unmatched += 1
    return {"lines": selected, "unmatched": unmatched}


def require_settings(result, *, global_only, global_first, scoped=False):
    """Compare on (parent, command) pairs so a line on another port never counts."""

    def rows(lines):
        parent = ""
        for line in lines:
            if not line.startswith(" "):
                parent = line
                yield parent, ""
            else:
                yield parent, line.strip()

    expected = Counter(rows(readback(candidate(global_only), global_only)["lines"]))
    if global_first and not global_only:
        expected["ip routing", ""] += 1
    if scoped:
        expected["router rip" if global_only else "router rip vrf PARTNER", SCOPED] += 1
    if result["unmatched"] or Counter(rows(result["lines"])) != expected:
        raise CampaignError("incomplete or unexpected tagged RIP configuration")


def project(table, default=False):
    if not isinstance(table, dict):
        raise CampaignError("invalid route table")
    rows = {}
    for prefix, route in table.items():
        if prefix not in {PERMIT, DENY, LAN, TRANSIT}:
            if route.get("routeType") == "RIP" or prefix == "0.0.0.0/0":
                raise CampaignError("unexpected RIP or default route")
            continue
        if default:
            raise CampaignError("synthetic route in default VRF")
        via = route.get("vias")
        if not isinstance(via, list) or len(via) != 1:
            raise CampaignError("ambiguous route")
        if via[0].get("interface") != ("Ethernet3" if prefix == LAN else SUB):
            raise CampaignError("unexpected route interface")
        if prefix in {PERMIT, DENY}:
            if route.get("routeType") != "RIP" or via[0].get("nexthopAddr") != "192.0.2.1":
                raise CampaignError("unexpected partner route")
            rows[prefix] = {"origin": "RIP", "via": "192.0.2.1", "interface": SUB}
        else:
            if route.get("routeType") != "connected":
                raise CampaignError("connected route missing")
            rows[prefix] = {"origin": "connected", "interface": via[0]["interface"]}
    if not default and not {LAN, TRANSIT} <= rows.keys():
        raise CampaignError("incomplete partner VRF")
    return rows


def table(cid, vrf):
    command = "show ip route" + (" vrf PARTNER" if vrf == "PARTNER" else "") + " | json"
    response = subprocess.run(
        ["docker", "exec", cid, "Cli", "-p", "15", "-c", command],
        capture_output=True,
        check=True,
        timeout=10,
    )
    return json.loads(response.stdout)["vrfs"][vrf]["routes"]


def routes(cid, vrf, *, isolated=False):
    return project(table(cid, vrf), isolated)


def wait_for_vrf(cli):
    # A newly declared instance can report 'pending create' for several seconds.
    for _ in range(16):
        state = cli.command("show vrf", "exec")
        if re.search(r"^\s*PARTNER\s+IPv4\s+routing\b", state, re.MULTILINE):
            return
        time.sleep(2)
    raise CampaignError("PARTNER did not reach the routing state")


def wait_for_links(cid, observations, vrf):
    for _ in range(8):
        time.sleep(3)
        observed = table(cid, vrf)
        observations.append([key for key in (TRANSIT, LAN) if key in observed])
        if observations[-1] == [TRANSIT, LAN]:
            return True
    return False


def measure(cid, stage, source):
    verify_owned_container(cid)
    proc = subprocess.run(
        ["docker", "exec", "-i", cid, "python3", "-", str(stage)],
        input=source,
        capture_output=True,
        timeout=22,
    )
    if proc.returncode or len(proc.stdout) > 2048:
        raise CampaignError("private peer worker failed")
    counts = json.loads(proc.stdout)
    if (
        set(counts) == {"arp"}
        and isinstance(counts["arp"], list)
        and len(counts["arp"]) == 2
        and all(type(v) is bool for v in counts["arp"])
    ):
        return counts
    if set(counts) != COUNTERS or not all(
        type(v) is int and 0 <= v <= 10000 for v in counts.values()
    ):
        raise CampaignError("unexpected peer response")
    return counts


def passed(row, stage):
    name, _, metric, learned = STAGES[stage]
    expected = {
        "connected": COUNT,
        "reverse": COUNT,
        "permit": COUNT if learned else 0,
        "updates": 3 if metric else 0,
        "sent": COUNT,
        "deny": 0,
        "wrong_l2": 0,
        "wrong_vlan": 0,
        "duplicates": 0,
        "unexpected_udp520": 0,
    }
    return (
        row["stage"] == name
        and row.get("default", {}) == {}
        and set(row["partner"]) == {LAN, TRANSIT, *([PERMIT] if learned else [])}
        and all(row["traffic"].get(key) == value for key, value in expected.items())
    )


def run(cid, path, mode):
    staged = mode == "rip-tagged-staged"
    if mode not in ("rip-tagged", "rip-tagged-global", "rip-tagged-staged"):
        raise ValueError("unknown RIP scenario")
    global_only = mode == "rip-tagged-global"
    vrf = "default" if global_only else "PARTNER"
    if not re.fullmatch("[a-f0-9]{64}", cid) or path.exists():
        raise CampaignError("need a fresh guest and output path")
    verify_owned_container(cid)
    source = worker_source()
    report = {
        "candidate_sha256": hashlib.sha256(candidate(global_only).encode()).hexdigest(),
        "vrf": vrf,
        "worker_sha256": hashlib.sha256(source).hexdigest(),
        "profile": "cEOSarm-lab 4.35.8M",
        "network": "none",
        "stages": [],
        "complete": False,
    }
    cli = CampaignCli(cid, time.monotonic() + 345)
    try:
        cli.command("terminal length 0", "exec")
        initial = cli.command("show running-config", "exec")
        if any(m in initial for m in MARKERS):
            raise CampaignError("preexisting configuration")
        cli.command("configure", "global")
        if staged:
            cli.command("ip routing", "global", retries=6, retry_delay=5)
            report["global_first"] = True
        for n, (cmd, prompt) in enumerate(plan(global_only)):
            report["step"] = n
            cli.command(cmd, prompt, retries=6, retry_delay=5)
            if staged and cmd == "ip routing vrf PARTNER":
                cli.command("end", "exec")
                wait_for_vrf(cli)
                report["ready_before_binding"] = True
                cli.command("configure", "global")
        cli.command("end", "exec")
        del report["step"]
        report["readiness"] = []
        if not wait_for_links(cid, report["readiness"], vrf) and not (staged or global_only):
            report["before_global"] = readback(
                cli.command("show running-config", "exec"), global_only
            )
            cli.command("configure", "global")
            cli.command("ip routing", "global", retries=6, retry_delay=5)
            cli.command("end", "exec")
            report["global_readiness"] = []
            wait_for_links(cid, report["global_readiness"], vrf)
        report["readback"] = readback(cli.command("show running-config", "exec"), global_only)
        settings = {"global_only": global_only, "global_first": staged or "before_global" in report}
        require_settings(report["readback"], **settings)
        if staged:
            for port in (SUB, "Ethernet3"):
                state = cli.command("show ip interface " + port, "exec")
                report.setdefault("port_state", {})[port] = {
                    "up": "is up, line protocol is up" in state,
                    "vrf": 'VPN Routing/Forwarding "PARTNER"' in state,
                    "forwarding": "IPv4 interface forwarding: enabled" in state,
                    "disabled": "IPv4 interface forwarding: disabled" in state,
                }
        for stage, (name, *_) in enumerate(STAGES):
            row = {"stage": name}
            report["stages"].append(row)
            row["traffic"] = measure(cid, stage, source)
            row["partner"] = routes(cid, vrf)
            if not global_only:
                row["default"] = routes(cid, "default", isolated=True)
            row["matched"] = passed(row, stage)
            if "arp" in row["traffic"]:
                raise CampaignError("incomplete tagged Ethernet link")
        # Keep the scoped-filter syntax check separate from global-policy traffic evidence.
        cli.command("configure", "global")
        cli.command(
            "router rip" if global_only else "router rip vrf PARTNER",
            "rip" if global_only else "rip-partner",
        )
        try:
            cli.command(SCOPED, "rip" if global_only else "rip-partner")
        except StepError as error:
            if error.category != "cli_rejected":
                raise
            report["scoped"] = "rejected"
        else:
            report["scoped"] = "accepted"
        cli.command("end", "exec")
        report["final"] = readback(cli.command("show running-config", "exec"), global_only)
        require_settings(report["final"], **settings, scoped=report["scoped"] == "accepted")
        if not global_only:
            report["health"] = stack_snapshot(cid, vrf)
            check_stack(report["health"])
        if not all(row["matched"] for row in report["stages"]) or not any(
            row["traffic"]["exports"] for row in report["stages"]
        ):
            raise CampaignError("tagged RIPv2 routing or forwarding mismatch")
        report["complete"] = True
    except StepError as exc:
        report["cli_failure"] = exc.category
        raise
    finally:
        cli.close()
        with path.open("x") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]), sys.argv[3])
