"""Move an established tagged Ethernet pair into a named VRF, then back in one guest."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[4]))

from lab.eos.rip.tagged import run  # noqa: E402
from opennv_rosetta.eos_vrf import check_eos_vrf  # noqa: E402

PORTS = {run.SUB: "192.0.2.2/24", "Ethernet3": "203.0.113.1/24"}
PREFIXES = {run.TRANSIT: run.SUB, run.LAN: "Ethernet3"}


def moves(named):
    for name, address in PORTS.items():
        yield "interface " + name, "interface"
        yield "shutdown", "interface"
        yield ("vrf PARTNER" if named else "no vrf PARTNER"), "interface"
        yield "ip address " + address, "interface"
        yield "no shutdown", "interface"
        yield "exit", "global"


def configure(cli, report, plan):
    cli.command("configure", "global")
    for command, prompt in plan:
        cli.command(command, prompt, retries=6, retry_delay=5)
        report["applied"].append(command)
    cli.command("end", "exec")


def port_state(raw, name):
    return {
        "up": f"{name} is up, line protocol is up" in raw,
        "address_matches": ("Internet address is " + PORTS[name]) in raw,
        "partner": 'VPN Routing/Forwarding "PARTNER"' in raw,
        "ipv4_forwarding": next(
            (
                word
                for word in ("enabled", "disabled")
                if "IPv4 interface forwarding: " + word in raw
            ),
            "unknown",
        ),
    }


def route_state(routes):
    result = []
    for prefix, name in PREFIXES.items():
        if prefix not in routes:
            continue
        row = routes[prefix]
        if (
            not isinstance(row, dict)
            or row.get("routeType") != "connected"
            or row.get("vias") != [{"interface": name}]
        ):
            raise run.CampaignError("unexpected origin or egress")
        result.append(prefix)
    return result


def agent_observation(read, log):
    """Record a few process health counters. Never save an agent log or dump."""
    names = [
        name
        for name in read("ls", "/var/log/agents").splitlines()
        if re.fullmatch(r"Ira-[0-9]+", name)
    ]
    return {
        "ira_terminations": log.count("PROCESS_TERMINATED: 'Ira'"),
        "ira_delayed_restart": "PROCESS_DELAYRESTART: 'Ira'" in log,
        "ira_namespace_setup_assertion": sum(
            "setupProcSysNet(Arnet::NamespaceName): Assertion"
            in read("head", "-300", "/var/log/agents/" + name)
            for name in names[:8]
        ),
    }


def guest_state(cid):
    """Check only known instance and address indicators. Never store command transcripts."""
    run.verify_owned_container(cid)

    def read(*args):
        proc = subprocess.run(
            ["docker", "exec", cid, *args], capture_output=True, timeout=10, text=True
        )
        return proc.stdout if not proc.returncode else ""

    names = {line.split()[0] for line in read("ip", "netns", "list").splitlines() if line.strip()}
    result = {"partner_namespace": False}
    for name in ("ns-PARTNER", "PARTNER"):
        if name in names:
            addresses = read("ip", "-n", name, "-o", "-4", "addr", "show")
            result["partner_namespace"] = True
            result["partner_addresses"] = [
                address for address in PORTS.values() if address in addresses.split()
            ]
            break
    log = read("Cli", "-p", "15", "-c", "show logging")
    result["agent"] = agent_observation(read, log)
    result["diagnostics"] = sorted(
        {
            code
            for code in re.findall(r"%(?:[A-Z0-9]+)-[0-4]-[A-Z0-9_]+", log)
            if re.fullmatch(r"%[A-Z0-9]{2,24}-[0-4]-[A-Z0-9_]{2,46}", code)
        }
    )
    return result


def snapshot(cid):
    """Keep only the two synthetic tables and explicitly allowlisted fields."""
    run.verify_owned_container(cid)

    def show(command):
        data = subprocess.run(
            ["docker", "exec", cid, "Cli", "-p", "15", "-c", command + " | json"],
            check=True,
            capture_output=True,
            timeout=12,
        )
        return json.loads(data.stdout)["vrfs"]

    states = show("show vrf")
    tables = show("show ip route vrf all")
    observed = {"membership": {"vrfs": {}}, "routing": {"vrfs": {}}}
    for name in ("default", "PARTNER"):
        state, table = states[name], tables[name]
        members = state["interfacesV4"]
        if set(members) - PORTS.keys():
            raise run.CampaignError("unexpected IPv4 member")
        v4 = state["protocols"]["ipv4"]
        observed["membership"]["vrfs"][name] = {
            "interfacesV4": members,
            "protocols": {
                "ipv4": {key: v4[key] for key in ("supported", "protocolState", "routingState")}
            },
            "vrfState": state["vrfState"],
        }
        routes = {}
        for prefix in route_state(table["routes"]):
            route = table["routes"][prefix]
            routes[prefix] = {
                key: route[key]
                for key in (
                    "hardwareProgrammed",
                    "kernelProgrammed",
                    "routeType",
                    "routeLeaked",
                    "routeAction",
                    "directlyConnected",
                )
            }
            routes[prefix]["vias"] = [{"interface": route["vias"][0]["interface"]}]
        observed["routing"]["vrfs"][name] = {
            "routingDisabled": table["routingDisabled"],
            "routes": routes,
        }
    return observed


def observe(cid, cli, report, stage, source):
    named = stage == "move"
    entry = {"stage": stage, "applied_through": len(report["applied"]), "samples": []}
    report["phases"].append(entry)
    wanted = "PARTNER" if named else "default"
    started = time.monotonic()
    for _ in range(15):
        time.sleep(3)
        sample = {vrf: route_state(run.table(cid, vrf)) for vrf in ("default", "PARTNER")}
        entry["samples"].append(sample)
        if sample[wanted] == list(PREFIXES):
            break
    entry["wait_seconds"] = int(time.monotonic() - started)
    entry["interfaces"] = {
        name: port_state(cli.command("show ip interface " + name, "exec"), name) for name in PORTS
    }
    entry["readback"] = run.readback(cli.command("show running-config", "exec"))
    entry["guest"] = guest_state(cid)
    entry["snapshot"] = snapshot(cid)
    entry["traffic"] = run.measure(cid, 0, source)
    counts = entry["traffic"]
    membership = entry["snapshot"]["membership"]["vrfs"]
    readback = entry["readback"]
    comparison = check_eos_vrf(
        "\n".join(readback["lines"]) + "\n",
        json.dumps(entry["snapshot"]["membership"]),
        json.dumps(entry["snapshot"]["routing"]),
    )
    entry["matched"] = (
        not readback["unmatched"]
        and comparison.matched_interfaces == len(PORTS)
        and set(membership[wanted]["interfacesV4"]) == PORTS.keys()
        and not membership["default" if named else "PARTNER"]["interfacesV4"]
        and sample[wanted] == list(PREFIXES)
        and not sample["default" if named else "PARTNER"]
        and all(
            p["partner"] == named
            and p["up"]
            and p["address_matches"]
            and p["ipv4_forwarding"] == "enabled"
            for p in entry["interfaces"].values()
        )
        and counts.get("connected") == counts.get("reverse") == run.COUNT
        and all(
            counts.get(k) == 0
            for k in (
                "wrong_vlan",
                "wrong_l2",
                "duplicates",
                "updates",
                "exports",
                "requests",
                "permit",
                "deny",
                "unexpected_udp520",
            )
        )
    )
    print(stage, entry["matched"], flush=True)
    return entry["matched"]


def experiment(cid, path):
    if not re.fullmatch("[a-f0-9]{64}", cid) or path.exists():
        raise run.CampaignError("need a fresh guest and output")
    run.verify_owned_container(cid)
    source = run.worker_source()
    report = {
        "worker_sha256": hashlib.sha256(source).hexdigest(),
        "applied": [],
        "phases": [],
        "network": "none",
        "release": "4.35.8M",
        "complete": False,
    }
    cli = run.CampaignCli(cid, time.monotonic() + 345)
    try:
        cli.command("terminal length 0", "exec")
        initial = cli.command("show running-config", "exec")
        if any(m in initial for m in run.MARKERS):
            raise run.CampaignError("collision with existing setup")
        report["arfa_configured"] = "personality arfa" in initial
        baseline = []
        for step in run.plan(True):
            if step[0].startswith("ip prefix-list "):
                break
            baseline.append(step)
        configure(cli, report, baseline)
        report["initial_routes"] = []
        if not run.wait_for_links(cid, report["initial_routes"], "default"):
            raise run.CampaignError("default table not ready")
        configure(
            cli,
            report,
            [
                ("vrf instance PARTNER", "vrf"),
                ("exit", "global"),
                ("ip routing vrf PARTNER", "global"),
            ],
        )
        run.wait_for_vrf(cli)
        if not observe(cid, cli, report, "baseline", source):
            raise run.CampaignError("default control failed")
        configure(cli, report, moves(True))
        observe(cid, cli, report, "move", source)
        configure(cli, report, moves(False))
        observe(cid, cli, report, "restore", source)
        report["complete"] = True
        if not all(p["matched"] for p in report["phases"]):
            raise run.CampaignError("port transition did not preserve forwarding")
        if any(any(p["guest"]["agent"].values()) for p in report["phases"]):
            raise run.CampaignError("routing agent instability during port transition")
    except run.StepError as exc:
        report["cli_failure"] = exc.category
        raise
    finally:
        cli.close()
        with path.open("x") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")


if __name__ == "__main__":
    experiment(sys.argv[1], Path(sys.argv[2]))
